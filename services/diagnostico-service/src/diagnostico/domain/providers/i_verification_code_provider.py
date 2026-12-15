"""Puerto para enviar códigos de verificación por correo o SMS (ADR-10). Sin tipos del proveedor."""
from dataclasses import dataclass
from typing import Literal, Protocol

Channel = Literal["email", "sms"]


@dataclass(frozen=True)
class VerificationCodeMessage:
    channel: Channel
    purpose: str
    recipient_id: str
    recipient_name: str
    email: str | None
    phone: str | None
    code: str
    expires_minutes: int


class IVerificationCodeProvider(Protocol):
    async def send_verification_code(self, message: VerificationCodeMessage) -> None:
        """Lanza TransientNotificationError o PermanentNotificationError si no se aceptó."""
        ...
