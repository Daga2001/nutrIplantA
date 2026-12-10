"""Puertos del banco de imágenes: base de datos, Garage y tratamiento de las fotos."""
from abc import ABC, abstractmethod
from uuid import UUID

from diagnostico.domain.models.muestra import (
    FotoProcesada,
    Muestra,
    MuestraVista,
    NivelIncidencia,
    OpcionCultivo,
    OpcionFinca,
)


class IDatasetRepository(ABC):
    @abstractmethod
    async def fincas(self) -> list[OpcionFinca]: ...

    @abstractmethod
    async def finca_existe(self, finca_id: UUID) -> bool: ...

    @abstractmethod
    async def cultivos(self, finca_id: UUID) -> list[OpcionCultivo]: ...

    @abstractmethod
    async def cultivo_de_finca(self, cultivo_id: UUID, finca_id: UUID) -> bool: ...

    @abstractmethod
    async def niveles(self) -> list[NivelIncidencia]: ...

    @abstractmethod
    async def guardar(self, muestra: Muestra) -> Muestra:
        """Guarda la muestra y le asigna su número (M-1240)."""

    @abstractmethod
    async def recientes(self, limite: int) -> list[MuestraVista]: ...

    @abstractmethod
    async def obtener(self, muestra_id: UUID) -> Muestra | None: ...


class IObjectStorage(ABC):
    """Repositorio de objetos (Garage, ADR-07). Solo el backend llega a él."""

    @abstractmethod
    async def guardar(self, clave: str, contenido: bytes, tipo: str) -> None: ...

    @abstractmethod
    async def leer(self, clave: str) -> bytes: ...

    @abstractmethod
    async def borrar(self, clave: str) -> None: ...


class IImageProcessor(ABC):
    @abstractmethod
    def procesar(self, nombre: str, contenido: bytes) -> FotoProcesada:
        """Revisa el tipo real, quita el GPS sin recomprimir y hace la miniatura."""

