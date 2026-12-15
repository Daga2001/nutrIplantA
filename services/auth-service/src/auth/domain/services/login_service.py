"""
Caso de uso HU_NTP_02: iniciar sesión con usuario o correo y contraseña.

Reglas:
- Numeral 3: campos obligatorios, credenciales y estado de la cuenta, en ese orden.
- Numeral 4.5 y A1: 5 intentos fallidos seguidos sobre la misma cuenta, se escriba
  el usuario o el correo, bloquean 15 minutos. El mensaje es el mismo exista o no
  la cuenta (también se cuentan los intentos sobre cuentas que no existen).
- A4 y decisión de David: quien entra por la plataforma que no le corresponde se
  trata como si la cuenta no existiera; su contraseña ni siquiera se compara.
- A2: segundo paso obligatorio para administradores y opcional para los demás.
  Código de 6 números; por correo o SMS vence en 5 minutos, sirve una vez y
  admite 3 intentos; en la app de códigos cambia cada 30 segundos.
- T7: cada inicio de sesión e intento fallido queda en el registro de seguridad.
"""
import hashlib
import re
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from auth.domain.exceptions.login_exceptions import (
    AccountPendingError,
    AccountUnavailableError,
    ChallengeExpiredError,
    InvalidLoginError,
    LoginEmailFormatError,
    LoginFieldsMissingError,
    LoginLockedError,
    ResendTooSoonError,
    SecondStepMethodUnavailableError,
    VerificationAttemptsExceededError,
    VerificationCodeExpiredError,
    VerificationCodeInvalidError,
)
from auth.domain.models.login import (
    IssuedSession,
    LoginChallenge,
    LoginClient,
    LoginOutcome,
    LoginResult,
    SecondStepMethod,
    SecondStepOption,
    SecondStepRequired,
    role_allowed_on,
    second_step_options,
)
from auth.domain.models.user import User, UserStatus
from auth.domain.repositories.i_login_security import (
    ILoginAttemptRepository,
    ILoginChallengeRepository,
    ILoginEventRepository,
    ITotpService,
    ITransaction,
    IVerificationCodeSender,
)
from auth.domain.repositories.i_password_hasher import IPasswordHasher
from auth.domain.repositories.i_user_repository import IUserRepository
from auth.domain.services.session_service import SessionService

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CODE_RE = re.compile(r"^\d{6}$")
MAX_IDENTIFIER = 100
MAX_PASSWORD = 64

# Se calcula una sola vez por proceso para que todas las respuestas tarden lo mismo.
_DUMMY_HASH: dict[int, str] = {}


