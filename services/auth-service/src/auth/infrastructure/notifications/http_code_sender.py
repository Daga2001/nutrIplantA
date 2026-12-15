"""
Envío de códigos de verificación (ADR-10 y ADR-12).

auth-service no habla con Novu: le pide a diagnostico-service, por la conexión
privada entre servicios (sin pasar por el gateway), que envíe el correo o el SMS.
El código viaja solo en esta petición; nunca se guarda en claro ni en una cola.
"""
import logging
from collections.abc import Mapping

import httpx

from auth.domain.exceptions.login_exceptions import CodeDeliveryError
from auth.domain.models.login import SecondStepMethod
from auth.domain.models.user import User
from auth.domain.repositories.i_login_security import IVerificationCodeSender
from auth.domain.repositories.i_recovery import IResetLinkSender
from auth.domain.repositories.i_security import IPhoneCodeSender

logger = logging.getLogger(__name__)
PATH = "/internal/v1/notifications/verification-codes"
RESET_PATH = "/internal/v1/notifications/password-reset-links"


class HttpVerificationCodeSender(IVerificationCodeSender, IPhoneCodeSender, IResetLinkSender):
    def __init__(self, base_url: str | None, token: str | None, client: httpx.AsyncClient | None = None) -> None:
        self._base_url = (base_url or "").rstrip("/")
        self._token = token or ""
        self._client = client

    async def send(self, user: User, method: SecondStepMethod, code: str, minutes: int, purpose: str) -> None:
        if not self._base_url or not self._token:
            logger.error("verification_code_sender_not_configured")
            raise CodeDeliveryError()
        if method == SecondStepMethod.EMAIL and not user.email:
            raise CodeDeliveryError()
        if method == SecondStepMethod.SMS and not user.has_verified_phone:
            raise CodeDeliveryError()
        body = {
            "purpose": purpose,
            "channel": method.value,
            "recipient_id": str(user.id),
            "recipient_name": user.full_name.split(" ")[0] if user.full_name else "",
            "email": user.email if method == SecondStepMethod.EMAIL else None,
            "phone": user.phone if method == SecondStepMethod.SMS else None,
            "code": code,
            "expires_minutes": minutes,
        }
        await self._post(body)

    async def send_phone_check(self, user: User, phone: str, code: str, minutes: int) -> None:
        """HU_NTP_05 A3: el celular todavía no está verificado; el código va a ese número."""
        if not self._base_url or not self._token:
            logger.error("verification_code_sender_not_configured")
            raise CodeDeliveryError()
        await self._post({
            "purpose": "phone",
            "channel": "sms",
            "recipient_id": str(user.id),
            "recipient_name": user.full_name.split(" ")[0] if user.full_name else "",
            "email": None,
            "phone": phone,
            "code": code,
            "expires_minutes": minutes,
        })

    async def send_reset_link(self, user: User, link: str, minutes: int) -> None:
        """HU_NTP_03: correo C-01 / C-W01. Igual que los códigos, el enlace no se guarda en la cola."""
        if not self._base_url or not self._token or not user.email:
            logger.error("reset_link_sender_not_configured")
            raise CodeDeliveryError()
        await self._post({
            "recipient_id": str(user.id),
            "recipient_name": user.full_name.split(" ")[0] if user.full_name else "",
            "email": user.email,
            "link": link,
            "expires_minutes": minutes,
        }, RESET_PATH)

    async def _post(self, body: Mapping[str, object], path: str = PATH) -> None:
        headers = {"X-Internal-Token": self._token}
        try:
            if self._client is not None:
                response = await self._client.post(self._base_url + path, json=body, headers=headers, timeout=10.0)
            else:
                async with httpx.AsyncClient() as client:
                    response = await client.post(self._base_url + path, json=body, headers=headers, timeout=10.0)
        except httpx.HTTPError as exc:
            logger.error("verification_code_delivery_unreachable kind=%s", type(exc).__name__)
            raise CodeDeliveryError() from exc
        if not response.is_success:
            # Nunca se registra el código ni el destino.
            logger.error("verification_code_delivery_rejected status=%s", response.status_code)
            raise CodeDeliveryError()
