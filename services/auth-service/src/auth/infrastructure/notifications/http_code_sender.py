"""
Envío de códigos de verificación (ADR-10 y ADR-12).

auth-service no habla con Novu: le pide a diagnostico-service, por la conexión
privada entre servicios (sin pasar por el gateway), que envíe el correo o el SMS.
El código viaja solo en esta petición; nunca se guarda en claro ni en una cola.
"""
import logging

import httpx

from auth.domain.exceptions.login_exceptions import CodeDeliveryError
from auth.domain.models.login import SecondStepMethod
from auth.domain.models.user import User
from auth.domain.repositories.i_login_security import IVerificationCodeSender

logger = logging.getLogger(__name__)
PATH = "/internal/v1/notifications/verification-codes"


class HttpVerificationCodeSender(IVerificationCodeSender):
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
        headers = {"X-Internal-Token": self._token}
        try:
            if self._client is not None:
                response = await self._client.post(self._base_url + PATH, json=body, headers=headers, timeout=10.0)
            else:
                async with httpx.AsyncClient() as client:
                    response = await client.post(self._base_url + PATH, json=body, headers=headers, timeout=10.0)
        except httpx.HTTPError as exc:
            logger.error("verification_code_delivery_unreachable kind=%s", type(exc).__name__)
            raise CodeDeliveryError() from exc
        if not response.is_success:
            # Nunca se registra el código ni el destino.
            logger.error("verification_code_delivery_rejected status=%s", response.status_code)
            raise CodeDeliveryError()
