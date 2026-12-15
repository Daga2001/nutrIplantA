"""
Excepciones del inicio de sesión (HU_NTP_02).

Los textos son exactamente los del backlog; cuando el backlog no los define,
los del prototipo o de la guía de mensajes (G05).
"""
from datetime import datetime

from auth.domain.models.login import LoginClient

MSG_FIELDS_MISSING = "Debe ingresar el correo electrónico y la contraseña."
MSG_EMAIL_FORMAT = "El correo electrónico no tiene un formato válido."
MSG_INVALID = "Usuario o contraseña incorrectos."
# Decisión de David (10 dic 2026): quien entra por la plataforma que no le corresponde
# recibe el mismo mensaje que si la cuenta no existiera, con una pista corta.
HINT_BY_CLIENT = {
    LoginClient.WEB: "Si usted es agricultor o supervisor, entre desde la app del celular.",
    LoginClient.APP: "Si usted es investigador o administrador, entre desde la página web.",
}
MSG_LOCKED = "Demasiados intentos fallidos. Intente de nuevo en 15 minutos."
MSG_PENDING = "Su cuenta está pendiente de aprobación. Le avisaremos por correo cuando un administrador la apruebe."
# W-01b: quien no registró correo no recibirá el aviso.
MSG_PENDING_NO_EMAIL = (
    "Su cuenta está pendiente de aprobación. Cuando un administrador la apruebe, "
    "podrá entrar con estos mismos datos."
)
NOTE_PENDING_NO_EMAIL = (
    "Usted no registró un correo, así que no le avisaremos cuando aprueben su cuenta. "
    "Le recomendamos agregar un correo: así recibe ese aviso y las demás notificaciones, "
    "y puede recuperar su contraseña sin ayuda. Podrá agregarlo en Mi perfil en cuanto entre."
)
MSG_UNAVAILABLE = "La cuenta no se encuentra disponible."
MSG_SUCCESS = "Inicio de sesión realizado correctamente."
MSG_UNEXPECTED = "No fue posible iniciar sesión. Intente nuevamente."
MSG_CODE_INVALID = "El código de verificación no es válido."
MSG_CODE_EXPIRED = "El código de verificación expiró. Solicite uno nuevo."
MSG_CODE_ATTEMPTS = "Superó el número de intentos permitidos. Solicite un nuevo código."
MSG_CODE_DELIVERY = "No fue posible completar la verificación. Intente nuevamente."
# Textos que no define ni el backlog ni el prototipo (quedan anotados en el informe).
MSG_CODE_SENT = {
    "email": "Listo. Le enviamos el código a su correo {destination}.",
    "sms": "Listo. Le enviamos el código por mensaje de texto al celular terminado en {destination}.",
}
MSG_RESEND_WAIT = "Espere {seconds} segundos para pedir otro código."


class LoginError(Exception):
    """Base de los errores del inicio de sesión."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class LoginFieldsMissingError(LoginError):
    def __init__(self) -> None:
        super().__init__(MSG_FIELDS_MISSING)


class LoginEmailFormatError(LoginError):
    def __init__(self) -> None:
        super().__init__(MSG_EMAIL_FORMAT)


class InvalidLoginError(LoginError):
    """Usuario, correo o contraseña incorrectos, o plataforma que no corresponde."""

    def __init__(self, client: LoginClient) -> None:
        super().__init__(MSG_INVALID)
        self.hint = HINT_BY_CLIENT[client]


class LoginLockedError(LoginError):
    def __init__(self, retry_at: datetime) -> None:
        super().__init__(MSG_LOCKED)
        self.retry_at = retry_at


class AccountPendingError(LoginError):
    def __init__(self, has_email: bool) -> None:
        super().__init__(MSG_PENDING if has_email else MSG_PENDING_NO_EMAIL)
        self.note = None if has_email else NOTE_PENDING_NO_EMAIL


class AccountUnavailableError(LoginError):
    def __init__(self) -> None:
        super().__init__(MSG_UNAVAILABLE)


class ChallengeExpiredError(LoginError):
    """El segundo paso ya no sirve (venció, se usó o la cuenta cambió): hay que volver a entrar."""

    def __init__(self) -> None:
        super().__init__(MSG_UNEXPECTED)


class SecondStepMethodUnavailableError(LoginError):
    def __init__(self) -> None:
        super().__init__(MSG_UNEXPECTED)


class VerificationCodeInvalidError(LoginError):
    def __init__(self) -> None:
        super().__init__(MSG_CODE_INVALID)


class VerificationCodeExpiredError(LoginError):
    def __init__(self) -> None:
        super().__init__(MSG_CODE_EXPIRED)


class VerificationAttemptsExceededError(LoginError):
    def __init__(self) -> None:
        super().__init__(MSG_CODE_ATTEMPTS)


class ResendTooSoonError(LoginError):
    def __init__(self, seconds: int) -> None:
        super().__init__(MSG_RESEND_WAIT.format(seconds=seconds))
        self.retry_after = seconds


class CodeDeliveryError(LoginError):
    """El servicio de notificaciones no aceptó el envío."""

    def __init__(self) -> None:
        super().__init__(MSG_CODE_DELIVERY)
