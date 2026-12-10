"""Seguridad de Mi perfil (HU_NTP_05 A3 y A5): textos del backlog y del prototipo."""
from auth.domain.exceptions.login_exceptions import (
    MSG_CODE_ATTEMPTS,
    MSG_CODE_DELIVERY,
    MSG_CODE_EXPIRED,
    MSG_CODE_INVALID,
    MSG_RESEND_WAIT,
)

# Backlog HU_NTP_05, numerales 5 y 6.
MSG_PROFILE_OK = "La información del perfil fue actualizada correctamente."
MSG_PROFILE_FAILED = "No fue posible actualizar la información del perfil. Intente nuevamente."
# Prototipo W-15a.
MSG_ADMIN_ALWAYS = (
    "Para los administradores no se puede deshabilitar desde aquí: es obligatoria mientras la opción "
    "esté habilitada en Seguridad de la plataforma."
)
# No los definen ni el backlog ni el prototipo (anotados en el informe).
MSG_PHONE_FORMAT = "Escriba un celular de 10 dígitos, por ejemplo 300 123 4567."
MSG_NO_METHOD = (
    "Para activarla, primero configure una forma de recibir el código: correo, celular o app de códigos."
)
MSG_TOTP_NOT_STARTED = "Primero toque «Configurar la app de códigos» para ver el código QR."

__all__ = [
    "MSG_CODE_ATTEMPTS",
    "MSG_CODE_DELIVERY",
    "MSG_CODE_EXPIRED",
    "MSG_CODE_INVALID",
    "MSG_RESEND_WAIT",
]


class SecurityError(Exception):
    status = 422

    def __init__(self, message: str, field: str | None = None, retry_after: int | None = None) -> None:
        self.message = message
        self.field = field
        self.retry_after = retry_after
        super().__init__(message)


class SecurityForbiddenError(SecurityError):
    status = 403


class SecurityWaitError(SecurityError):
    status = 429


class SecurityDeliveryError(SecurityError):
    status = 503
