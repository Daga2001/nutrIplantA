"""
Modelos de dominio del inicio de sesión (HU_NTP_02).

Puros: no conocen FastAPI ni SQLAlchemy.
"""
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from auth.domain.models.user import User, UserRole


class LoginClient(StrEnum):
    """Plataforma desde la que entra la persona (A4: clientes por rol)."""

    WEB = "web"
    APP = "app"


# A4: agricultores y supervisores entran por la app; investigadores y administradores, por la web.
ROLES_BY_CLIENT: dict[LoginClient, frozenset[UserRole]] = {
    LoginClient.APP: frozenset({UserRole.AGRICULTOR, UserRole.SUPERVISOR}),
    LoginClient.WEB: frozenset({UserRole.INVESTIGADOR, UserRole.ADMIN}),
}


def role_allowed_on(role: UserRole | None, client: LoginClient) -> bool:
    return role is not None and role in ROLES_BY_CLIENT[client]


class SecondStepMethod(StrEnum):
    """Formas de recibir o generar el código del segundo paso (A2)."""

    EMAIL = "email"
    SMS = "sms"
    TOTP = "totp"


@dataclass(frozen=True)
class SecondStepOption:
    """Una forma disponible, con el destino enmascarado que se muestra en pantalla."""

    method: SecondStepMethod
    destination: str | None = None


def mask_email(email: str) -> str:
    """car•••@correo.com, como en M-01d."""
    local, _, domain = email.partition("@")
    return f"{local[:3]}•••@{domain}"


def mask_phone(phone: str) -> str:
    """Últimos 4 números; la pantalla dice «Celular terminado en 4567»."""
    digits = "".join(ch for ch in phone if ch.isdigit())
    return digits[-4:]


def second_step_options(user: User) -> list[SecondStepOption]:
    """Solo las formas que la persona configuró. El correo va primero porque es la forma por defecto."""
    options: list[SecondStepOption] = []
    if user.email:
        options.append(SecondStepOption(SecondStepMethod.EMAIL, mask_email(user.email)))
    if user.has_verified_phone and user.phone:
        options.append(SecondStepOption(SecondStepMethod.SMS, mask_phone(user.phone)))
    if user.has_totp:
        options.append(SecondStepOption(SecondStepMethod.TOTP))
    return options


@dataclass
class LoginAttemptState:
    """Intentos fallidos seguidos sobre una misma cuenta (numeral 4.5)."""

    key: str
    failed_count: int = 0
    locked_until: datetime | None = None

    def is_locked(self, now: datetime) -> bool:
        return self.locked_until is not None and now < self.locked_until


class LoginOutcome(StrEnum):
    """Resultado que queda en el registro de seguridad (T7). Nunca guarda contraseñas ni códigos."""

    SUCCESS = "success"
    INVALID_CREDENTIALS = "invalid_credentials"
    LOCKED = "locked"
    PENDING = "pending"
    UNAVAILABLE = "unavailable"
    SECOND_STEP_REQUIRED = "second_step_required"
    SECOND_STEP_FAILED = "second_step_failed"


@dataclass
class LoginChallenge:
    """
    Segundo paso pendiente después de una contraseña correcta.

    El código de correo o SMS solo se guarda como hash, vence en 5 minutos,
    sirve una vez y admite 3 intentos.
    """

    user_id: UUID
    client: LoginClient
    remember: bool
    expires_at: datetime
    id: UUID = field(default_factory=uuid4)
    method: SecondStepMethod | None = None
    code_hash: str | None = None
    code_expires_at: datetime | None = None
    failed_attempts: int = 0
    sends: int = 0
    last_sent_at: datetime | None = None
    consumed_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def is_active(self, now: datetime) -> bool:
        return self.consumed_at is None and now < self.expires_at


@dataclass(frozen=True)
class SessionUser:
    """Datos mínimos que necesitan la web y la app para saludar y mostrar el menú."""

    id: UUID
    username: str | None
    full_name: str
    role: UserRole
    email: str | None

    @classmethod
    def of(cls, user: User) -> "SessionUser":
        assert user.role is not None
        return cls(user.id, user.username, user.full_name, user.role, user.email)


@dataclass(frozen=True)
class IssuedSession:
    """Par de tokens emitido al terminar el inicio de sesión."""

    access_token: str
    refresh_token: str
    refresh_expires_at: datetime
    remember: bool
    user: SessionUser


@dataclass(frozen=True)
class SecondStepRequired:
    """La contraseña fue correcta pero falta el código (A2)."""

    challenge_id: UUID
    options: list[SecondStepOption]
    expires_at: datetime


LoginResult = IssuedSession | SecondStepRequired
