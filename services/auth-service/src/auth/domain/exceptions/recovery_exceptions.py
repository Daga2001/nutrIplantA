"""Textos de HU_NTP_03 (backlog, numerales 2 a 6), copiados tal cual."""

MSG_EMAIL_FORMAT = "El correo electrónico no tiene un formato válido."
MSG_IDENTIFIER_MISSING = "Debe ingresar un correo electrónico."
MSG_PASSWORD_RULES = "La contraseña no cumple los requisitos mínimos de seguridad."
MSG_PASSWORD_MISMATCH = "Las contraseñas no coinciden."
MSG_LINK_INVALID = "El enlace de recuperación no es válido o ya expiró. Solicite uno nuevo."
MSG_LINK_SENT = "Si el correo electrónico se encuentra registrado, recibirá un enlace para restablecer su contraseña."
MSG_RESET_OK = "Su contraseña fue restablecida. Ya puede iniciar sesión."
MSG_RECOVERY_FAILED = "No fue posible procesar la solicitud de recuperación. Intente nuevamente."


class RecoveryError(Exception):
    status = 422

    def __init__(self, message: str, fields: dict[str, str] | None = None) -> None:
        self.message = message
        self.fields = fields or {}
        super().__init__(message)


class RecoveryLinkInvalidError(RecoveryError):
    status = 410

    def __init__(self) -> None:
        super().__init__(MSG_LINK_INVALID)
