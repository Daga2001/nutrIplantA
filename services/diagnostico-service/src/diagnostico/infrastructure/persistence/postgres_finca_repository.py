"""PostgreSQL para fincas, cultivos y catálogos (módulo de fincas del diagnostico-service)."""

from uuid import UUID

from sqlalchemy import Select, and_, case, delete, exists, func, literal_column, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from diagnostico.domain.exceptions.fincas import FINCA_DUPLICADA, DuplicadoError
from diagnostico.domain.models.finca import (
    CatalogoItem,
    Cultivo,
    CultivoVista,
    Finca,
    FincaResumen,
    RolFinca,
    TipoCatalogo,
)
from diagnostico.domain.repositories.i_finca_repository import IFincaRepository
from diagnostico.infrastructure.persistence.models import (
    CatalogoModel,
    CultivoModel,
    DiagnosticoModel,
    FincaMiembroModel,
    FincaModel,
    MuestraModel,
)

UNIQUE_NOMBRE = "ux_fincas_nombre"


def _finca(row: FincaModel) -> Finca:
    return Finca(id=row.id, nombre=row.nombre, ubicacion=row.ubicacion, descripcion=row.descripcion,
                 created_by=row.created_by, created_at=row.created_at, updated_at=row.updated_at)


def _cultivo(row: CultivoModel) -> Cultivo:
    return Cultivo(
        id=row.id, finca_id=row.finca_id, lote=row.lote, surco_inicial=row.surco_inicial,
        surco_final=row.surco_final, nombre_cultivo_id=row.nombre_cultivo_id, variedad_id=row.variedad_id,
        suelo_id=row.suelo_id, etapa_id=row.etapa_id, edad_meses=row.edad_meses,
        observaciones=row.observaciones, created_by=row.created_by, created_at=row.created_at,
        updated_at=row.updated_at,
    )


