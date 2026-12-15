"""
HU_NTP_03 · Recuperar la contraseña.

- La respuesta a «Enviar enlace» es siempre la misma, exista o no la cuenta (numeral 3).
- El enlace dura 30 minutos, sirve una vez y se guarda solo su hash (T1).
- Al guardar la contraseña nueva se cierran todas las sesiones (T2), se quita el
  bloqueo por intentos fallidos (A6) y se encola «Su contraseña fue cambiada» (T3).
"""
import logging
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from auth.domain.exceptions.recovery_exceptions import (
    MSG_EMAIL_FORMAT,
    MSG_IDENTIFIER_MISSING,
    MSG_PASSWORD_MISMATCH,
    MSG_PASSWORD_RULES,
    RecoveryError,
    RecoveryLinkInvalidError,
)
from auth.domain.models.login import LoginClient, role_allowed_on
from auth.domain.models.recovery import (
    PASSWORD_PATTERN,
    PasswordReset,
    ResetDispatch,
    ResetLinkInfo,
    hash_token,
)
from auth.domain.models.user import User, UserStatus
from auth.domain.repositories.i_login_security import ILoginAttemptRepository
from auth.domain.repositories.i_password_hasher import IPasswordHasher
from auth.domain.repositories.i_recovery import IPasswordChangedQueue, IPasswordResetRepository
from auth.domain.repositories.i_refresh_token_repository import IRefreshTokenRepository
from auth.domain.repositories.i_user_repository import IUserRepository
from auth.domain.services.login_service import EMAIL_RE, MAX_IDENTIFIER

logger = logging.getLogger(__name__)

LINK_MINUTES = 30
# Entre dos enlaces a la misma cuenta: evita llenarle el correo a alguien con pedidos repetidos.
RESEND_SECONDS = 60
MAX_TOKEN = 128
RECOVERABLE = (UserStatus.APROBADO, UserStatus.PENDIENTE_APROBACION)


class RecoveryService:
    def __init__(
        self,
        *,
        users: IUserRepository,
        resets: IPasswordResetRepository,
        refresh_tokens: IRefreshTokenRepository,
        attempts: ILoginAttemptRepository,
        hasher: IPasswordHasher,
        changed_queue: IPasswordChangedQueue,
        reset_url: str,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._users = users
        self._resets = resets
        self._refresh = refresh_tokens
        self._attempts = attempts
        self._hasher = hasher
        self._queue = changed_queue
        self._reset_url = reset_url
        self._clock = clock

    async def request(self, identifier: str) -> ResetDispatch | None:
        """Numerales 2 y 3 con A1. Devuelve qué enviar, o None si no hay nada que enviar."""
        identifier = (identifier or "").strip()
        if not identifier:
            raise RecoveryError(MSG_IDENTIFIER_MISSING, {"identificador": MSG_IDENTIFIER_MISSING})
        is_email = "@" in identifier
        if is_email and (len(identifier) > MAX_IDENTIFIER or not EMAIL_RE.match(identifier)):
            raise RecoveryError(MSG_EMAIL_FORMAT, {"identificador": MSG_EMAIL_FORMAT})
        if len(identifier) > MAX_IDENTIFIER:
            return None
        user = await (
            self._users.find_by_email(identifier.lower()) if is_email else self._users.find_by_username(identifier)
        )
        if user is None or not user.email or user.role is None or user.status not in RECOVERABLE:
            return None
        now = self._clock()
        last = await self._resets.latest_created_at(user.id)
        if last is not None and now - last < timedelta(seconds=RESEND_SECONDS):
            return None
        token = secrets.token_urlsafe(32)
        # Solo sirve el último enlace: los anteriores quedan sin uso.
        await self._resets.close_all(user.id, now)
        await self._resets.add(PasswordReset(
            user_id=user.id, token_hash=hash_token(token),
            expires_at=now + timedelta(minutes=LINK_MINUTES), created_at=now,
        ))
        return ResetDispatch(user=user, link=f"{self._reset_url}#token={token}", minutes=LINK_MINUTES)

    async def check(self, token: str) -> ResetLinkInfo:
        """Numeral 4: al abrir la pantalla se valida que el enlace siga vigente y sin usar."""
        _, user = await self._usable(token)
        return self._info(user)

    async def reset(self, token: str, password: str, confirmation: str) -> ResetLinkInfo:
        reset, user = await self._usable(token)
        fields: dict[str, str] = {}
        if not password or len(password) > 64 or not PASSWORD_PATTERN.match(password):
            fields["password"] = MSG_PASSWORD_RULES
        if password != confirmation:
            fields["confirmacion"] = MSG_PASSWORD_MISMATCH
        if fields:
            raise RecoveryError(next(iter(fields.values())), fields)
        now = self._clock()
        # Dos pestañas con el mismo enlace: solo la primera que guarde lo usa.
        if not await self._resets.consume(reset.id, now):
            raise RecoveryLinkInvalidError()
        user.password_hash = self._hasher.hash(password)
        user.updated_at = now
        await self._users.save(user)
        await self._resets.close_all(user.id, now)
        await self._refresh.revoke_all_for_user(user.id)
        await self._attempts.reset(f"user:{user.id}")
        await self._queue.enqueue(user.id, now)
        logger.info("password_reset_completed user=%s", user.id)
        return self._info(user)

    async def _usable(self, token: str) -> tuple[PasswordReset, User]:
        if not token or len(token) > MAX_TOKEN:
            raise RecoveryLinkInvalidError()
        reset = await self._resets.find_by_hash(hash_token(token))
        if reset is None or not reset.usable(self._clock()):
            raise RecoveryLinkInvalidError()
        user = await self._users.find_by_id(reset.user_id)
        if user is None or user.role is None or user.status not in RECOVERABLE:
            raise RecoveryLinkInvalidError()
        return reset, user

    @staticmethod
    def _info(user: User) -> ResetLinkInfo:
        web = role_allowed_on(user.role, LoginClient.WEB)
        return ResetLinkInfo(account=user.email or user.username or "", platform="web" if web else "app")