class LoginService:
    LOCK_THRESHOLD = 5
    LOCK_TIME = timedelta(minutes=15)
    CHALLENGE_TIME = timedelta(minutes=15)
    CODE_TIME = timedelta(minutes=5)
    CODE_MAX_ATTEMPTS = 3
    RESEND_WAIT = timedelta(seconds=30)
    MAX_SENDS = 5

    def __init__(
        self,
        *,
        users: IUserRepository,
        hasher: IPasswordHasher,
        attempts: ILoginAttemptRepository,
        events: ILoginEventRepository,
        challenges: ILoginChallengeRepository,
        sessions: SessionService,
        code_sender: IVerificationCodeSender,
        totp: ITotpService | None,
        transaction: ITransaction,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._users = users
        self._hasher = hasher
        self._attempts = attempts
        self._events = events
        self._challenges = challenges
        self._sessions = sessions
        self._sender = code_sender
        self._totp = totp
        self._tx = transaction
        self._clock = clock

    # ------------------------------------------------------------------
    # Contraseña
    # ------------------------------------------------------------------
    async def login(
        self, identifier: str, password: str, client: LoginClient, remember: bool
    ) -> LoginResult:
        identifier = (identifier or "").strip()
        if not identifier or not password:
            raise LoginFieldsMissingError()
        is_email = "@" in identifier
        if is_email and (len(identifier) > MAX_IDENTIFIER or not EMAIL_RE.match(identifier)):
            raise LoginEmailFormatError()

        user = None
        if len(identifier) <= MAX_IDENTIFIER:
            user = await (
                self._users.find_by_email(identifier.lower())
                if is_email
                else self._users.find_by_username(identifier)
            )
        allowed = user is not None and role_allowed_on(user.role, client)
        key = self._attempt_key(user.id if allowed and user else None, client, identifier)
        now = self._clock()

        state = await self._attempts.get(key)
        if state.is_locked(now):
            assert state.locked_until is not None
            await self._record(user.id if allowed and user else None, client, LoginOutcome.LOCKED, now)
            raise LoginLockedError(state.locked_until)

        valid = False
        if allowed and user is not None:
            valid = self._hasher.verify(password, user.password_hash) and len(password) <= MAX_PASSWORD
        else:
            # Misma comparación costosa para que el tiempo de respuesta no revele si la cuenta existe.
            self._hasher.verify(password, self._dummy())

        if not valid or user is None:
            state = await self._attempts.register_failure(
                key, now, self.LOCK_THRESHOLD, now + self.LOCK_TIME
            )
            await self._record(user.id if allowed and user else None, client, LoginOutcome.INVALID_CREDENTIALS, now)
            if state.is_locked(now):
                assert state.locked_until is not None
                raise LoginLockedError(state.locked_until)
            raise InvalidLoginError(client)

        await self._attempts.reset(key)
        if user.status == UserStatus.PENDIENTE_APROBACION:
            await self._record(user.id, client, LoginOutcome.PENDING, now)
            raise AccountPendingError(has_email=bool(user.email))
        if not user.can_login():
            await self._record(user.id, client, LoginOutcome.UNAVAILABLE, now)
            raise AccountUnavailableError()

        if user.requires_second_step():
            options = second_step_options(user)
            if not options:
                # Un administrador sin ninguna forma configurada no puede pasar el segundo paso.
                raise SecondStepMethodUnavailableError()
            challenge = LoginChallenge(
                user_id=user.id, client=client, remember=remember,
                expires_at=now + self.CHALLENGE_TIME, created_at=now,
            )
            await self._challenges.save(challenge)
            await self._events.add(user.id, client, LoginOutcome.SECOND_STEP_REQUIRED, now)
            return SecondStepRequired(challenge.id, options, challenge.expires_at)

        session = await self._sessions.issue(user, remember)
        await self._events.add(user.id, client, LoginOutcome.SUCCESS, now)
        return session

    # ------------------------------------------------------------------
    # Segundo paso
    # ------------------------------------------------------------------
    async def send_code(self, challenge_id: UUID, method: SecondStepMethod) -> SecondStepOption:
        """Enviar un código por correo o SMS. Devuelve el destino enmascarado."""
        now = self._clock()
        challenge, user = await self._active_challenge(challenge_id, now)
        option = self._option(user, method)
        if method == SecondStepMethod.TOTP:
            raise SecondStepMethodUnavailableError()
        if challenge.last_sent_at is not None and now - challenge.last_sent_at < self.RESEND_WAIT:
            wait = self.RESEND_WAIT - (now - challenge.last_sent_at)
            raise ResendTooSoonError(max(1, int(wait.total_seconds()) + 1))
        if challenge.sends >= self.MAX_SENDS:
            challenge.consumed_at = now
            await self._challenges.save(challenge)
            await self._tx.commit()
            raise ChallengeExpiredError()

        code = f"{secrets.randbelow(10**6):06d}"
        challenge.method = method
        challenge.code_hash = self._hasher.hash(code)
        challenge.code_expires_at = now + self.CODE_TIME
        challenge.failed_attempts = 0
        challenge.sends += 1
        challenge.last_sent_at = now
        await self._challenges.save(challenge)
        # Si el envío falla, la transacción se deshace y no cuenta como envío.
        await self._sender.send(user, method, code, int(self.CODE_TIME.total_seconds() // 60), "login")
        return option

    async def verify(
        self, challenge_id: UUID, method: SecondStepMethod, code: str
    ) -> tuple[IssuedSession, LoginClient]:
        """Comprobar el código y emitir la sesión. Devuelve también la plataforma del intento."""
        now = self._clock()
        challenge, user = await self._active_challenge(challenge_id, now)
        self._option(user, method)
        code = (code or "").strip()

        if challenge.failed_attempts >= self.CODE_MAX_ATTEMPTS:
            raise VerificationAttemptsExceededError()

        if method == SecondStepMethod.TOTP:
            step = None
            if self._totp is not None and user.totp_secret_encrypted and CODE_RE.match(code):
                step = self._totp.verify(user.totp_secret_encrypted, code, now, user.totp_last_step)
            if step is None:
                await self._fail(challenge, user, now)
            user.totp_last_step = step
            await self._users.save(user)
        else:
            if challenge.method != method or challenge.code_hash is None or challenge.code_expires_at is None:
                raise VerificationCodeInvalidError()
            if now >= challenge.code_expires_at:
                raise VerificationCodeExpiredError()
            if not CODE_RE.match(code) or not self._hasher.verify(code, challenge.code_hash):
                await self._fail(challenge, user, now)

        challenge.consumed_at = now
        challenge.code_hash = None
        await self._challenges.save(challenge)
        session = await self._sessions.issue(user, challenge.remember)
        await self._events.add(user.id, challenge.client, LoginOutcome.SUCCESS, now)
        return session, challenge.client

    # ------------------------------------------------------------------
    async def _fail(self, challenge: LoginChallenge, user: User, now: datetime) -> None:
        challenge.failed_attempts += 1
        if challenge.failed_attempts >= self.CODE_MAX_ATTEMPTS:
            # El código ya no sirve: hay que pedir otro (o volver a entrar si es la app de códigos).
            challenge.code_hash = None
        await self._challenges.save(challenge)
        await self._events.add(user.id, challenge.client, LoginOutcome.SECOND_STEP_FAILED, now)
        await self._tx.commit()
        if challenge.failed_attempts >= self.CODE_MAX_ATTEMPTS:
            raise VerificationAttemptsExceededError()
        raise VerificationCodeInvalidError()

    async def _active_challenge(self, challenge_id: UUID, now: datetime) -> tuple[LoginChallenge, User]:
        challenge = await self._challenges.get(challenge_id)
        if challenge is None or not challenge.is_active(now):
            raise ChallengeExpiredError()
        user = await self._users.find_by_id(challenge.user_id)
        if user is None or not user.can_login() or not role_allowed_on(user.role, challenge.client):
            raise ChallengeExpiredError()
        return challenge, user

    @staticmethod
    def _option(user: User, method: SecondStepMethod) -> SecondStepOption:
        for option in second_step_options(user):
            if option.method == method:
                return option
        raise SecondStepMethodUnavailableError()

    @staticmethod
    def _attempt_key(user_id: UUID | None, client: LoginClient, identifier: str) -> str:
        if user_id is not None:
            return f"user:{user_id}"
        # Cuentas que no existen (o de otra plataforma): por lo escrito, sin guardarlo en claro.
        digest = hashlib.sha256(f"{client}:{identifier.lower()}".encode()).hexdigest()
        return f"id:{digest}"

    async def _record(self, user_id: UUID | None, client: LoginClient, outcome: LoginOutcome, now: datetime) -> None:
        await self._events.add(user_id, client, outcome, now)
        await self._tx.commit()

    def _dummy(self) -> str:
        key = id(type(self._hasher))
        if key not in _DUMMY_HASH:
            _DUMMY_HASH[key] = self._hasher.hash(secrets.token_urlsafe(16))
        return _DUMMY_HASH[key]
