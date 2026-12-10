"""
HU_NTP_05, parte de seguridad de Mi perfil:

- A3: celular opcional, comprobado con un código por SMS (6 números, 5 minutos,
  un solo uso y 3 intentos; T3).
- A5: verificación en dos pasos encendida o apagada por la persona; siempre
  activa para los administradores. App de códigos con su clave cifrada (T3).
- T4: cada quien cambia solo lo suyo: el usuario sale del token, nunca del cliente.
"""
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from auth.domain.exceptions.login_exceptions import CodeDeliveryError
from auth.domain.exceptions.security_exceptions import (
    MSG_ADMIN_ALWAYS,
    MSG_CODE_ATTEMPTS,
    MSG_CODE_DELIVERY,
    MSG_CODE_EXPIRED,
    MSG_CODE_INVALID,
    MSG_NO_METHOD,
    MSG_PHONE_FORMAT,
    MSG_PROFILE_FAILED,
    MSG_RESEND_WAIT,
    MSG_TOTP_NOT_STARTED,
    SecurityDeliveryError,
    SecurityError,
    SecurityForbiddenError,
    SecurityWaitError,
)
from auth.domain.models.login import mask_phone
from auth.domain.models.security import PhoneCheck, SecuritySummary, TotpSetup, normalize_phone
from auth.domain.models.user import User, UserRole
from auth.domain.repositories.i_login_security import ITotpService, ITransaction
from auth.domain.repositories.i_password_hasher import IPasswordHasher
from auth.domain.repositories.i_security import IPhoneCheckRepository, IPhoneCodeSender
from auth.domain.repositories.i_user_repository import IUserRepository

CODE_MINUTES = 5
MAX_ATTEMPTS = 3
RESEND_SECONDS = 30


