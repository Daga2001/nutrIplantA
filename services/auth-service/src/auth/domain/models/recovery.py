"""Recuperación de la contraseña (HU_NTP_03). Modelos puros, sin SQLAlchemy ni FastAPI."""
import hashlib
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

from auth.domain.models.user import User

# Reglas del numeral 2.3 de HU_NTP_01: 8 a 64 caracteres, mayúscula, minúscula, número y especial.
PASSWORD_PATTERN = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*[0-9])(?=.*[^\w\s]|.*_).{8,64}$")


def hash_token(token: str) -> str:
    """El token de 256 bits ya es aleatorio: basta un SHA-256 para no guardarlo en claro (T1)."""
    return hashlib.sha256(token.encode()).hexdigest()


@dataclass
class PasswordReset:
    user_id: UUID
    token_hash: str
    expires_at: datetime
    id: UUID = field(default_factory=uuid4)
    used_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def usable(self, now: datetime) -> bool:
        return self.used_at is None and now < self.expires_at


@dataclass(frozen=True)
class ResetDispatch:
    """Lo que falta para enviar el correo después de responder (mismo tiempo de respuesta siempre)."""

    user: User
    link: str
    minutes: int


@dataclass(frozen=True)
class ResetLinkInfo:
    """Lo que muestra la pantalla «Crear contraseña nueva»: la cuenta y la plataforma de la persona."""

    account: str
    platform: str
