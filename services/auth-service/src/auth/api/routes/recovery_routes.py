"""
HU_NTP_03 · Recuperar la contraseña. Rutas públicas (sin sesión).

El token viaja en el cuerpo de la petición, nunca en la URL, para que no quede en
registros de acceso. El correo con el enlace sale después de responder, así la
respuesta tarda lo mismo exista o no la cuenta (numeral 3).
"""
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from auth.api.dependencies import get_db_session, get_user_repository
from auth.domain.exceptions.login_exceptions import CodeDeliveryError
from auth.domain.exceptions.recovery_exceptions import MSG_LINK_SENT, MSG_RESET_OK
from auth.domain.models.recovery import ResetDispatch
from auth.domain.services.recovery_service import RecoveryService
from auth.infrastructure.notifications.http_code_sender import HttpVerificationCodeSender
from auth.infrastructure.notifications.password_changed_queue import (
    ProcrastinatePasswordChangedQueue,
)
from auth.infrastructure.persistence.password_reset_repository import (
    PostgresPasswordResetRepository,
)
from auth.infrastructure.persistence.postgres_login_security import PostgresLoginAttemptRepository
from auth.infrastructure.persistence.postgres_refresh_token_repository import (
    PostgresRefreshTokenRepository,
)
from auth.infrastructure.persistence.postgres_user_repository import PostgresUserRepository

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/auth/recuperar", tags=["recuperar contraseña"])
NO_STORE = {"Cache-Control": "no-store"}


async def get_recovery_service(
    request: Request,
    users: PostgresUserRepository = Depends(get_user_repository),
    session: AsyncSession = Depends(get_db_session),
) -> RecoveryService:
    settings = request.app.state.container.config()
    return RecoveryService(
        users=users,
        resets=PostgresPasswordResetRepository(session),
        refresh_tokens=PostgresRefreshTokenRepository(session=session),
        attempts=PostgresLoginAttemptRepository(session),
        hasher=request.app.state.container.password_hasher(),
        changed_queue=ProcrastinatePasswordChangedQueue(session),
        reset_url=settings.public_web_url.rstrip("/") + "/restablecer-contrasena",
    )


SERVICE = Depends(get_recovery_service)


class PedirEnlaceDto(BaseModel):
    identificador: str = Field(default="", max_length=255, description="Usuario o correo (A1)")


class EnlaceDto(BaseModel):
    token: str = Field(default="", max_length=200)


class RestablecerDto(EnlaceDto):
    password: str = Field(default="", max_length=200)
    confirmacion: str = Field(default="", max_length=200)


class MensajeDto(BaseModel):
    message: str


class CuentaDto(BaseModel):
    cuenta: str = Field(description="Correo o usuario, para «Para la cuenta …»")
    plataforma: str = Field(description="web o app: la página del enlace muestra los textos de M-03c en la app")
    message: str | None = None


async def _send_link(request: Request, dispatch: ResetDispatch) -> None:
    settings = request.app.state.container.config()
    sender = HttpVerificationCodeSender(settings.diagnostico_internal_url, settings.internal_api_token)
    try:
        await sender.send_reset_link(dispatch.user, dispatch.link, dispatch.minutes)
    except CodeDeliveryError:
        # La persona ve el mismo mensaje exista o no la cuenta; el fallo queda en el log, sin el enlace.
        logger.error("password_reset_link_not_delivered user=%s", dispatch.user.id)


@router.post("", status_code=202, response_model=MensajeDto)
async def pedir_enlace(
    payload: PedirEnlaceDto, request: Request, background: BackgroundTasks, service: RecoveryService = SERVICE,
) -> MensajeDto:
    dispatch = await service.request(payload.identificador)
    if dispatch is not None:
        background.add_task(_send_link, request, dispatch)
    return MensajeDto(message=MSG_LINK_SENT)


@router.post("/enlace", response_model=CuentaDto)
async def revisar_enlace(payload: EnlaceDto, service: RecoveryService = SERVICE) -> CuentaDto:
    info = await service.check(payload.token)
    return CuentaDto(cuenta=info.account, plataforma=info.platform)


@router.post("/restablecer", response_model=CuentaDto)
async def restablecer(payload: RestablecerDto, service: RecoveryService = SERVICE) -> CuentaDto:
    info = await service.reset(payload.token, payload.password, payload.confirmacion)
    return CuentaDto(cuenta=info.account, plataforma=info.platform, message=MSG_RESET_OK)
