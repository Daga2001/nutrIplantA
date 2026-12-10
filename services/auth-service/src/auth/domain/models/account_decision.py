"""HU_NTP_42: decisiones sobre cuentas de investigador."""
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID


class Decision(StrEnum):
    APROBADA = "APROBADA"
    RECHAZADA = "RECHAZADA"


class PendingSort(StrEnum):
    """Columnas por las que se puede ordenar la tabla (A1)."""

    NOMBRE = "nombre"
    USUARIO = "usuario"
    CORREO = "correo"
    REGISTRADA = "registrada"


@dataclass(frozen=True)
class PendingAccount:
    id: UUID
    full_name: str
    username: str | None
    email: str | None
    registered_at: datetime


@dataclass(frozen=True)
class PendingPage:
    items: list[PendingAccount]
    page: int
    page_size: int
    total: int

    @property
    def pages(self) -> int:
        return max(1, -(-self.total // self.page_size))
