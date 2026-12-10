"""
Exception handler global del auth-service.

Traduce excepciones de dominio a respuestas HTTP coherentes.
La capa API es la única que conoce de HTTP; el dominio solo lanza
excepciones puras.
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from auth.domain.exceptions import (
    AuthDomainError,
    EmailAlreadyRegisteredError,
    UsernameAlreadyRegisteredError,
    UserNotFoundError,
)
from auth.domain.exceptions.account_exceptions import (
    MSG_FAILED as ACCOUNT_FAILED,
)
from auth.domain.exceptions.account_exceptions import (
    AccountAlreadyHandledError,
    AccountDecisionError,
    RejectionReasonRequiredError,
)
from auth.domain.exceptions.login_exceptions import (
    MSG_UNEXPECTED,
    AccountPendingError,
    AccountUnavailableError,
    ChallengeExpiredError,
    CodeDeliveryError,
    InvalidLoginError,
    LoginEmailFormatError,
    LoginError,
    LoginFieldsMissingError,
    LoginLockedError,
    ResendTooSoonError,
    SecondStepMethodUnavailableError,
    VerificationAttemptsExceededError,
    VerificationCodeExpiredError,
    VerificationCodeInvalidError,
)

logger = logging.getLogger("auth.exception_handler")
ACCOUNT_PATHS_PREFIX = "/api/v1/admin/accounts"

LOGOUT_FAILED = "No fue posible cerrar la sesión. Intente nuevamente."
LOGIN_PATHS = ("/api/v1/auth/login", "/api/v1/auth/login/second-step/code", "/api/v1/auth/login/second-step/verify")

# Código HTTP y código de error estable que leen la web y la app.
_LOGIN_ERRORS: dict[type[LoginError], tuple[int, str]] = {
    LoginFieldsMissingError: (422, "fields_missing"),
    LoginEmailFormatError: (422, "email_format"),
    InvalidLoginError: (401, "invalid_credentials"),
    LoginLockedError: (429, "login_locked"),
    AccountPendingError: (403, "account_pending"),
    AccountUnavailableError: (403, "account_unavailable"),
    ChallengeExpiredError: (401, "challenge_expired"),
    SecondStepMethodUnavailableError: (400, "method_unavailable"),
    VerificationCodeInvalidError: (400, "code_invalid"),
    VerificationCodeExpiredError: (400, "code_expired"),
    VerificationAttemptsExceededError: (429, "code_attempts_exceeded"),
    ResendTooSoonError: (429, "resend_too_soon"),
    CodeDeliveryError: (503, "code_delivery_failed"),
}


def _login_error_response(exc: LoginError) -> JSONResponse:
    status, code = next(
        (value for kind, value in _LOGIN_ERRORS.items() if isinstance(exc, kind)), (500, "login_failed")
    )
    content: dict[str, object] = {"error": code, "message": exc.message}
    headers = {"Cache-Control": "no-store"}
    if isinstance(exc, InvalidLoginError):
        content["hint"] = exc.hint
    if isinstance(exc, LoginEmailFormatError):
        content["fields"] = {"identifier": exc.message}
    if isinstance(exc, LoginLockedError):
        content["retry_at"] = exc.retry_at.isoformat()
        from datetime import UTC, datetime

        headers["Retry-After"] = str(max(1, int((exc.retry_at - datetime.now(UTC)).total_seconds())))
    if isinstance(exc, AccountPendingError) and exc.note:
        content["note"] = exc.note
    if isinstance(exc, ResendTooSoonError):
        content["retry_after"] = exc.retry_after
        headers["Retry-After"] = str(exc.retry_after)
    return JSONResponse(status_code=status, content=content, headers=headers)


SECURITY_PATHS_PREFIX = "/api/v1/auth/me/"
RECOVERY_PATHS_PREFIX = "/api/v1/auth/recuperar"


def register_exception_handlers(app: FastAPI) -> None:
    """Registrar todos los handlers de excepciones."""
    from auth.domain.exceptions.recovery_exceptions import MSG_RECOVERY_FAILED, RecoveryError
    from auth.domain.exceptions.security_exceptions import MSG_PROFILE_FAILED, SecurityError

    @app.exception_handler(RecoveryError)
    async def recovery_error(request: Request, exc: RecoveryError) -> JSONResponse:
        content: dict[str, object] = {"error": type(exc).__name__, "message": exc.message}
        if exc.fields:
            content["fields"] = exc.fields
        return JSONResponse(status_code=exc.status, content=content, headers={"Cache-Control": "no-store"})

    @app.exception_handler(SecurityError)
    async def security_error(request: Request, exc: SecurityError) -> JSONResponse:
        content: dict[str, object] = {"error": type(exc).__name__, "message": exc.message}
        if exc.field:
            content["field"] = exc.field
        if exc.retry_after is not None:
            content["retry_after"] = exc.retry_after
        return JSONResponse(status_code=exc.status, content=content, headers={"Cache-Control": "no-store"})

    @app.exception_handler(AccountDecisionError)
    async def account_decision_error(request: Request, exc: AccountDecisionError) -> JSONResponse:
        status, code = (
            (409, "already_handled") if isinstance(exc, AccountAlreadyHandledError)
            else (422, "reason_required") if isinstance(exc, RejectionReasonRequiredError)
            else (403, "forbidden")
        )
        return JSONResponse(status_code=status, content={"error": code, "message": exc.message})

    @app.exception_handler(LoginError)
    async def login_error(request: Request, exc: LoginError) -> JSONResponse:
        return _login_error_response(exc)

    @app.exception_handler(EmailAlreadyRegisteredError)
    async def email_already_registered(
        request: Request, exc: EmailAlreadyRegisteredError
    ) -> JSONResponse:
        # 409 Conflict
        return JSONResponse(
            status_code=409,
            content={
                "error": "email_already_registered",
                "message": "Ya existe una cuenta registrada con este correo electrónico.",
                "fields": {"email": "Ya existe una cuenta registrada con este correo electrónico."},
            },
        )

    @app.exception_handler(UsernameAlreadyRegisteredError)
    async def username_already_registered(
        request: Request, exc: UsernameAlreadyRegisteredError
    ) -> JSONResponse:
        return JSONResponse(status_code=409, content={
            "error": "username_already_registered", "message": exc.message,
            "fields": {"username": exc.message},
        })




    @app.exception_handler(UserNotFoundError)
    async def user_not_found(
        request: Request, exc: UserNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={
                "error": "user_not_found",
                "message": "Usuario no encontrado",
            },
        )

    @app.exception_handler(AuthDomainError)
    async def auth_domain_error(
        request: Request, exc: AuthDomainError
    ) -> JSONResponse:
        # Catch-all para errores de dominio no clasificados
        logger.warning(f"Error de dominio no clasificado: {exc.message}")
        return JSONResponse(
            status_code=400,
            content={
                "error": "domain_error",
                "message": exc.message,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        if request.url.path.rstrip("/") in ("/api/v1/auth/register", "/api/v1/auth/usernames/availability"):
            messages = {
                "username": "El nombre de usuario solo puede tener letras sin tilde, números, punto y guion bajo, sin espacios.",
                "full_name": "Escriba su nombre completo, entre 3 y 100 caracteres.",
                "email": "El correo electrónico ingresado no tiene un formato válido.",
                "password": "La contraseña no cumple los requisitos mínimos de seguridad.",
                "confirm_password": "Las contraseñas no coinciden.",
                "policy_accepted": "Debe aceptar la política de tratamiento de datos personales para registrarse.",
            }
            fields: dict[str, str] = {}
            for error in exc.errors():
                loc = error.get("loc", ())
                field = str(loc[-1]) if len(loc) > 1 else "confirm_password"
                fields[field] = messages.get(field, "Todos los campos obligatorios deben ser diligenciados.")
            missing = any(e.get("type") == "missing" for e in exc.errors())
            return JSONResponse(status_code=422, headers={"Cache-Control": "no-store"}, content={
                "error": "validation_error", "fields": fields,
                "message": "Todos los campos obligatorios deben ser diligenciados." if missing else next(iter(fields.values())),
            })
        if request.url.path.startswith(ACCOUNT_PATHS_PREFIX):
            return JSONResponse(status_code=422, content={"error": "validation_error", "message": ACCOUNT_FAILED})
        if request.url.path.startswith(SECURITY_PATHS_PREFIX):
            return JSONResponse(status_code=422, content={"error": "validation_error", "message": MSG_PROFILE_FAILED})
        if request.url.path.startswith(RECOVERY_PATHS_PREFIX):
            return JSONResponse(status_code=422, headers={"Cache-Control": "no-store"},
                                content={"error": "validation_error", "message": MSG_RECOVERY_FAILED})
        if request.url.path.rstrip("/") in LOGIN_PATHS:
            # El caso de uso valida los campos del formulario; esto solo ocurre con peticiones mal formadas.
            return JSONResponse(status_code=422, headers={"Cache-Control": "no-store"}, content={
                "error": "validation_error", "message": MSG_UNEXPECTED,
            })
        first_error = exc.errors()[0] if exc.errors() else {}
        msg = first_error.get("msg", "Datos inválidos")
        return JSONResponse(
            status_code=422,
            content={
                "error": "validation_error",
                "message": msg
          },
        )

    @app.exception_handler(Exception)
    async def generic_error(request: Request, exc: Exception) -> JSONResponse:
        # 500 — solo para errores inesperados
        # SQL/validation exceptions can include passwords or PII in bound parameters.
        logger.error("Unhandled request error (%s)", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_error",
                "message": "No fue posible completar el registro. Intente nuevamente."
                if request.url.path.rstrip("/") == "/api/v1/auth/register"
                else MSG_UNEXPECTED if request.url.path.rstrip("/") in LOGIN_PATHS
                else LOGOUT_FAILED if request.url.path.rstrip("/") == "/api/v1/auth/logout"
                else ACCOUNT_FAILED if request.url.path.startswith(ACCOUNT_PATHS_PREFIX)
                else MSG_PROFILE_FAILED if request.url.path.startswith(SECURITY_PATHS_PREFIX)
                else MSG_RECOVERY_FAILED if request.url.path.startswith(RECOVERY_PATHS_PREFIX)
                else "Error interno del servidor. Intente más tarde",
            },
        )

    from auth.domain.exceptions.token_exceptions import (
        InvalidRefreshTokenError,
        TokenReuseDetectedError,
    )

    @app.exception_handler(InvalidRefreshTokenError)
    async def invalid_refresh_token(
        request: Request, exc: InvalidRefreshTokenError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={
                "error": "invalid_refresh_token",
                "message": exc.message,
            },
        )

    @app.exception_handler(TokenReuseDetectedError)
    async def token_reuse_detected(
        request: Request, exc: TokenReuseDetectedError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={
                "error": "token_reuse_detected",
                "message": exc.message,
            },
        )
