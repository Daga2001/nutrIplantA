"""
Fincas y cultivos (HU_NTP_07 a HU_NTP_14). Modelos puros del dominio.
"""
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4


class RolFinca(StrEnum):
    SUPERVISOR = "SUPERVISOR"
    AGRICULTOR = "AGRICULTOR"


class TipoCatalogo(StrEnum):
    """Listas del formulario de cultivo (HU_NTP_11 2.4 a 2.8). Se cambian en la base, sin tocar código."""

    CULTIVO = "CULTIVO"
    VARIEDAD = "VARIEDAD"
    SUELO = "SUELO"
    ETAPA = "ETAPA"


@dataclass(frozen=True)
class CatalogoItem:
    id: int
    tipo: TipoCatalogo
    nombre: str


@dataclass
class Finca:
    nombre: str
    ubicacion: str
    descripcion: str | None
    created_by: UUID
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class FincaResumen:
    """Tarjeta de Mis fincas (HU_NTP_08 A1)."""

    id: UUID
    nombre: str
    ubicacion: str
    descripcion: str | None
    cultivos: int
    agricultores: int
    created_at: datetime


@dataclass
class Cultivo:
    finca_id: UUID
    lote: str
    surco_inicial: int | None
    surco_final: int | None
    nombre_cultivo_id: int
    variedad_id: int
    suelo_id: int
    etapa_id: int
    edad_meses: int
    observaciones: str | None
    created_by: UUID
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class CultivoVista:
    """Cultivo con los nombres de las listas, para mostrarlo (HU_NTP_12 A1)."""

    cultivo: Cultivo
    finca_nombre: str
    nombre_cultivo: str
    variedad: str
    suelo: str
    etapa: str


def misma_clave(texto: str) -> str:
    """Comparación sin distinguir mayúsculas ni espacios al inicio y al final (HU_NTP_07 T2)."""
    return texto.strip().casefold()


def surcos_se_cruzan(a: Cultivo, b: Cultivo) -> bool:
    """
    HU_NTP_11 A1: los surcos de dos cultivos del mismo lote no pueden cruzarse.
    Se mantiene el caso del numeral 3: dos cultivos del mismo lote sin surcos chocan.
    """
    if a.surco_inicial is None and b.surco_inicial is None:
        return True
    if a.surco_inicial is None or b.surco_inicial is None:
        return False
    assert a.surco_final is not None and b.surco_final is not None
    return a.surco_inicial <= b.surco_final and b.surco_inicial <= a.surco_final
