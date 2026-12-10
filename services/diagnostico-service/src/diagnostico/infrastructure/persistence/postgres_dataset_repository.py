"""PostgreSQL para el banco de imágenes (HU_NTP_32)."""
from uuid import UUID

from sqlalchemy import ColumnElement, exists, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from diagnostico.domain.models.muestra import (
    Foto,
    Muestra,
    MuestraVista,
    NivelIncidencia,
    OpcionCultivo,
    OpcionFinca,
    nombre_corto,
)
from diagnostico.domain.repositories.i_dataset import IDatasetRepository
from diagnostico.infrastructure.persistence.models import (
    CatalogoModel,
    CultivoModel,
    FincaModel,
    MuestraModel,
    NivelIncidenciaModel,
)


def _foto(row: MuestraModel, cara: str) -> Foto:
    return Foto(
        clave=getattr(row, f"{cara}_clave"),
        miniatura=getattr(row, f"{cara}_miniatura"),
        tipo=getattr(row, f"{cara}_tipo"),
        ancho=getattr(row, f"{cara}_ancho"),
        alto=getattr(row, f"{cara}_alto"),
        tamano=getattr(row, f"{cara}_tamano"),
    )


def _muestra(row: MuestraModel) -> Muestra:
    return Muestra(
        id=row.id,
        numero=row.numero,
        finca_id=row.finca_id,
        cultivo_id=row.cultivo_id,
        surco=row.surco,
        planta=row.planta,
        nivel_id=row.nivel_id,
        observaciones=row.observaciones,
        created_by=row.created_by,
        created_at=row.created_at,
        haz=_foto(row, "haz"),
        enves=_foto(row, "enves"),
    )


class PostgresDatasetRepository(IDatasetRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def fincas(self) -> list[OpcionFinca]:
        # El investigador carga fotos de cualquier finca del proyecto.
        rows = (await self._session.execute(
            select(FincaModel.id, FincaModel.nombre).order_by(func.lower(FincaModel.nombre))
        )).all()
        return [OpcionFinca(r[0], r[1]) for r in rows]

    async def finca_existe(self, finca_id: UUID) -> bool:
        return bool((await self._session.execute(select(exists().where(FincaModel.id == finca_id)))).scalar())

    async def cultivos(self, finca_id: UUID) -> list[OpcionCultivo]:
        query = (
            select(CultivoModel.id, CatalogoModel.nombre, CultivoModel.lote)
            .join(CatalogoModel, CatalogoModel.id == CultivoModel.nombre_cultivo_id)
            .where(CultivoModel.finca_id == finca_id)
            .order_by(func.lower(CultivoModel.lote), CultivoModel.surco_inicial.asc().nulls_first())
        )
        return [OpcionCultivo(r[0], f"{r[1]} · Lote {r[2]}") for r in (await self._session.execute(query)).all()]

    async def cultivo_de_finca(self, cultivo_id: UUID, finca_id: UUID) -> bool:
        query = select(exists().where(CultivoModel.id == cultivo_id, CultivoModel.finca_id == finca_id))
        return bool((await self._session.execute(query)).scalar())

    async def niveles(self) -> list[NivelIncidencia]:
        query = select(NivelIncidenciaModel).where(NivelIncidenciaModel.activo.is_(True)).order_by(
            NivelIncidenciaModel.orden
        )
        return [NivelIncidencia(n.id, n.nombre, n.imagen) for n in (await self._session.execute(query)).scalars()]

    async def guardar(self, muestra: Muestra) -> Muestra:
        row = MuestraModel(
            id=muestra.id,
            finca_id=muestra.finca_id,
            cultivo_id=muestra.cultivo_id,
            surco=muestra.surco,
            planta=muestra.planta,
            nivel_id=muestra.nivel_id,
            observaciones=muestra.observaciones,
            created_by=muestra.created_by,
            created_at=muestra.created_at,
            **{f"haz_{k}": v for k, v in vars(muestra.haz).items()},
            **{f"enves_{k}": v for k, v in vars(muestra.enves).items()},
        )
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row, ["numero"])
        muestra.numero = row.numero
        return muestra

    async def recientes(self, limite: int) -> list[MuestraVista]:
        nombre = aliased(CatalogoModel)
        # El nombre de quien cargó la muestra está en el esquema de auth (solo lectura).
        quien: ColumnElement[str | None] = literal_column(
            "(SELECT u.full_name FROM auth.users u WHERE u.id = diagnostico.muestras.created_by)"
        )
        query = (
            select(MuestraModel, FincaModel.nombre, nombre.nombre, CultivoModel.lote, NivelIncidenciaModel.nombre, quien)
            .join(FincaModel, FincaModel.id == MuestraModel.finca_id)
            .join(CultivoModel, CultivoModel.id == MuestraModel.cultivo_id)
            .join(nombre, nombre.id == CultivoModel.nombre_cultivo_id)
            .outerjoin(NivelIncidenciaModel, NivelIncidenciaModel.id == MuestraModel.nivel_id)
            .order_by(MuestraModel.numero.desc())
            .limit(limite)
        )
        rows = (await self._session.execute(query)).all()
        return [MuestraVista(_muestra(r[0]), r[1], r[2], r[3], r[4], nombre_corto(r[5])) for r in rows]

    async def obtener(self, muestra_id: UUID) -> Muestra | None:
        row = await self._session.get(MuestraModel, muestra_id)
        return _muestra(row) if row else None
