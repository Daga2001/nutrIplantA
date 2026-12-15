"""HU_NTP_03: correos de recuperación (C-01 / C-W01) y de contraseña cambiada (C-02 / C-W02)."""
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class PasswordResetLinkMessage:
    """El enlace lleva el token: viaja solo en la petición privada y nunca se guarda ni se registra."""

    recipient_id: str
    recipient_name: str
    email: str
    link: str
    expires_minutes: int


@dataclass(frozen=True)
class PasswordChangedNotice:
    user_id: UUID
    first_name: str
    email: str
    changed_at: datetime


class IPasswordResetLinkProvider(Protocol):
    async def send_password_reset_link(self, message: PasswordResetLinkMessage) -> None:
        """Lanza TransientNotificationError o PermanentNotificationError si no se aceptó."""
        ...


class IPasswordChangedProvider(Protocol):
    async def password_changed(self, notice: PasswordChangedNotice) -> None: ...
