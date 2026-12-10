"""Novu para C-W03 (cuenta aprobada) y C-W04 (cuenta rechazada). Solo lo llama el worker."""
import logging

import httpx

from diagnostico.domain.providers.i_account_decision import AccountDecisionNotice
from diagnostico.domain.providers.notification_failures import (
    PermanentNotificationError,
    TransientNotificationError,
)

logger = logging.getLogger(__name__)


class NovuAccountDecisionProvider:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        api_key: str,
        approved_workflow_id: str,
        rejected_workflow_id: str,
        login_url: str,
        base_url: str = "https://api.novu.co",
    ) -> None:
        if not api_key or not approved_workflow_id or not rejected_workflow_id:
            raise ValueError("Novu key and account decision workflows are required")
        if base_url not in ("https://api.novu.co", "https://eu.api.novu.co"):
            raise ValueError("Unsupported Novu endpoint")
        self._client = client
        self._api_key = api_key
        self._workflows = {"APROBADA": approved_workflow_id, "RECHAZADA": rejected_workflow_id}
        self._login_url = login_url
        self._base_url = base_url

    async def account_decision(self, notice: AccountDecisionNotice) -> None:
        workflow = self._workflows.get(notice.decision)
        if workflow is None or not notice.email:
            raise PermanentNotificationError()
        body = {
            "name": workflow,
            "to": {"subscriberId": str(notice.user_id), "email": notice.email},
            # Idempotente: si el worker reintenta, Novu no manda dos correos.
            "transactionId": f"account-decision:{notice.decision_id}",
            "payload": {
                "name": notice.first_name,
                "reason": notice.reason,
                "loginUrl": self._login_url,
                "decidedAt": notice.decided_at.isoformat(),
            },
        }
        try:
            response = await self._client.post(
                self._base_url + "/v1/events/trigger",
                headers={
                    "Authorization": "ApiKey " + self._api_key,
                    "Idempotency-Key": f"ad:v1:{notice.decision_id}",
                },
                json=body,
                timeout=15.0,
                follow_redirects=False,
            )
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise TransientNotificationError() from exc
        if response.is_success:
            return
        if response.status_code in (409, 429) or response.status_code >= 500:
            raise TransientNotificationError()
        logger.error("account_decision_provider_rejected status=%s", response.status_code)
        raise PermanentNotificationError(response.status_code)
