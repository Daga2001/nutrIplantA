from uuid import uuid4

import httpx
import pytest

from diagnostico.infrastructure.notifications.novu_provider import NovuNotificationProvider


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,expected",
    [
        (409, "TransientNotificationError"),
        (429, "TransientNotificationError"),
        (503, "TransientNotificationError"),
        (401, "PermanentNotificationError"),
        (422, "PermanentNotificationError"),
    ],
)
async def test_classifies_retryable_provider_failures_without_leaking_payload(status, expected):
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda _: httpx.Response(status, headers={"Retry-After": "7"})
        )
    ) as client:
        provider = NovuNotificationProvider(
            client, api_key="LOCAL-MOCK-ONLY", workflow_id="local-workflow"
        )
        with pytest.raises(Exception) as caught:
            await provider.researcher_pending(
                uuid4(),
                "Private fixture name",
                None,
                "2026-12-05T00:00:00Z",
                uuid4(),
                "admin@example.test",
            )
        assert type(caught.value).__name__ == expected
        assert "Private fixture name" not in str(caught.value)
        if expected == "TransientNotificationError":
            assert caught.value.retry_after == 7
