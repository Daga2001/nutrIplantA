"""
Proveedores de códigos de verificación.

- NovuVerificationCodeProvider: producción. Novu entrega el correo o el SMS con
  el proveedor que se configure en su panel (ADR-10).
- DevOutboxProvider: solo desarrollo y pruebas automáticas. Guarda los mensajes
  en memoria para que las pruebas robot lean el código; nunca se activa con
  APP_ENV=production.
"""
import logging
from collections import deque
from dataclasses import asdict
from uuid import uuid4

import httpx

from diagnostico.domain.providers.i_password_emails import PasswordResetLinkMessage
from diagnostico.domain.providers.i_verification_code_provider import VerificationCodeMessage
from diagnostico.domain.providers.notification_failures import (
    PermanentNotificationError,
    TransientNotificationError,
)

logger = logging.getLogger(__name__)
NOVU_ENDPOINTS = ("https://api.novu.co", "https://eu.api.novu.co")


class NovuVerificationCodeProvider:
    def __init__(
        self,
        *,
        api_key: str,
        email_workflow_id: str,
        sms_workflow_id: str | None,
        reset_link_workflow_id: str | None = None,
        base_url: str = "https://api.novu.co",
        client: httpx.AsyncClient | None = None,
    ) -> None:
        if not api_key or not email_workflow_id:
            raise ValueError("Novu key and verification-code email workflow are required")
        if base_url not in NOVU_ENDPOINTS:
            raise ValueError("Unsupported Novu endpoint")
        self._api_key = api_key
        self._workflows = {"email": email_workflow_id, "sms": sms_workflow_id}
        self._reset_link_workflow = reset_link_workflow_id
        self._base_url = base_url
        self._client = client

    async def send_verification_code(self, message: VerificationCodeMessage) -> None:
        workflow = self._workflows.get(message.channel)
        if not workflow:
            raise PermanentNotificationError()
        to: dict[str, str] = {"subscriberId": message.recipient_id}
        if message.channel == "email" and message.email:
            to["email"] = message.email
        elif message.channel == "sms" and message.phone:
            to["phone"] = message.phone
        else:
            raise PermanentNotificationError()
        body: dict[str, object] = {
            "name": workflow,
            "to": to,
            "transactionId": f"code:{message.purpose}:{uuid4()}",
            "payload": {
                "code": message.code,
                "name": message.recipient_name,
                "minutes": message.expires_minutes,
                "purpose": message.purpose,
            },
        }
        await self._trigger(body)

    async def send_password_reset_link(self, message: PasswordResetLinkMessage) -> None:
        """HU_NTP_03: correo C-01 / C-W01 con el enlace de 30 minutos."""
        if not self._reset_link_workflow:
            logger.error("password_reset_workflow_not_configured")
            raise PermanentNotificationError()
        await self._trigger({
            "name": self._reset_link_workflow,
            "to": {"subscriberId": message.recipient_id, "email": message.email},
            "transactionId": f"reset:{uuid4()}",
            "payload": {"name": message.recipient_name, "link": message.link, "minutes": message.expires_minutes},
        })

    async def _trigger(self, body: dict[str, object]) -> None:
        try:
            if self._client is not None:
                response = await self._post(self._client, body)
            else:
                async with httpx.AsyncClient() as client:
                    response = await self._post(client, body)
        except (httpx.TimeoutException, httpx.NetworkError) as exc:
            raise TransientNotificationError() from exc
        if response.is_success:
            return
        # Nunca se registra el cuerpo: lleva el código o el enlace y el destino.
        logger.error("verification_code_provider_rejected status=%s", response.status_code)
        if response.status_code == 429 or response.status_code >= 500:
            raise TransientNotificationError()
        raise PermanentNotificationError(response.status_code)

    async def _post(self, client: httpx.AsyncClient, body: dict[str, object]) -> httpx.Response:
        return await client.post(
            self._base_url + "/v1/events/trigger",
            headers={"Authorization": "ApiKey " + self._api_key},
            json=body,
            timeout=10.0,
            follow_redirects=False,
        )


class DevOutboxProvider:
    """Buzón en memoria para desarrollo y pruebas automáticas."""

    def __init__(self, size: int = 200) -> None:
        self.messages: deque[dict[str, object]] = deque(maxlen=size)

    async def send_verification_code(self, message: VerificationCodeMessage) -> None:
        self.messages.append(asdict(message))

    async def send_password_reset_link(self, message: PasswordResetLinkMessage) -> None:
        self.messages.append({**asdict(message), "purpose": "password_reset", "channel": "email", "code": ""})

    def find(self, recipient_id: str | None) -> list[dict[str, object]]:
        return [m for m in self.messages if recipient_id is None or m["recipient_id"] == recipient_id]
