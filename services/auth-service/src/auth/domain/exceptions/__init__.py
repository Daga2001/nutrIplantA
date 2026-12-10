"""
Excepciones de dominio del auth-service.

Estas excepciones representan reglas de negocio violadas. NO deben
contener detalles de infraestructura (HTTP, SQL, etc.).
El exception handler global las traduce a respuestas HTTP apropiadas.
"""


class AuthDomainError(Exception):
    """Base para todas las excepciones del dominio de auth."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


class EmailAlreadyRegisteredError(AuthDomainError):
    """El email ya existe en el sistema."""

    def __init__(self, email: str) -> None:
        super().__init__(f"El email '{email}' ya está registrado")
        self.email = email


class UsernameAlreadyRegisteredError(AuthDomainError):
    """Nombre de usuario ocupado, sin exponer los datos de la otra cuenta."""

    def __init__(self) -> None:
        super().__init__("Ese nombre de usuario ya lo tiene otra persona. Pruebe con otro, por ejemplo carlos.ramirez.")


class UserNotFoundError(AuthDomainError):
    """No se encontró el usuario solicitado."""

    def __init__(self, identifier: str) -> None:
        super().__init__(f"Usuario no encontrado: {identifier}")
        self.identifier = identifier
