"""Local model of documented Novu same-key/different-body rules; no live calls."""

import json
from uuid import uuid4

import httpx
import pytest

from diagnostico.infrastructure.notifications.novu_provider import NovuNotificationProvider


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "field,value",
    [
        ("administrator_email", "changed@example.test"),
        ("administrator_name", "Changed administrator"),
        ("full_name", "Changed researcher"),
        ("researcher_email", "researcher@example.test"),
        ("registered_at", "2026-12-06T00:00:00Z"),
    ],
)
async def test_current_body_changes_key_but_not_transaction(field, value):
    cached, requests = {}, []

    def documented_boundary(request):
        requests.append(request)
        key = request.headers["Idempotency-Key"]
        if key in cached and cached[key] != request.content:
            return httpx.Response(422, json={"message": "same key reused for a different body"})
        cached[key] = request.content
        return httpx.Response(201)

    async with httpx.AsyncClient(transport=httpx.MockTransport(documented_boundary)) as client:
        provider = NovuNotificationProvider(
            client, api_key="LOCAL-MOCK-ONLY", workflow_id="local-workflow"
        )
        researcher, administrator = uuid4(), uuid4()
        arguments = {
            "researcher_id": researcher,
            "full_name": "Original researcher",
            "researcher_email": None,
            "registered_at": "2026-12-05T00:00:00Z",
            "administrator_id": administrator,
            "administrator_email": "first@example.test",
            "administrator_name": "Original administrator",
        }
        await provider.researcher_pending(**arguments)
        await provider.researcher_pending(**(arguments | {field: value}))
        await provider.researcher_pending(**(arguments | {field: value}))
    assert len(requests) == 3 and len(cached) == 2  # Local model only, not live deduplication.
    assert requests[0].headers["Idempotency-Key"] != requests[1].headers["Idempotency-Key"]
    assert requests[1].headers["Idempotency-Key"] == requests[2].headers["Idempotency-Key"]
    assert requests[1].content == requests[2].content != requests[0].content
    assert len({json.loads(request.content)["transactionId"] for request in requests}) == 1


@pytest.mark.asyncio
async def test_workflow_id_is_part_of_body_version_not_logical_transaction():
    requests = []

    def receive(request):
        requests.append(request)
        return httpx.Response(201)

    async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as client:
        researcher, administrator = uuid4(), uuid4()
        for workflow in ("local-first", "local-changed"):
            await NovuNotificationProvider(
                client, api_key="LOCAL-MOCK-ONLY", workflow_id=workflow
            ).researcher_pending(
                researcher, "Local", None, "2026-12-05", administrator, "admin@example.test"
            )
    assert requests[0].headers["Idempotency-Key"] != requests[1].headers["Idempotency-Key"]
    assert json.loads(requests[0].content)["transactionId"] == json.loads(requests[1].content)["transactionId"]
