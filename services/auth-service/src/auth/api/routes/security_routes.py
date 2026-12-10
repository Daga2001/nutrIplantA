"""
Mi perfil, parte de seguridad (HU_NTP_05 A3 y A5): celular comprobado por SMS,
verificación en dos pasos y app de códigos. El usuario sale del token (T4).
"""
from uuid import UUID

import segno
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from auth.api.dependencies import get_current_claims, get_db_session, get_user_repository
from auth.domain.exceptions.login_exceptions import MSG_CODE_SENT
from auth.domain.exceptions.security_exceptions import MSG_PROFILE_OK
from auth.domain.models.security import SecuritySummary
from auth.domain.services.security_service import SecurityService
from auth.infrastructure.notifications.http_code_sender import HttpVerificationCodeSender
from auth.infrastructure.persistence.phone_check_repository import PostgresPhoneCheckRepository
from auth.infrastructure.persistence.postgres_login_security import SessionTransaction
from auth.infrastructure.persistence.postgres_user_repository import PostgresUserRepository
from auth.infrastructure.security.totp_service import FernetTotpService

router = APIRouter(prefix="/api/v1/auth/me", tags=["mi perfil"])


async def get_security_service(
    request: Request,
    users: PostgresUserRepository = Depends(get_user_repository),
    session: AsyncSession = Depends(get_db_session),
) -> SecurityService:
    settings = request.app.state.container.config()
    return SecurityService(
        users=users,
        checks=PostgresPhoneCheckRepository(session),
        hasher=request.app.state.container.password_hasher(),
        sender=HttpVerificationCodeSender(settings.diagnostico_internal_url, settings.internal_api_token),
        totp=FernetTotpService(settings.totp_encryption_key) if settings.totp_encryption_key else None,
        transaction=SessionTransaction(session),
    )


CLAIMS = Depends(get_current_claims)
SERVICE = Depends(get_security_service)


def _user_id(claims: dict[str, object]) -> UUID:
    return UUID(str(claims["sub"]))


class SeguridadDto(BaseModel):
    dos_pasos: bool
    siempre_activa: bool
    correo: bool
    celular: str | None = Field(description="Últimos 4 números del celular verificado")
    app_codigos: bool
    message: str | None = None


def _dto(summary: SecuritySummary, message: str | None = None) -> SeguridadDto:
    return SeguridadDto(
        dos_pasos=summary.two_factor_enabled,
        siempre_activa=summary.always_on,
        correo=bool(summary.email),
        celular=summary.phone_last4,
        app_codigos=summary.totp_configured,
        message=message,
    )


class DosPasosRequest(BaseModel):
    activo: bool


class CelularRequest(BaseModel):
    celular: str = Field(default="", max_length=30)


class VerificarCelularRequest(CelularRequest):
    codigo: str = Field(default="", max_length=10)


class CodigoEnviadoDto(BaseModel):
    message: str
    reenviar_en: int


class CodigoRequest(BaseModel):
    codigo: str = Field(default="", max_length=10)


class AppCodigosDto(BaseModel):
    clave: str
    uri: str
    qr: str = Field(description="Código QR como imagen PNG (data URI)")


@router.get("/seguridad", response_model=SeguridadDto, summary="Estado de la verificación en dos pasos")
async def seguridad(claims: dict[str, object] = CLAIMS, service: SecurityService = SERVICE) -> SeguridadDto:
    return _dto(await service.summary(_user_id(claims)))


@router.put("/seguridad/dos-pasos", response_model=SeguridadDto, summary="Encender o apagar el segundo paso")
async def dos_pasos(
    payload: DosPasosRequest, claims: dict[str, object] = CLAIMS, service: SecurityService = SERVICE
) -> SeguridadDto:
    return _dto(await service.set_two_factor(_user_id(claims), payload.activo), MSG_PROFILE_OK)


@router.post("/celular/codigo", response_model=CodigoEnviadoDto, summary="Enviar código por SMS al celular")
async def enviar_codigo(
    payload: CelularRequest, claims: dict[str, object] = CLAIMS, service: SecurityService = SERVICE
) -> CodigoEnviadoDto:
    last4, wait = await service.send_phone_code(_user_id(claims), payload.celular)
    return CodigoEnviadoDto(message=MSG_CODE_SENT["sms"].format(destination=last4), reenviar_en=wait)


@router.post("/celular/verificar", response_model=SeguridadDto, summary="Comprobar el celular con el código")
async def verificar_celular(
    payload: VerificarCelularRequest, claims: dict[str, object] = CLAIMS, service: SecurityService = SERVICE
) -> SeguridadDto:
    return _dto(await service.verify_phone(_user_id(claims), payload.celular, payload.codigo), MSG_PROFILE_OK)


@router.post("/app-codigos", response_model=AppCodigosDto, summary="Empezar a configurar la app de códigos")
async def app_codigos(claims: dict[str, object] = CLAIMS, service: SecurityService = SERVICE) -> AppCodigosDto:
    setup = await service.start_totp(_user_id(claims))
    png: str = segno.make(setup.uri, error="m").png_data_uri(scale=6, border=2)
    return AppCodigosDto(clave=setup.grouped, uri=setup.uri, qr=png)


@router.post("/app-codigos/activar", response_model=SeguridadDto, summary="Activar la app de códigos")
async def activar_app_codigos(
    payload: CodigoRequest, claims: dict[str, object] = CLAIMS, service: SecurityService = SERVICE
) -> SeguridadDto:
    return _dto(await service.activate_totp(_user_id(claims), payload.codigo), MSG_PROFILE_OK)
