"""
Modelo de dominio: User.

Este modelo es puro: no depende de SQLAlchemy ni de FastAPI.
Representa un usuario del sistema con sus reglas de negocio invariantes.
"""
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4


class UserRole(StrEnum):
    """Roles del sistema según el JWT."""

    AGRICULTOR = "AGRICULTOR"
    SUPERVISOR = "SUPERVISOR"
    INVESTIGADOR = "INVESTIGADOR"
    ADMIN = "ADMIN"


class UserStatus(StrEnum):
    """Estados del ciclo de vida de un usuario."""

    PENDIENTE_APROBACION = "PENDIENTE_APROBACION"
    APROBADO = "APROBADO"
    RECHAZADO = "RECHAZADO"
    DESACTIVADO = "DESACTIVADO"


@dataclass
class User:
    """
    Entidad de dominio User.

    Reglas invariantes:
    - id es un UUID generado automáticamente.
    - email es único en el sistema (validado por el repositorio).
    - password_hash NUNCA se expone fuera del dominio.
    - El caso de uso de registro asigna el rol y el estado inicial por plataforma.
    - Campos nuevos pueden ser nulos únicamente en cuentas heredadas.
    """

    email: str | None
    full_name: str
    password_hash: str
    id: UUID = field(default_factory=uuid4)
    role: UserRole | None = None
    status: UserStatus = UserStatus.PENDIENTE_APROBACION
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    username: str | None = None
    policy_accepted_at: datetime | None = None
    policy_version: str | None = None
    # Seguridad del inicio de sesión (HU_NTP_02 A2 y HU_NTP_05).
    phone: str | None = None
    phone_verified_at: datetime | None = None
    two_factor_enabled: bool = False
    # Clave de la app de códigos, siempre cifrada; el dominio no la descifra.
    totp_secret_encrypted: str | None = None
    totp_confirmed_at: datetime | None = None
    # Último intervalo de 30 s aceptado, para que un código no sirva dos veces.
    totp_last_step: int | None = None
    # Clave nueva mientras la persona la configura en su app (M-20e, W-15c); cifrada.
    totp_pending_secret_encrypted: str | None = None
    # Primer administrador (DAS 2.1): se crea por terminal y la aplicación no lo modifica.
    is_superadmin: bool = False

    @property
    def has_verified_phone(self) -> bool:
        return bool(self.phone) and self.phone_verified_at is not None

    @property
    def has_totp(self) -> bool:
        return bool(self.totp_secret_encrypted) and self.totp_confirmed_at is not None

    def requires_second_step(self) -> bool:
        """El segundo paso es obligatorio para administradores y opcional para los demás."""
        return self.role == UserRole.ADMIN or self.two_factor_enabled

    def can_login(self) -> bool:
        """Solo usuarios aprobados con rol asignado pueden autenticarse."""
        return self.status == UserStatus.APROBADO and self.role is not None

    def approve(self, role: UserRole) -> None:
        """Aprobar usuario asignándole un rol. Cambia status y timestamp."""
        if self.status != UserStatus.PENDIENTE_APROBACION:
            raise ValueError(
                f"Solo se pueden aprobar usuarios PENDIENTE_APROBACION, "
                f"este usuario está en estado {self.status.value}"
            )
        self.role = role
        self.status = UserStatus.APROBADO
        self.updated_at = datetime.now(UTC)

    def deactivate(self) -> None:
        """Desactivar usuario. Preserva datos históricos."""
        self.status = UserStatus.DESACTIVADO
        self.updated_at = datetime.now(UTC)
