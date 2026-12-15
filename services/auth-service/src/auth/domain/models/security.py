"""Seguridad de la cuenta en Mi perfil (HU_NTP_05 A3 y A5)."""
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

# Celular colombiano: 10 números que empiezan por 3. Se guarda en formato E.164.
_CELULAR = re.compile(r"^3\d{9}$")


def normalize_phone(raw: str) -> str | None:
    digits = "".join(ch for ch in raw if ch.isdigit())
    if digits.startswith("57") and len(digits) == 12:
        digits = digits[2:]
    return f"+57{digits}" if _CELULAR.match(digits) else None


@dataclass
class PhoneCheck:
    user_id: UUID
    phone: str
    code_hash: str
    expires_at: datetime
    attempts: int = 0
    used_at: datetime | None = None
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class SecuritySummary:
    """Lo que muestra la sección «Verificación en dos pasos» (M-20, W-15)."""

    two_factor_enabled: bool
    always_on: bool
    email: str | None
    phone_last4: str | None
    totp_configured: bool

    @property
    def has_method(self) -> bool:
        return bool(self.email) or self.phone_last4 is not None or self.totp_configured


@dataclass(frozen=True)
class TotpSetup:
    secret: str
    uri: str

    @property
    def grouped(self) -> str:
        """«JBSW Y3DP EHPK 3PXP»: de cuatro en cuatro para copiarla a mano (W-15c)."""
        return " ".join(self.secret[i : i + 4] for i in range(0, len(self.secret), 4))