class SecurityService:
    def __init__(
        self,
        users: IUserRepository,
        checks: IPhoneCheckRepository,
        hasher: IPasswordHasher,
        sender: IPhoneCodeSender,
        totp: ITotpService | None,
        transaction: ITransaction,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._users = users
        self._checks = checks
        self._hasher = hasher
        self._sender = sender
        self._totp = totp
        self._tx = transaction
        self._clock = clock

    async def _user(self, user_id: UUID) -> User:
        user = await self._users.find_by_id(user_id)
        if user is None or not user.can_login():
            raise SecurityForbiddenError(MSG_PROFILE_FAILED)
        return user

    @staticmethod
    def _summary(user: User) -> SecuritySummary:
        return SecuritySummary(
            two_factor_enabled=user.requires_second_step(),
            always_on=user.role == UserRole.ADMIN,
            email=user.email,
            phone_last4=mask_phone(user.phone) if user.has_verified_phone and user.phone else None,
            totp_configured=user.has_totp,
        )

    async def summary(self, user_id: UUID) -> SecuritySummary:
        return self._summary(await self._user(user_id))

    # ------------------------------------------------------- dos pasos (A5)
    async def set_two_factor(self, user_id: UUID, enabled: bool) -> SecuritySummary:
        user = await self._user(user_id)
        if user.role == UserRole.ADMIN:
            if not enabled:
                raise SecurityForbiddenError(MSG_ADMIN_ALWAYS)
            return self._summary(user)
        if enabled and not self._summary(user).has_method:
            raise SecurityError(MSG_NO_METHOD, "dos_pasos")
        user.two_factor_enabled = enabled
        user.updated_at = self._clock()
        await self._users.save(user)
        return self._summary(user)

    # --------------------------------------------------------- celular (A3)
    async def send_phone_code(self, user_id: UUID, raw_phone: str) -> tuple[str, int]:
        user = await self._user(user_id)
        phone = normalize_phone(raw_phone or "")
        if phone is None:
            raise SecurityError(MSG_PHONE_FORMAT, "celular")
        now = self._clock()
        previous = await self._checks.latest(user.id)
        if previous is not None and previous.used_at is None:
            wait = RESEND_SECONDS - int((now - previous.created_at).total_seconds())
            if wait > 0:
                raise SecurityWaitError(MSG_RESEND_WAIT.format(seconds=wait), "codigo", retry_after=wait)
        code = f"{secrets.randbelow(10**6):06d}"
        check = PhoneCheck(
            user_id=user.id, phone=phone, code_hash=self._hasher.hash(code),
            expires_at=now + timedelta(minutes=CODE_MINUTES), created_at=now,
        )
        await self._checks.save(check)
        await self._tx.commit()
        try:
            await self._sender.send_phone_check(user, phone, code, CODE_MINUTES)
        except CodeDeliveryError as exc:
            raise SecurityDeliveryError(MSG_CODE_DELIVERY, "celular") from exc
        return mask_phone(phone), RESEND_SECONDS

    async def verify_phone(self, user_id: UUID, raw_phone: str, code: str) -> SecuritySummary:
        user = await self._user(user_id)
        phone = normalize_phone(raw_phone or "")
        if phone is None:
            raise SecurityError(MSG_PHONE_FORMAT, "celular")
        check = await self._checks.latest(user.id)
        if check is None or check.used_at is not None or check.phone != phone:
            raise SecurityError(MSG_CODE_INVALID, "codigo")
        now = self._clock()
        if check.attempts >= MAX_ATTEMPTS:
            raise SecurityError(MSG_CODE_ATTEMPTS, "codigo")
        if now >= check.expires_at:
            raise SecurityError(MSG_CODE_EXPIRED, "codigo")
        code = (code or "").strip()
        if not (len(code) == 6 and code.isdigit() and self._hasher.verify(code, check.code_hash)):
            check.attempts += 1
            await self._checks.save(check)
            await self._tx.commit()
            raise SecurityError(MSG_CODE_ATTEMPTS if check.attempts >= MAX_ATTEMPTS else MSG_CODE_INVALID, "codigo")
        check.used_at = now
        await self._checks.save(check)
        user.phone = phone
        user.phone_verified_at = now
        user.updated_at = now
        await self._users.save(user)
        return self._summary(user)

    # ---------------------------------------------------- app de códigos (A5)
    def _totp_service(self) -> ITotpService:
        if self._totp is None:
            raise SecurityDeliveryError(MSG_PROFILE_FAILED)
        return self._totp

    async def start_totp(self, user_id: UUID) -> TotpSetup:
        totp = self._totp_service()
        # Fila bloqueada: si la pantalla pide la clave dos veces a la vez, las dos reciben la misma.
        user = await self._users.find_by_id_for_update(user_id)
        if user is None or not user.can_login():
            raise SecurityForbiddenError(MSG_PROFILE_FAILED)
        pending = totp.reveal(user.totp_pending_secret_encrypted) if user.totp_pending_secret_encrypted else None
        if pending is not None:
            secret = pending
        else:
            secret, encrypted = totp.new_secret()
            user.totp_pending_secret_encrypted = encrypted
            await self._users.save(user)
        cuenta = user.username or user.email or str(user.id)
        return TotpSetup(secret=secret, uri=totp.provisioning_uri(secret, cuenta))

    async def activate_totp(self, user_id: UUID, code: str) -> SecuritySummary:
        user = await self._user(user_id)
        totp = self._totp_service()
        if not user.totp_pending_secret_encrypted:
            raise SecurityError(MSG_TOTP_NOT_STARTED, "codigo")
        code = (code or "").replace(" ", "")
        step = totp.verify(user.totp_pending_secret_encrypted, code, self._clock(), None) if code.isdigit() else None
        if step is None:
            raise SecurityError(MSG_CODE_INVALID, "codigo")
        user.totp_secret_encrypted = user.totp_pending_secret_encrypted
        user.totp_pending_secret_encrypted = None
        user.totp_confirmed_at = self._clock()
        user.totp_last_step = step
        user.updated_at = self._clock()
        await self._users.save(user)
        return self._summary(user)
