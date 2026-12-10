"""Versión en memoria del repositorio de fincas, para pruebas rápidas."""
from uuid import UUID

from diagnostico.domain.models.finca import (
    CatalogoItem,
    Cultivo,
    CultivoVista,
    Finca,
    FincaResumen,
    RolFinca,
    TipoCatalogo,
    misma_clave,
)
from diagnostico.domain.repositories.i_finca_repository import IFincaRepository

CATALOGO = [
    CatalogoItem(1, TipoCatalogo.CULTIVO, "Uva Isabella"),
    CatalogoItem(10, TipoCatalogo.VARIEDAD, "Isabella"),
    CatalogoItem(20, TipoCatalogo.SUELO, "Franco"),
    CatalogoItem(21, TipoCatalogo.SUELO, "Franco arcilloso"),
    CatalogoItem(30, TipoCatalogo.ETAPA, "Floración"),
    CatalogoItem(31, TipoCatalogo.ETAPA, "Envero"),
]


class InMemoryFincaRepository(IFincaRepository):
    def __init__(self) -> None:
        self.fincas: dict[UUID, Finca] = {}
        self.miembros: dict[tuple[UUID, UUID], RolFinca] = {}
        self.cultivos: dict[UUID, Cultivo] = {}
        self.diagnosticos: set[UUID] = set()
        self.muestras: set[UUID] = set()

    async def nombre_en_uso(self, nombre: str, excepto: UUID | None = None) -> bool:
        return any(misma_clave(f.nombre) == misma_clave(nombre) and f.id != excepto for f in self.fincas.values())

    async def crear_finca(self, finca: Finca, supervisor_id: UUID) -> None:
        self.fincas[finca.id] = finca
        self.miembros[(finca.id, supervisor_id)] = RolFinca.SUPERVISOR

    def _resumen(self, f: Finca) -> FincaResumen:
        cultivos = sum(1 for c in self.cultivos.values() if c.finca_id == f.id)
        agricultores = sum(1 for (fid, _), r in self.miembros.items() if fid == f.id and r == RolFinca.AGRICULTOR)
        return FincaResumen(f.id, f.nombre, f.ubicacion, f.descripcion, cultivos, agricultores, f.created_at)

    async def fincas_de(self, user_id: UUID, rol: RolFinca) -> list[FincaResumen]:
        mias = [f for f in self.fincas.values() if self.miembros.get((f.id, user_id)) == rol]
        return [self._resumen(f) for f in sorted(mias, key=lambda f: f.nombre.lower())]

    async def obtener_finca(self, finca_id: UUID, bloquear: bool = False) -> Finca | None:
        return self.fincas.get(finca_id)

    async def resumen(self, finca_id: UUID) -> FincaResumen | None:
        finca = self.fincas.get(finca_id)
        return self._resumen(finca) if finca else None

    async def es_miembro(self, finca_id: UUID, user_id: UUID, rol: RolFinca | None = None) -> bool:
        actual = self.miembros.get((finca_id, user_id))
        return actual is not None and (rol is None or actual == rol)

    async def actualizar_finca(self, finca: Finca) -> None:
        self.fincas[finca.id] = finca

    async def contar_cultivos(self, finca_id: UUID) -> int:
        return sum(1 for c in self.cultivos.values() if c.finca_id == finca_id)

    async def eliminar_finca(self, finca_id: UUID) -> None:
        self.miembros = {k: v for k, v in self.miembros.items() if k[0] != finca_id}
        self.fincas.pop(finca_id, None)

    def _vista(self, c: Cultivo) -> CultivoVista:
        nombres = {i.id: i.nombre for i in CATALOGO}
        return CultivoVista(c, self.fincas[c.finca_id].nombre, nombres[c.nombre_cultivo_id], nombres[c.variedad_id],
                            nombres[c.suelo_id], nombres[c.etapa_id])

    async def cultivos_de_finca(self, finca_id: UUID) -> list[CultivoVista]:
        return [self._vista(c) for c in self.cultivos.values() if c.finca_id == finca_id]

    async def cultivos_en_lote(self, finca_id: UUID, lote: str) -> list[Cultivo]:
        return [c for c in self.cultivos.values()
                if c.finca_id == finca_id and misma_clave(c.lote) == misma_clave(lote)]

    async def obtener_cultivo(self, cultivo_id: UUID) -> Cultivo | None:
        return self.cultivos.get(cultivo_id)

    async def vista_cultivo(self, cultivo_id: UUID) -> CultivoVista | None:
        c = self.cultivos.get(cultivo_id)
        return self._vista(c) if c else None

    async def guardar_cultivo(self, cultivo: Cultivo) -> None:
        self.cultivos[cultivo.id] = cultivo

    async def tiene_diagnosticos(self, cultivo_id: UUID) -> bool:
        return cultivo_id in self.diagnosticos

    async def tiene_muestras(self, cultivo_id: UUID) -> bool:
        return cultivo_id in self.muestras

    async def eliminar_cultivo(self, cultivo_id: UUID) -> None:
        self.cultivos.pop(cultivo_id, None)

    async def catalogo(self) -> list[CatalogoItem]:
        return list(CATALOGO)
