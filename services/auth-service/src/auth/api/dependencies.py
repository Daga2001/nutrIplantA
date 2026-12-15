"""
Dependencias FastAPI para inyección por request.

Coordina el container global con la sesión de BD por request.
"""
from collections.abc import AsyncGenerator

import jwt as pyjwt
from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from auth.config import Settings
from auth.domain.services.account_approval_service import AccountApprovalService
from auth.domain.services.admin_service import AdminService
from auth.domain.services.auth_service import AuthService
from auth.domain.services.login_service import LoginService
from auth.domain.services.session_service import SessionService
from auth.domain.services.token_service import TokenService
from auth.infrastructure.notifications.account_decision_queue import (
    ProcrastinateAccountDecisionQueue,
)
from auth.infrastructure.notifications.http_code_sender import HttpVerificationCodeSender
from auth.infrastructure.notifications.procrastinate_queue import ProcrastinateRegistrationQueue
from auth.infrastructure.persistence.postgres_account_approval import (
    PostgresAccountApprovalRepository,
)
from auth.infrastructure.persistence.postgres_login_security import (
    PostgresLoginAttemptRepository,
    PostgresLoginChallengeRepository,
    PostgresLoginEventRepository,
    SessionTransaction,
)
from auth.infrastructure.persistence.postgres_refresh_token_repository import (
    PostgresRefreshTokenRepository,
)
from auth.infrastructure.persistence.postgres_user_repository import (
    PostgresUserRepository,
)
from auth.infrastructure.persistence.registration_transaction import PostgresRegistrationTransaction
from auth.infrastructure.security.totp_service import FernetTotpService


async def get_settings_dep(request: Request) -> Settings:
    """Obtener Settings desde el container."""
    settings: Settings = request.app.state.container.config()
    return settings


async def get_db_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """Sesión de BD por request, con cierre automático."""
    session_factory = request.app.state.container.session_factory()
    async with session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_user_repository(
    session: AsyncSession = Depends(get_db_session),
) -> PostgresUserRepository:
    """Construir el repositorio con la sesión actual."""
    return PostgresUserRepository(session=session)


async def get_auth_service(
    request: Request,
    user_repository: PostgresUserRepository = Depends(get_user_repository),
    session: AsyncSession = Depends(get_db_session),
) -> AuthService:
    """Construir el AuthService con sus dependencias."""
    password_hasher = request.app.state.container.password_hasher()
    return AuthService(
        user_repository=user_repository,
        password_hasher=password_hasher,
        registration_queue=ProcrastinateRegistrationQueue(session),
        registration_transaction=PostgresRegistrationTransaction(session),
    )


async def get_session_service(
    request: Request,
    user_repository: PostgresUserRepository = Depends(get_user_repository),
    session: AsyncSession = Depends(get_db_session),
) -> SessionService:
    """Construir el SessionService con persistencia real en PostgreSQL."""
    token_service: TokenService = request.app.state.container.token_service()
    return SessionService(
        token_service=token_service,
        refresh_token_repo=PostgresRefreshTokenRepository(session=session),
        user_repo=user_repository,
    )


async def get_login_service(
    request: Request,
    user_repository: PostgresUserRepository = Depends(get_user_repository),
    session: AsyncSession = Depends(get_db_session),
    session_service: SessionService = Depends(get_session_service),
) -> LoginService:
    """Construir el caso de uso de inicio de sesión (HU_NTP_02)."""
    settings: Settings = request.app.state.container.config()
    return LoginService(
        users=user_repository,
        hasher=request.app.state.container.password_hasher(),
        attempts=PostgresLoginAttemptRepository(session),
        events=PostgresLoginEventRepository(session),
        challenges=PostgresLoginChallengeRepository(session),
        sessions=session_service,
        code_sender=HttpVerificationCodeSender(settings.diagnostico_internal_url, settings.internal_api_token),
        totp=FernetTotpService(settings.totp_encryption_key) if settings.totp_encryption_key else None,
        transaction=SessionTransaction(session),
    )


async def get_account_approval_service(
    user_repository: PostgresUserRepository = Depends(get_user_repository),
    session: AsyncSession = Depends(get_db_session),
) -> AccountApprovalService:
    """HU_NTP_42: aprobar o rechazar cuentas de investigador."""
    return AccountApprovalService(
        user_repository,
        PostgresAccountApprovalRepository(session),
        ProcrastinateAccountDecisionQueue(session),
    )


async def get_admin_service(
    user_repository: PostgresUserRepository = Depends(get_user_repository),
) -> AdminService:
    """Construir el AdminService."""
    return AdminService(user_repository=user_repository)


async def get_current_claims(
    request: Request,
    authorization: str = Header(..., alias="Authorization"),
) -> dict[str, object]:
    """
    Valida el JWT del header Authorization y retorna los claims.
    Lanza 401 si el token es inválido o expirado.
    """
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Token no proporcionado")
    token = authorization.removeprefix("Bearer ")
    token_service: TokenService = request.app.state.container.token_service()
    try:
        return token_service.decode_token(token)
    except pyjwt.ExpiredSignatureError as err:
        raise HTTPException(status_code=401, detail="Token expirado") from err
    except pyjwt.InvalidTokenError as err:
        raise HTTPException(status_code=401, detail="Token inválido") from err


async def require_admin(
    claims: dict[str, object] = Depends(get_current_claims),
) -> dict[str, object]:
    """Requiere que el token tenga rol ADMIN. Lanza 403 si no."""
    if claims.get("role") != "ADMIN":
        raise HTTPException(status_code=403, detail="Se requiere rol ADMIN")
    return claims
