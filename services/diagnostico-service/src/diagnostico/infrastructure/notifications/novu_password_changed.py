"""Novu para C-02 / C-W02 «Su contraseña fue cambiada» (HU_NTP_03). Solo lo llama el worker."""
import logging
from datetime import datetime, timedelta, timezone

import httpx

from diagnostico.domain.providers.i_password_emails import PasswordChangedNotice
from diagnostico.domain.providers.notification_failures import (
    PermanentNotificationError,
    TransientNotificationError,
)

logger = logging.getLogger(__name__)
# Colombia no cambia la hora en el año: UTC-5 fijo.
COLOMBIA = timezone(timedelta(hours=-5))
MESES = ("ene.", "feb.", "mar.", "abr.", "may.", "jun.", "jul.", "ago.", "sep.", "oct.", "nov.", "dic.")


def fecha_y_hora(moment: datetime) -> str:
    """Como en el prototipo: «26 oct. 2026 a las 9:47 a. m.» (hora de Colombia)."""
    local = moment.astimezone(COLOMBIA)
    hora = local.hour % 12 or 12
    sufijo = "a. m." if local.hour < 12 else "p. m."
    return f"{local.day} {MESES[local.month - 1]} {local.year} a las {hora}:{local.minute:02d} {sufijo}"


class NovuPasswordChangedProvider:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        api_key: str,
        workflow_id: str,
        recover_url: str,
        base_url: str = "https://api.novu.co",
    ) -> None:
        if not api_key or not workflow_id:
            raise ValueError("Novu key and password changed workflow are required")
        if base_url not in ("https://api.novu.co", "https://eu.api.novu.co"):
            raise ValueError("Unsupported Novu endpoint")
        self._client = client
        self._api_key = api_key
        self._workflow = workflow_id
        self._recover_url = recover_url
        self._base_url = base_url

    async def password_changed(self, notice: PasswordChangedNotice) -> None:
        stamp = notice.changed_at.isoformat()
        body = {
            "name": self._workflow,
            "to": {"subscriberId": str(notice.user_id), "email": notice.email},
            # Idempotente: si el worker reintenta, Novu no manda dos correos.
            "transactionId": f"password-changed:{notice.user_id}:{stamp}",
            "payload": {
                "name": notice.first_name,
                "changedAt": fecha_y_hora(notice.changed_at),
                "recoverUrl": self._recover_url,
            },
        }
        try:
            response = await self._client.post(
                self._base_url + "/v1/events/trigger",
                headers={"Authorization": "ApiKey " + self._api_key, "Idempotency-Key": f"pc:v1:{notice.user_id}:{stamp}"},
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
        logger.error("password_changed_provider_rejected status=%s", response.status_code)
        raise PermanentNotificationError(response.status_code)
