"""
Banco de imágenes de entrenamiento (HU_NTP_32). Modelos puros del dominio.

Una muestra son las dos fotos de una misma hoja (haz y envés), guardadas juntas,
con el lugar de la planta en la finca: surco y planta (antes hilera y columna).
"""
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4


class Cara(StrEnum):
    HAZ = "haz"
    ENVES = "enves"


class Version(StrEnum):
    ORIGINAL = "original"
    MINIATURA = "miniatura"


@dataclass(frozen=True)
class NivelIncidencia:
    """Niveles que definen los investigadores, cada uno con su imagen de referencia (A3)."""

    id: int
    nombre: str
    imagen: str


@dataclass(frozen=True)
class ArchivoSubido:
    nombre: str
    contenido: bytes


@dataclass(frozen=True)
class FotoProcesada:
    """La foto lista para guardar: sin GPS, en su resolución original, y su miniatura."""

    contenido: bytes
    tipo: str  # image/jpeg o image/png
    extension: str  # jpg o png
    ancho: int
    alto: int
    miniatura: bytes


@dataclass(frozen=True)
class Foto:
    clave: str
    miniatura: str
    tipo: str
    ancho: int
    alto: int
    tamano: int


@dataclass
class Muestra:
    finca_id: UUID
    cultivo_id: UUID
    surco: str
    planta: int
    nivel_id: int | None
    observaciones: str | None
    created_by: UUID
    haz: Foto
    enves: Foto
    id: UUID = field(default_factory=uuid4)
    numero: int | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def foto(self, cara: Cara) -> Foto:
        return self.haz if cara == Cara.HAZ else self.enves


@dataclass(frozen=True)
class MuestraVista:
    """Fila de la tabla del Dataset (W-05) con los nombres para mostrar."""

    muestra: Muestra
    finca_nombre: str
    cultivo_nombre: str
    lote: str
    nivel_nombre: str | None
    cargada_por: str


@dataclass(frozen=True)
class OpcionFinca:
    id: UUID
    nombre: str


@dataclass(frozen=True)
class OpcionCultivo:
    """«Uva Isabella · Lote 3», como en W-06."""

    id: UUID
    nombre: str


def clave_foto(muestra_id: UUID, cara: Cara, extension: str) -> str:
    return f"muestras/{muestra_id}/{cara.value}.{extension}"


def clave_miniatura(muestra_id: UUID, cara: Cara) -> str:
    return f"muestras/{muestra_id}/{cara.value}-miniatura.jpg"


def nombre_corto(nombre_completo: str | None) -> str:
    """«Ana Rojas Pérez» → «A. Rojas», como en la columna Cargada de W-05."""
    partes = (nombre_completo or "").split()
    if not partes:
        return "—"
    if len(partes) == 1:
        return partes[0]
    return f"{partes[0][0]}. {partes[1]}"
