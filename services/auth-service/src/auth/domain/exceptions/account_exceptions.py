"""Excepciones de HU_NTP_42 con los textos exactos del backlog."""

MSG_EMPTY = "No existen cuentas pendientes de aprobación."
MSG_REASON_REQUIRED = "Debe indicar el motivo del rechazo."
MSG_ALREADY_HANDLED = "La cuenta ya fue atendida."
MSG_APPROVED = "Cuenta aprobada correctamente."
MSG_REJECTED = "Cuenta rechazada correctamente."
MSG_FAILED = "No fue posible procesar la cuenta. Intente nuevamente."
REASON_MAX = 300


class AccountDecisionError(Exception):
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class RejectionReasonRequiredError(AccountDecisionError):
    def __init__(self) -> None:
        super().__init__(MSG_REASON_REQUIRED)


class AccountAlreadyHandledError(AccountDecisionError):
    def __init__(self) -> None:
        super().__init__(MSG_ALREADY_HANDLED)


class NotAnAdministratorError(AccountDecisionError):
    """El token decía ADMIN pero en la base ya no lo es (DAS: se consulta el rol en la base)."""

    def __init__(self) -> None:
        super().__init__(MSG_FAILED)
