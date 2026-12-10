"""Puerto de persistencia de fincas, cultivos y catálogos."""
from abc import ABC, abstractmethod
from uuid import UUID

from diagnostico.domain.models.finca import (
    CatalogoItem,
    Cultivo,
    CultivoVista,
    Finca,
    FincaResumen,
    RolFinca,
)


class IFincaRepository(ABC):
    # --- Fincas ---
    @abstractmethod
    async def nombre_en_uso(self, nombre: str, excepto: UUID | None = None) -> bool:
        """Nombre único en todo el sistema (decisión de David, 5 dic 2026)."""

    @abstractmethod
    async def crear_finca(self, finca: Finca, supervisor_id: UUID) -> None:
        """Lanza DuplicadoError si otra petición registró el mismo nombre al tiempo."""

    @abstractmethod
    async def fincas_de(self, user_id: UUID, rol: RolFinca) -> list[FincaResumen]: ...

    @abstractmethod
    async def obtener_finca(self, finca_id: UUID, bloquear: bool = False) -> Finca | None: ...

    @abstractmethod
    async def resumen(self, finca_id: UUID) -> FincaResumen | None: ...

    @abstractmethod
    async def es_miembro(self, finca_id: UUID, user_id: UUID, rol: RolFinca | None = None) -> bool: ...

    @abstractmethod
    async def actualizar_finca(self, finca: Finca) -> None: ...

    @abstractmethod
    async def contar_cultivos(self, finca_id: UUID) -> int: ...

    @abstractmethod
    async def eliminar_finca(self, finca_id: UUID) -> None:
        """Quita los vínculos de supervisores y agricultores y la finca (HU_NTP_10, decisión de David)."""

    # --- Cultivos ---
    @abstractmethod
    async def cultivos_de_finca(self, finca_id: UUID) -> list[CultivoVista]: ...

    @abstractmethod
    async def cultivos_en_lote(self, finca_id: UUID, lote: str) -> list[Cultivo]: ...

    @abstractmethod
    async def obtener_cultivo(self, cultivo_id: UUID) -> Cultivo | None: ...

    @abstractmethod
    async def vista_cultivo(self, cultivo_id: UUID) -> CultivoVista | None: ...

    @abstractmethod
    async def guardar_cultivo(self, cultivo: Cultivo) -> None: ...

    @abstractmethod
    async def tiene_diagnosticos(self, cultivo_id: UUID) -> bool: ...

    @abstractmethod
    async def eliminar_cultivo(self, cultivo_id: UUID) -> None: ...

    # --- Catálogos ---
    @abstractmethod
    async def catalogo(self) -> list[CatalogoItem]:
        """Solo los valores activos, en su orden."""

    @abstractmethod
    async def tiene_muestras(self, cultivo_id: UUID) -> bool:
        """El cultivo tiene fotos en el banco de imágenes (HU_NTP_32)."""