class PostgresFincaRepository(IFincaRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ------------------------------------------------------------------ fincas
    async def nombre_en_uso(self, nombre: str, excepto: UUID | None = None) -> bool:
        query = select(exists().where(
            func.lower(func.btrim(FincaModel.nombre)) == nombre.strip().lower(),
            *( [FincaModel.id != excepto] if excepto else [] ),
        ))
        return bool((await self._session.execute(query)).scalar())

    async def crear_finca(self, finca: Finca, supervisor_id: UUID) -> None:
        self._session.add(FincaModel(
            id=finca.id, nombre=finca.nombre, ubicacion=finca.ubicacion, descripcion=finca.descripcion,
            created_by=finca.created_by, created_at=finca.created_at, updated_at=finca.updated_at,
        ))
        await self._flush_nombre()  # la finca primero: el vínculo apunta a ella
        self._session.add(FincaMiembroModel(finca_id=finca.id, user_id=supervisor_id,
                                            rol=RolFinca.SUPERVISOR.value, created_at=finca.created_at))
        await self._session.flush()

    async def _flush_nombre(self) -> None:
        try:
            await self._session.flush()
        except IntegrityError as exc:
            if UNIQUE_NOMBRE in str(exc.orig):
                raise DuplicadoError(FINCA_DUPLICADA, "nombre") from exc
            raise

    def _resumenes(self) -> Select:  # type: ignore[type-arg]
        cultivos = (
            select(func.count()).select_from(CultivoModel)
            .where(CultivoModel.finca_id == FincaModel.id).correlate(FincaModel).scalar_subquery()
        )
        agricultores = (
            select(func.count()).select_from(FincaMiembroModel)
            .where(FincaMiembroModel.finca_id == FincaModel.id,
                   FincaMiembroModel.rol == RolFinca.AGRICULTOR.value)
            .correlate(FincaModel).scalar_subquery()
        )
        return select(FincaModel, cultivos.label("cultivos"), agricultores.label("agricultores"))

    @staticmethod
    def _resumen(row: FincaModel, cultivos: int, agricultores: int) -> FincaResumen:
        return FincaResumen(row.id, row.nombre, row.ubicacion, row.descripcion, cultivos, agricultores,
                            row.created_at)

    async def fincas_de(self, user_id: UUID, rol: RolFinca) -> list[FincaResumen]:
        # Una sola consulta con los conteos (HU_NTP_08 T1), en orden alfabético (4.2).
        query = (
            self._resumenes()
            .join(FincaMiembroModel, and_(FincaMiembroModel.finca_id == FincaModel.id,
                                          FincaMiembroModel.user_id == user_id,
                                          FincaMiembroModel.rol == rol.value))
            .order_by(func.lower(FincaModel.nombre), FincaModel.id)
        )
        rows = (await self._session.execute(query)).all()
        return [self._resumen(r[0], r[1], r[2]) for r in rows]

    async def resumen(self, finca_id: UUID) -> FincaResumen | None:
        row = (await self._session.execute(self._resumenes().where(FincaModel.id == finca_id))).first()
        return self._resumen(row[0], row[1], row[2]) if row else None

    async def obtener_finca(self, finca_id: UUID, bloquear: bool = False) -> Finca | None:
        query = select(FincaModel).where(FincaModel.id == finca_id)
        if bloquear:
            query = query.with_for_update()
        row = (await self._session.execute(query)).scalar_one_or_none()
        return _finca(row) if row else None

    async def es_miembro(self, finca_id: UUID, user_id: UUID, rol: RolFinca | None = None) -> bool:
        conditions = [FincaMiembroModel.finca_id == finca_id, FincaMiembroModel.user_id == user_id]
        if rol is not None:
            conditions.append(FincaMiembroModel.rol == rol.value)
        return bool((await self._session.execute(select(exists().where(*conditions)))).scalar())

    async def actualizar_finca(self, finca: Finca) -> None:
        row = await self._session.get(FincaModel, finca.id)
        assert row is not None
        row.nombre, row.ubicacion, row.descripcion = finca.nombre, finca.ubicacion, finca.descripcion
        row.updated_at = finca.updated_at
        await self._flush_nombre()

    async def contar_cultivos(self, finca_id: UUID) -> int:
        query = select(func.count()).select_from(CultivoModel).where(CultivoModel.finca_id == finca_id)
        return int((await self._session.execute(query)).scalar_one())

    async def eliminar_finca(self, finca_id: UUID) -> None:
        await self._session.execute(delete(FincaMiembroModel).where(FincaMiembroModel.finca_id == finca_id))
        await self._session.execute(delete(FincaModel).where(FincaModel.id == finca_id))

    # ---------------------------------------------------------------- cultivos
    def _vistas(self) -> Select:  # type: ignore[type-arg]
        nombre, variedad, suelo, etapa = (aliased(CatalogoModel) for _ in range(4))
        return (
            select(CultivoModel, FincaModel.nombre, nombre.nombre, variedad.nombre, suelo.nombre, etapa.nombre)
            .join(FincaModel, FincaModel.id == CultivoModel.finca_id)
            .join(nombre, nombre.id == CultivoModel.nombre_cultivo_id)
            .join(variedad, variedad.id == CultivoModel.variedad_id)
            .join(suelo, suelo.id == CultivoModel.suelo_id)
            .join(etapa, etapa.id == CultivoModel.etapa_id)
        )

    @staticmethod
    def _vista(row) -> CultivoVista:  # type: ignore[no-untyped-def]
        return CultivoVista(_cultivo(row[0]), row[1], row[2], row[3], row[4], row[5])

    async def cultivos_de_finca(self, finca_id: UUID) -> list[CultivoVista]:
        # Lote por lote (HU_NTP_12 A2): los lotes numéricos se ordenan como números.
        numero = case((CultivoModel.lote.op("~")(literal_column("'^[0-9]+$'")),
                       func.lpad(CultivoModel.lote, 10, "0")), else_=CultivoModel.lote)
        query = (self._vistas().where(CultivoModel.finca_id == finca_id)
                 .order_by(func.lower(numero), CultivoModel.surco_inicial.asc().nulls_first(), CultivoModel.created_at))
        return [self._vista(r) for r in (await self._session.execute(query)).all()]

    async def cultivos_en_lote(self, finca_id: UUID, lote: str) -> list[Cultivo]:
        query = select(CultivoModel).where(CultivoModel.finca_id == finca_id,
                                           func.lower(func.btrim(CultivoModel.lote)) == lote.strip().lower())
        return [_cultivo(r) for r in (await self._session.execute(query)).scalars().all()]

    async def obtener_cultivo(self, cultivo_id: UUID) -> Cultivo | None:
        row = await self._session.get(CultivoModel, cultivo_id)
        return _cultivo(row) if row else None

    async def vista_cultivo(self, cultivo_id: UUID) -> CultivoVista | None:
        row = (await self._session.execute(self._vistas().where(CultivoModel.id == cultivo_id))).first()
        return self._vista(row) if row else None

    async def guardar_cultivo(self, cultivo: Cultivo) -> None:
        row = await self._session.get(CultivoModel, cultivo.id)
        if row is None:
            row = CultivoModel(id=cultivo.id, created_by=cultivo.created_by, created_at=cultivo.created_at)
            self._session.add(row)
        for campo in ("finca_id", "lote", "surco_inicial", "surco_final", "nombre_cultivo_id", "variedad_id",
                      "suelo_id", "etapa_id", "edad_meses", "observaciones", "updated_at"):
            setattr(row, campo, getattr(cultivo, campo))
        await self._session.flush()

    async def tiene_diagnosticos(self, cultivo_id: UUID) -> bool:
        query = select(exists().where(DiagnosticoModel.cultivo_id == cultivo_id))
        return bool((await self._session.execute(query)).scalar())

    async def tiene_muestras(self, cultivo_id: UUID) -> bool:
        query = select(exists().where(MuestraModel.cultivo_id == cultivo_id))
        return bool((await self._session.execute(query)).scalar())

    async def eliminar_cultivo(self, cultivo_id: UUID) -> None:
        await self._session.execute(delete(CultivoModel).where(CultivoModel.id == cultivo_id))

    # --------------------------------------------------------------- catálogo
    async def catalogo(self) -> list[CatalogoItem]:
        query = select(CatalogoModel).where(CatalogoModel.activo.is_(True)).order_by(
            CatalogoModel.tipo, CatalogoModel.orden)
        return [CatalogoItem(r.id, TipoCatalogo(r.tipo), r.nombre)
                for r in (await self._session.execute(query)).scalars().all()]


