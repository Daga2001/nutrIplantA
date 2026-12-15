"""Banco de imágenes en memoria, para pruebas rápidas."""
from uuid import UUID

from diagnostico.domain.models.muestra import (
    Muestra,
    MuestraVista,
    NivelIncidencia,
    OpcionCultivo,
    OpcionFinca,
)
from diagnostico.domain.repositories.i_dataset import IDatasetRepository


class InMemoryDatasetRepository(IDatasetRepository):
    def __init__(self) -> None:
        self.fincas_: dict[UUID, str] = {}
        self.cultivos_: dict[UUID, tuple[UUID, str]] = {}
        self.niveles_ = [NivelIncidencia(1, "Baja", "/niveles/baja.svg"), NivelIncidencia(2, "Media", "/niveles/media.svg")]
        self.muestras: list[Muestra] = []

    async def fincas(self) -> list[OpcionFinca]:
        return [OpcionFinca(i, n) for i, n in sorted(self.fincas_.items(), key=lambda x: x[1].lower())]

    async def finca_existe(self, finca_id: UUID) -> bool:
        return finca_id in self.fincas_

    async def cultivos(self, finca_id: UUID) -> list[OpcionCultivo]:
        return [OpcionCultivo(i, n) for i, (f, n) in self.cultivos_.items() if f == finca_id]

    async def cultivo_de_finca(self, cultivo_id: UUID, finca_id: UUID) -> bool:
        return self.cultivos_.get(cultivo_id, (None, ""))[0] == finca_id

    async def niveles(self) -> list[NivelIncidencia]:
        return list(self.niveles_)

    async def guardar(self, muestra: Muestra) -> Muestra:
        muestra.numero = len(self.muestras) + 1
        self.muestras.append(muestra)
        return muestra

    async def recientes(self, limite: int) -> list[MuestraVista]:
        niveles = {n.id: n.nombre for n in self.niveles_}
        return [
            MuestraVista(m, self.fincas_[m.finca_id], self.cultivos_[m.cultivo_id][1], "3",
                         niveles.get(m.nivel_id or 0), "A. Rojas")
            for m in reversed(self.muestras[-limite:])
        ]

    async def obtener(self, muestra_id: UUID) -> Muestra | None:
        return next((m for m in self.muestras if m.id == muestra_id), None)
