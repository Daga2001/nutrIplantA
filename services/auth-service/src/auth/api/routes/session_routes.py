"""
Endpoints de sesión: inicio de sesión (HU_NTP_02), segundo paso, renovación y cierre.

Dónde queda la sesión (T3):
- Web: access token en memoria y refresh token en una cookie HttpOnly, Secure y
  SameSite=Strict. Es la única cookie que promete la política web.
- App: los dos tokens van en el cuerpo y la app los guarda en el almacenamiento
  seguro del teléfono.
"""
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Body, Cookie, Depends, Response, status

from auth.api.dependencies import get_login_service, get_session_service
from auth.api.dtos.session_dto import (
    AuthenticatedResponse,
    LoginRequest,
    LogoutResponse,
    RefreshRequest,
    SecondStepOptionDto,
    SecondStepRequiredResponse,
    SendCodeRequest,
    SendCodeResponse,
    SessionUserDto,
    VerifyCodeRequest,
)
from auth.domain.exceptions.login_exceptions import MSG_CODE_SENT, MSG_SUCCESS
from auth.domain.exceptions.token_exceptions import InvalidRefreshTokenError
from auth.domain.models.login import IssuedSession, LoginClient, SecondStepRequired
from auth.domain.services.login_service import LoginService
from auth.domain.services.session_service import SessionService

router = APIRouter(prefix="/api/v1/auth", tags=["session"])

REFRESH_COOKIE = "refresh_token"
# La cookie debe llegar a /refresh y a /logout.
COOKIE_PATH = "/api/v1/auth"
LEGACY_COOKIE_PATH = "/api/v1/auth/refresh"


def _set_refresh_cookie(response: Response, session: IssuedSession) -> None:
    max_age = max(0, int((session.refresh_expires_at - datetime.now(UTC)).total_seconds()))
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=session.refresh_token,
        httponly=True,
        secure=True,
        samesite="strict",
        max_age=max_age,
        path=COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    for path in (COOKIE_PATH, LEGACY_COOKIE_PATH):
        response.delete_cookie(key=REFRESH_COOKIE, path=path, secure=True, httponly=True, samesite="strict")


def _authenticated(response: Response, session: IssuedSession, client: LoginClient) -> AuthenticatedResponse:
    response.headers["Cache-Control"] = "no-store"
    body = AuthenticatedResponse(
        message=MSG_SUCCESS,
        access_token=session.access_token,
        user=SessionUserDto(**session.user.__dict__),
    )
    if client == LoginClient.WEB:
        _set_refresh_cookie(response, session)
    else:
        body.refresh_token = session.refresh_token
        body.refresh_expires_at = session.refresh_expires_at
    return body


def _second_step(response: Response, result: SecondStepRequired) -> SecondStepRequiredResponse:
    response.headers["Cache-Control"] = "no-store"
    return SecondStepRequiredResponse(
        challenge_id=result.challenge_id,
        methods=[SecondStepOptionDto(method=o.method, destination=o.destination) for o in result.options],
        default_method=result.options[0].method,
        expires_at=result.expires_at,
    )


@router.post(
    "/login",
    response_model=AuthenticatedResponse | SecondStepRequiredResponse,
    status_code=status.HTTP_200_OK,
    summary="Iniciar sesión con usuario o correo y contraseña (HU_NTP_02)",
    responses={
        401: {"description": "Usuario o contraseña incorrectos (incluye la pista de la plataforma)"},
        403: {"description": "Cuenta pendiente de aprobación o no disponible"},
        422: {"description": "Campos vacíos o correo con formato no válido"},
        429: {"description": "Bloqueo de 15 minutos por intentos fallidos (incluye retry_at)"},
    },
)
async def login(
    payload: LoginRequest,
    response: Response,
    login_service: LoginService = Depends(get_login_service),
) -> AuthenticatedResponse | SecondStepRequiredResponse:
    result = await login_service.login(payload.identifier, payload.password, payload.client, payload.remember)
    if isinstance(result, SecondStepRequired):
        return _second_step(response, result)
    return _authenticated(response, result, payload.client)


@router.post(
    "/login/second-step/code",
    response_model=SendCodeResponse,
    summary="Enviar el código del segundo paso por correo o SMS",
)
async def send_second_step_code(
    payload: SendCodeRequest,
    response: Response,
    login_service: LoginService = Depends(get_login_service),
) -> SendCodeResponse:
    option = await login_service.send_code(payload.challenge_id, payload.method)
    response.headers["Cache-Control"] = "no-store"
    return SendCodeResponse(
        message=MSG_CODE_SENT[option.method.value].format(destination=option.destination or ""),
        destination=option.destination,
        resend_after=int(LoginService.RESEND_WAIT.total_seconds()),
    )


@router.post(
    "/login/second-step/verify",
    response_model=AuthenticatedResponse,
    summary="Verificar el código del segundo paso y entrar",
)
async def verify_second_step(
    payload: VerifyCodeRequest,
    response: Response,
    login_service: LoginService = Depends(get_login_service),
) -> AuthenticatedResponse:
    session, client = await login_service.verify(payload.challenge_id, payload.method, payload.code)
    return _authenticated(response, session, client)


def _parse_refresh(value: str | None) -> UUID:
    if not value:
        raise InvalidRefreshTokenError()
    try:
        return UUID(value)
    except ValueError as err:
        raise InvalidRefreshTokenError() from err


@router.post(
    "/refresh",
    response_model=AuthenticatedResponse,
    summary="Renovar el access token (rotación obligatoria del refresh token)",
    responses={401: {"description": "Refresh token inválido, vencido o reusado"}},
)
async def refresh_token(
    response: Response,
    payload: RefreshRequest | None = Body(default=None),
    refresh_token_cookie: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
    session_service: SessionService = Depends(get_session_service),
) -> AuthenticatedResponse:
    from_app = payload is not None and payload.refresh_token is not None
    raw = payload.refresh_token if from_app and payload is not None else refresh_token_cookie
    try:
        session = await session_service.refresh(_parse_refresh(raw))
    except InvalidRefreshTokenError:
        if not from_app:
            _clear_refresh_cookie(response)
        raise
    return _authenticated(response, session, LoginClient.APP if from_app else LoginClient.WEB)


@router.post(
    "/logout",
    response_model=LogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Cerrar sesión",
)
async def logout(
    response: Response,
    payload: RefreshRequest | None = Body(default=None),
    refresh_token_cookie: str | None = Cookie(default=None, alias=REFRESH_COOKIE),
    session_service: SessionService = Depends(get_session_service),
) -> LogoutResponse:
    """Revoca el refresh token y borra la cookie. Idempotente."""
    raw = payload.refresh_token if payload is not None and payload.refresh_token else refresh_token_cookie
    if raw:
        try:
            await session_service.logout(UUID(raw))
        except ValueError:
            pass
    _clear_refresh_cookie(response)
    return LogoutResponse()
