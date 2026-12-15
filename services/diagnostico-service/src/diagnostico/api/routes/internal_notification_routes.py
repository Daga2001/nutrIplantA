"""
Conexión privada entre servicios (ADR-12): auth-service pide enviar códigos.

Estas rutas viven fuera de /api/v1, así que el gateway nunca las expone. Además
exigen el encabezado X-Internal-Token, que solo conocen los servicios.
"""
import hmac
import logging
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field

from diagnostico.domain.providers.i_password_emails import PasswordResetLinkMessage
from diagnostico.domain.providers.i_verification_code_provider import VerificationCodeMessage
from diagnostico.domain.providers.notification_failures import (
    PermanentNotificationError,
    TransientNotificationError,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/internal/v1", tags=["internal"])


class VerificationCodeRequest(BaseModel):
    purpose: Literal["login", "phone", "data_access", "password"]
    channel: Literal["email", "sms"]
    recipient_id: str = Field(max_length=64)
    recipient_name: str = Field(default="", max_length=100)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, pattern=r"^\+[1-9][0-9]{7,14}$")
    code: str = Field(pattern=r"^[0-9]{6}$")
    expires_minutes: int = Field(ge=1, le=60)


def require_internal_token(request: Request, x_internal_token: str = Header(default="")) -> None:
    expected: str | None = request.app.state.internal_api_token
    if not expected or not hmac.compare_digest(x_internal_token.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="unauthorized")


INTERNAL = Depends(require_internal_token)


@router.post("/notifications/verification-codes", status_code=202, dependencies=[INTERNAL])
async def send_verification_code(payload: VerificationCodeRequest, request: Request) -> dict[str, str]:
    provider = request.app.state.code_provider
    if provider is None:
        logger.error("verification_code_provider_not_configured")
        raise HTTPException(status_code=503, detail="notifications_unavailable")
    if (payload.channel == "email" and not payload.email) or (payload.channel == "sms" and not payload.phone):
        raise HTTPException(status_code=422, detail="missing_destination")
    try:
        await provider.send_verification_code(VerificationCodeMessage(**payload.model_dump()))
    except TransientNotificationError as exc:
        raise HTTPException(status_code=503, detail="notifications_unavailable") from exc
    except PermanentNotificationError as exc:
        raise HTTPException(status_code=502, detail="notifications_rejected") from exc
    return {"status": "accepted"}


class PasswordResetLinkRequest(BaseModel):
    recipient_id: str = Field(max_length=64)
    recipient_name: str = Field(default="", max_length=100)
    email: str = Field(min_length=3, max_length=255)
    link: str = Field(pattern=r"^https?://[^\s]+$", max_length=500)
    expires_minutes: int = Field(ge=1, le=60)


@router.post("/notifications/password-reset-links", status_code=202, dependencies=[INTERNAL])
async def send_password_reset_link(payload: PasswordResetLinkRequest, request: Request) -> dict[str, str]:
    """HU_NTP_03: correo con el enlace para crear una contraseña nueva. Se envía siempre (numeral 3)."""
    provider = request.app.state.code_provider
    if provider is None:
        logger.error("password_reset_provider_not_configured")
        raise HTTPException(status_code=503, detail="notifications_unavailable")
    try:
        await provider.send_password_reset_link(PasswordResetLinkMessage(**payload.model_dump()))
    except TransientNotificationError as exc:
        raise HTTPException(status_code=503, detail="notifications_unavailable") from exc
    except PermanentNotificationError as exc:
        raise HTTPException(status_code=502, detail="notifications_rejected") from exc
    return {"status": "accepted"}


@router.get("/dev/outbox", dependencies=[INTERNAL])
async def dev_outbox(request: Request, recipient_id: str | None = None) -> list[dict[str, object]]:
    """Solo con NOTIFICATION_PROVIDER=outbox en desarrollo: las pruebas robot leen aquí el código."""
    outbox = request.app.state.dev_outbox
    if outbox is None:
        raise HTTPException(status_code=404, detail="not_found")
    result: list[dict[str, object]] = outbox.find(recipient_id)
    return result
