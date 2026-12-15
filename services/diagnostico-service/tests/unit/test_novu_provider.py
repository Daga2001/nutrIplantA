"""Novu boundary tests use local MockTransport, never a delivery claim."""

import hashlib
import json
from uuid import uuid4

import httpx
import pytest

from diagnostico.domain.providers.notification_failures import (
    PermanentNotificationError,
    TransientNotificationError,
)
from diagnostico.infrastructure.notifications.novu_provider import NovuNotificationProvider


@pytest.mark.asyncio
async def test_pending_researcher_trigger_is_idempotent_and_skips_missing_admin_email():
    requests = []

    def receive(request):
        requests.append(request)
        return httpx.Response(201, json={"data": {"acknowledged": True}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as client:
        provider = NovuNotificationProvider(
            client, api_key="local-adapter-test-only", workflow_id="configured-development-workflow"
        )
        researcher_id, admin_id = uuid4(), uuid4()
        await provider.researcher_pending(
            researcher_id, "Ana Rojas", None, "2026-12-05T22:00:00Z", admin_id, None
        )
        assert requests == []
        await provider.researcher_pending(
            researcher_id, "Ana Rojas", None, "2026-12-05T22:00:00Z", admin_id, "admin@example.com"
        )
        body = json.loads(requests[0].content)
        assert body["name"] == "configured-development-workflow"
        assert body["to"]["subscriberId"] == str(admin_id)
        assert body["to"]["email"] == "admin@example.com"
        assert body["payload"]["researcherEmail"] is None
        assert body["transactionId"] == f"researcher-pending:{researcher_id}:{admin_id}"
        assert requests[0].headers["Idempotency-Key"] == (
            f"rp:v1:{researcher_id}:{admin_id}:{hashlib.sha256(requests[0].content).hexdigest()}"
        )


@pytest.mark.asyncio
async def test_canonical_exact_bytes_identical_replay_and_pii_free_key():
    requests, cached = [], {}

    def strict_boundary(request):
        requests.append(request)
        key = request.headers["Idempotency-Key"]
        if key in cached and cached[key] != request.content:
            return httpx.Response(422)
        cached[key] = request.content
        return httpx.Response(201)

    researcher, administrator = uuid4(), uuid4()
    arguments = {
        "researcher_id": researcher,
        "full_name": "Investigadora Núñez",
        "researcher_email": None,
        "registered_at": "2026-12-05T22:00:00+00:00",
        "administrator_id": administrator,
        "administrator_email": "admin@example.test",
        "administrator_name": "Administradora Muñoz",
    }
    async with httpx.AsyncClient(transport=httpx.MockTransport(strict_boundary)) as client:
        provider = NovuNotificationProvider(client, api_key="LOCAL-MOCK-ONLY", workflow_id="local")
        await provider.researcher_pending(**arguments)
        await provider.researcher_pending(**dict(reversed(list(arguments.items()))))
    assert len(requests) == 2 and len(cached) == 1  # Only the local strict mock's cache.
    body = json.loads(requests[0].content)
    reordered = dict(reversed(list(body.items())))
    reordered["payload"] = dict(reversed(list(body["payload"].items())))
    canonical = json.dumps(
        reordered, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    assert requests[0].content == requests[1].content == canonical
    assert "Núñez".encode() in canonical and b'"researcherEmail":null' in canonical
    assert requests[0].headers["Content-Type"] == "application/json"
    key = requests[0].headers["Idempotency-Key"]
    assert key == requests[1].headers["Idempotency-Key"]
    assert key == f"rp:v1:{researcher}:{administrator}:{hashlib.sha256(canonical).hexdigest()}"
    assert len(key) == 144 and len(key) <= 255
    assert all(value not in key for value in ("admin@example.test", "Núñez", "Muñoz"))
    assert body["transactionId"] == f"researcher-pending:{researcher}:{administrator}"


@pytest.mark.asyncio
async def test_novu_failure_is_retryable_not_reported_as_delivery():
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda _: httpx.Response(503))
    ) as client:
        provider = NovuNotificationProvider(
            client, api_key="local-adapter-test-only", workflow_id="configured-development-workflow"
        )
        with pytest.raises(TransientNotificationError):
            await provider.researcher_pending(
                uuid4(), "Ana Rojas", None, "2026-12-05T22:00:00Z", uuid4(), "admin@example.com"
            )


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [400, 401, 403, 404, 422])
async def test_permanent_rejection_is_alertable_without_logging_provider_or_recipient_data(status, caplog):
    requests = []

    def receive(request):
        requests.append(request)
        return httpx.Response(status, json={"message": "Private fixture admin@example.test"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as client:
        provider = NovuNotificationProvider(client, api_key="LOCAL-MOCK-ONLY", workflow_id="local")
        with pytest.raises(PermanentNotificationError) as caught:
            await provider.researcher_pending(
                uuid4(), "Private fixture", None, "2026-12-05", uuid4(), "admin@example.test"
            )
    assert len(requests) == 1 and caught.value.status_code == status
    assert "registration_notification_provider_rejected" in caplog.text
    assert f"status={status}" in caplog.text
    assert hashlib.sha256(requests[0].content).hexdigest() in caplog.text
    for pii in ("Private fixture", "admin@example.test", "LOCAL-MOCK-ONLY", "researcherName"):
        assert pii not in caplog.text and pii not in str(caught.value)


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [409, 429, 500, 503])
async def test_transient_response_replay_keeps_exact_body_and_retry_after(status):
    requests = []

    def receive(request):
        requests.append(request)
        return httpx.Response(status, headers={"Retry-After": "61"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(receive)) as client:
        provider = NovuNotificationProvider(client, api_key="LOCAL-MOCK-ONLY", workflow_id="local")
        researcher, administrator = uuid4(), uuid4()
        for _ in range(2):
            with pytest.raises(TransientNotificationError) as caught:
                await provider.researcher_pending(
                    researcher, "Local", None, "2026-12-05", administrator, "admin@example.test"
                )
            assert caught.value.retry_after == 61
    assert requests[0].content == requests[1].content
    assert requests[0].headers["Idempotency-Key"] == requests[1].headers["Idempotency-Key"]
