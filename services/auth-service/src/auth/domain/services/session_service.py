"""
Servicio de sesión: emisión, cierre y rotación de refresh tokens.

Reglas (DAS v3.0, sección 8.1 y decisiones del 5 nov 2026):
- Access token de 15 minutos y refresh token con rotación obligatoria.
- «Recordarme»: 30 días; sin marcar, 7 días; administradores siempre 7 días.
- Tolerancia de 30 segundos: si la respuesta de una rotación se perdió por
  mala señal, el mismo token se puede usar otra vez durante 30 s y recibe el
  mismo token hijo. Pasado ese tiempo, reusarlo cierra todas las sesiones.
"""
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from auth.domain.exceptions.token_exceptions import (
    InvalidRefreshTokenError,
    TokenReuseDetectedError,
)
from auth.domain.models.login import IssuedSession, SessionUser
from auth.domain.models.refresh_token import RefreshToken
from auth.domain.models.user import User, UserRole
from auth.domain.repositories.i_refresh_token_repository import IRefreshTokenRepository
from auth.domain.repositories.i_user_repository import IUserRepository
from auth.domain.services.token_service import TokenService

REMEMBER_DAYS = 30
DEFAULT_DAYS = 7
REUSE_GRACE = timedelta(seconds=30)


def refresh_lifetime_days(user: User, remember: bool) -> int:
    if user.role == UserRole.ADMIN:
        return DEFAULT_DAYS
    return REMEMBER_DAYS if remember else DEFAULT_DAYS


class SessionService:
    """Caso de uso: gestión de sesiones de usuario."""

    def __init__(
        self,
        token_service: TokenService,
        refresh_token_repo: IRefreshTokenRepository,
        user_repo: IUserRepository,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._token = token_service
        self._rt_repo = refresh_token_repo
        self._user_repo = user_repo
        self._clock = clock

    async def issue(self, user: User, remember: bool) -> IssuedSession:
        """Emitir el par de tokens para una persona ya autenticada."""
        remember = remember and user.role != UserRole.ADMIN
        now = self._clock()
        refresh = RefreshToken(
            user_id=user.id,
            expires_at=now + timedelta(days=refresh_lifetime_days(user, remember)),
            remember=remember,
            created_at=now,
        )
        await self._rt_repo.save(refresh)
        return IssuedSession(
            access_token=self._token.create_access_token(user),
            refresh_token=str(refresh.jti),
            refresh_expires_at=refresh.expires_at,
            remember=remember,
            user=SessionUser.of(user),
        )

    async def logout(self, refresh_token_jti: UUID) -> None:
        """Cerrar sesión revocando el refresh token. Idempotente."""
        token = await self._rt_repo.find_by_jti(refresh_token_jti)
        if token and not token.is_revoked:
            token.revoke()
            await self._rt_repo.save(token)

    async def refresh(self, refresh_token_jti: UUID) -> IssuedSession:
        """
        Rotar el refresh token y emitir un nuevo par.

        Si detecta reuso de un token ya rotado fuera de la tolerancia, revoca
        todos los tokens del usuario (posible robo) y lanza TokenReuseDetectedError.
        """
        token = await self._rt_repo.find_by_jti(refresh_token_jti)
        if token is None:
            raise InvalidRefreshTokenError()

        if not token.is_valid:
            child = await self._rt_repo.find_child(token.jti)
            if child is None:
                # Revocado por cierre de sesión o vencido: no es reuso.
                raise InvalidRefreshTokenError()
            now = self._clock()
            within_grace = token.revoked_at is not None and now - token.revoked_at <= REUSE_GRACE
            if within_grace and child.is_valid:
                user = await self._active_user(token.user_id)
                return self._session_for(user, child)
            await self._rt_repo.revoke_all_for_user(token.user_id)
            raise TokenReuseDetectedError()

        user = await self._active_user(token.user_id)
        new_refresh = token.rotate(refresh_lifetime_days(user, token.remember))
        await self._rt_repo.save(token)
        await self._rt_repo.save(new_refresh)
        return self._session_for(user, new_refresh)

    async def _active_user(self, user_id: UUID) -> User:
        user = await self._user_repo.find_by_id(user_id)
        if user is None or not user.can_login():
            await self._rt_repo.revoke_all_for_user(user_id)
            raise InvalidRefreshTokenError()
        return user

    def _session_for(self, user: User, refresh: RefreshToken) -> IssuedSession:
        return IssuedSession(
            access_token=self._token.create_access_token(user),
            refresh_token=str(refresh.jti),
            refresh_expires_at=refresh.expires_at,
            remember=refresh.remember,
            user=SessionUser.of(user),
        )
