"""Novu HTTP adapter. Only called by the worker, never the registration API.

Workflow must be provisioned independently in an authorized development environment.
An accepted trigger is not proof of email delivery. Failures propagate for queue retry.
"""

import hashlib
import json
import logging
from uuid import UUID

import httpx

from diagnostico.domain.providers.i_notification_provider import INotificationProvider
from diagnostico.domain.providers.notification_failures import (
    PermanentNotificationError,
    TransientNotificationError,
)

logger = logging.getLogger(__name__)


class NovuNotificationProvider(INotificationProvider):
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        api_key: str,
        workflow_id: str,
        base_url: str = "https://api.novu.co",
    ) -> None:
        if not api_key or not workflow_id:
            raise ValueError("Novu key and registration workflow are required")
        if base_url not in ("https://api.novu.co", "https://eu.api.novu.co"):
            raise ValueError("Unsupported Novu endpoint")
        self._client = client
        self._api_key = api_key
        self._workflow_id = workflow_id
        self._base_url = base_url

    async def researcher_pending(
        self,
        researcher_id: UUID,
        full_name: str,
        researcher_email: str | None,
        registered_at: str,
        administrator_id: UUID,
        administrator_email: str | None,
        *,
        administrator_name: str | None = None,
    ) -> None:
        if not administrator_email:
            return
        # v1: sorted UTF-8 JSON, compact separators, literal Unicode, explicit nulls.
        # Hash and transmit these SAME bytes, never a second json= encoding.
        body = json.dumps(
            {
                "name": self._workflow_id,
                "to": {"subscriberId": str(administrator_id), "email": administrator_email},
                "transactionId": f"researcher-pending:{researcher_id}:{administrator_id}",
                "payload": {
                    "researcherId": str(researcher_id),
                    "researcherName": full_name,
                    "researcherEmail": researcher_email,
                    "registeredAt": registered_at,
                    "administratorName": administrator_name,
                },
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        body_version = hashlib.sha256(body).hexdigest()
        try:
            response = await self._client.post(
                self._base_url + "/v1/events/trigger",
                headers={
                    "Authorization": "ApiKey " + self._api_key,
                    "Idempotency-Key": f"rp:v1:{researcher_id}:{administrator_id}:{body_version}",
                    "Content-Type": "application/json",
                },
                content=body,
                timeout=15.0,
                follow_redirects=False,
            )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise TransientNotificationError() from exc
        if response.is_success:
            return
        if response.status_code in (409, 429) or 500 <= response.status_code < 600:
            try:
                retry_after = max(0, int(response.headers.get("Retry-After", "0")))
            except ValueError:
                retry_after = 1
            raise TransientNotificationError(retry_after=retry_after)
        # All permanent rejections are alertable, including a possible 422 body-binding
        # invariant breach. Never expose the provider response, body or recipient.
        logger.error(
            "registration_notification_provider_rejected status=%s body_version=%s",
            response.status_code,
            body_version,
        )
        raise PermanentNotificationError(response.status_code)
