"""
Casos de uso de fincas y cultivos del supervisor.

- HU_NTP_07 registrar finca, HU_NTP_08 consultar fincas, HU_NTP_09 actualizar
  finca y HU_NTP_10 eliminar finca.
- HU_NTP_11 registrar cultivo, HU_NTP_12 consultar cultivos, HU_NTP_13
  actualizar cultivo y HU_NTP_14 eliminar cultivo.

El rol SUPERVISOR se revisa aquí además del gateway (HU_NTP_07 T3), y cada
acción sobre una finca exige que el supervisor esté asociado a ella.
"""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from diagnostico.domain.exceptions.fincas import (
    CULTIVO_CON_DIAGNOSTICOS,
    CULTIVO_CON_MUESTRAS,
    CULTIVO_DUPLICADO,
    CULTIVO_NO_EXISTE,
    EDAD_INVALIDA,
    FINCA_CON_CULTIVOS,
    FINCA_DUPLICADA,
    FINCA_NO_EXISTE,
    NOMBRE_LARGO,
    OBLIGATORIOS,
    SIN_PERMISO_ADMINISTRAR,
    SIN_PERMISO_CONSULTAR,
    SIN_PERMISO_REGISTRAR,
    SURCO_FINAL_MENOR,
    SURCOS_CRUZADOS,
    SURCOS_INCOMPLETOS,
    ConflictoError,
    DatosInvalidosError,
    DuplicadoError,
    NoExisteError,
    SinPermisoError,
)
from diagnostico.domain.models.finca import (
    CatalogoItem,
    Cultivo,
    CultivoVista,
    Finca,
    FincaResumen,
    RolFinca,
    TipoCatalogo,
    misma_clave,
    surcos_se_cruzan,
)
from diagnostico.domain.repositories.i_finca_repository import IFincaRepository

SUPERVISOR = "SUPERVISOR"


@dataclass(frozen=True)
class DatosFinca:
    nombre: str
    ubicacion: str
    descripcion: str | None


@dataclass(frozen=True)
class DatosCultivo:
    finca_id: UUID | None
    lote: str
    surco_inicial: int | None
    surco_final: int | None
    nombre_cultivo_id: int | None
    variedad_id: int | None
    suelo_id: int | None
    etapa_id: int | None
    edad_meses: int | None
    observaciones: str | None


def _limpio(texto: str | None) -> str:
    return (texto or "").strip()


class FincaService:
    def __init__(self, repo: IFincaRepository, clock: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._repo = repo
        self._clock = clock

    # ------------------------------------------------------------------ fincas
    async def registrar_finca(self, user_id: UUID, rol: str, datos: DatosFinca) -> Finca:
        if rol != SUPERVISOR:
            raise SinPermisoError(SIN_PERMISO_REGISTRAR)
        nombre, ubicacion, descripcion = self._validar_finca(datos)
        if await self._repo.nombre_en_uso(nombre):
            raise DuplicadoError(FINCA_DUPLICADA, "nombre")
        now = self._clock()
        finca = Finca(nombre=nombre, ubicacion=ubicacion, descripcion=descripcion, created_by=user_id,
                      created_at=now, updated_at=now)
        await self._repo.crear_finca(finca, user_id)
        return finca

    async def mis_fincas(self, user_id: UUID, rol: str) -> list[FincaResumen]:
        if rol != SUPERVISOR:
            raise SinPermisoError(SIN_PERMISO_CONSULTAR)
        return await self._repo.fincas_de(user_id, RolFinca.SUPERVISOR)

    async def detalle_finca(self, user_id: UUID, rol: str, finca_id: UUID) -> FincaResumen:
        await self._finca_administrable(user_id, rol, finca_id)
        resumen = await self._repo.resumen(finca_id)
        if resumen is None:
            raise NoExisteError(FINCA_NO_EXISTE)
        return resumen

    async def actualizar_finca(self, user_id: UUID, rol: str, finca_id: UUID, datos: DatosFinca) -> Finca:
        nombre, ubicacion, descripcion = self._validar_finca(datos)
        finca = await self._finca_administrable(user_id, rol, finca_id, bloquear=True)
        if await self._repo.nombre_en_uso(nombre, excepto=finca.id):
            raise DuplicadoError(FINCA_DUPLICADA, "nombre")
        # Solo cambian nombre, ubicación y descripción: cultivos y personas no se tocan (HU_NTP_09 3.1).
        finca.nombre, finca.ubicacion, finca.descripcion = nombre, ubicacion, descripcion
        finca.updated_at = self._clock()
        await self._repo.actualizar_finca(finca)
        return finca

    async def eliminar_finca(self, user_id: UUID, rol: str, finca_id: UUID) -> None:
        await self._finca_administrable(user_id, rol, finca_id, bloquear=True)
        if await self._repo.contar_cultivos(finca_id) > 0:
            raise ConflictoError(FINCA_CON_CULTIVOS)
        await self._repo.eliminar_finca(finca_id)

    # ---------------------------------------------------------------- cultivos
    async def catalogo(self) -> dict[TipoCatalogo, list[CatalogoItem]]:
        items = await self._repo.catalogo()
        return {tipo: [i for i in items if i.tipo == tipo] for tipo in TipoCatalogo}

    async def cultivos_de_finca(self, user_id: UUID, rol: str, finca_id: UUID) -> list[CultivoVista]:
        await self._finca_administrable(user_id, rol, finca_id)
        return await self._repo.cultivos_de_finca(finca_id)

    async def registrar_cultivo(self, user_id: UUID, rol: str, datos: DatosCultivo) -> CultivoVista:
        valores = await self._validar_cultivo(datos)
        assert datos.finca_id is not None
        await self._finca_administrable(user_id, rol, datos.finca_id, bloquear=True)
        now = self._clock()
        cultivo = Cultivo(**valores, created_by=user_id, created_at=now, updated_at=now)
        await self._sin_cruce(cultivo)
        await self._repo.guardar_cultivo(cultivo)
        return await self._vista(cultivo.id)

    async def actualizar_cultivo(self, user_id: UUID, rol: str, cultivo_id: UUID, datos: DatosCultivo) -> CultivoVista:
        valores = await self._validar_cultivo(datos)
        cultivo = await self._repo.obtener_cultivo(cultivo_id)
        if cultivo is None:
            raise NoExisteError(CULTIVO_NO_EXISTE)
        await self._finca_administrable(user_id, rol, cultivo.finca_id, bloquear=True)
        if valores["finca_id"] != cultivo.finca_id:
            await self._finca_administrable(user_id, rol, valores["finca_id"], bloquear=True)
        for campo, valor in valores.items():
            setattr(cultivo, campo, valor)
        cultivo.updated_at = self._clock()
        await self._sin_cruce(cultivo)
        await self._repo.guardar_cultivo(cultivo)
        return await self._vista(cultivo.id)

    async def eliminar_cultivo(self, user_id: UUID, rol: str, cultivo_id: UUID) -> None:
        # HU_NTP_14 2.1: el servidor revisa de nuevo los tres puntos (T1).
        cultivo = await self._repo.obtener_cultivo(cultivo_id)
        if cultivo is None:
            raise NoExisteError(CULTIVO_NO_EXISTE)
        await self._finca_administrable(user_id, rol, cultivo.finca_id, bloquear=True)
        if await self._repo.tiene_diagnosticos(cultivo_id):
            raise ConflictoError(CULTIVO_CON_DIAGNOSTICOS)
        if await self._repo.tiene_muestras(cultivo_id):
            raise ConflictoError(CULTIVO_CON_MUESTRAS)
        await self._repo.eliminar_cultivo(cultivo_id)

    # ----------------------------------------------------------------- ayudas
    async def _finca_administrable(self, user_id: UUID, rol: str, finca_id: UUID, bloquear: bool = False) -> Finca:
        if rol != SUPERVISOR:
            raise SinPermisoError(SIN_PERMISO_ADMINISTRAR)
        finca = await self._repo.obtener_finca(finca_id, bloquear=bloquear)
        if finca is None:
            raise NoExisteError(FINCA_NO_EXISTE)
        if not await self._repo.es_miembro(finca_id, user_id, RolFinca.SUPERVISOR):
            raise SinPermisoError(SIN_PERMISO_ADMINISTRAR)
        return finca

    @staticmethod
    def _validar_finca(datos: DatosFinca) -> tuple[str, str, str | None]:
        nombre, ubicacion = _limpio(datos.nombre), _limpio(datos.ubicacion)
        descripcion = _limpio(datos.descripcion) or None
        if not nombre or not ubicacion:
            raise DatosInvalidosError(OBLIGATORIOS)
        if not 3 <= len(nombre) <= 100:
            raise DatosInvalidosError(NOMBRE_LARGO, "nombre")
        if len(ubicacion) > 200 or (descripcion and len(descripcion) > 500):
            raise DatosInvalidosError(OBLIGATORIOS)
        return nombre, ubicacion, descripcion

    async def _validar_cultivo(self, datos: DatosCultivo) -> dict:  # type: ignore[type-arg]
        lote = _limpio(datos.lote)
        obligatorios = (datos.finca_id, lote, datos.nombre_cultivo_id, datos.variedad_id,
                        datos.suelo_id, datos.etapa_id, datos.edad_meses)
        if any(v is None or v == "" for v in obligatorios):
            raise DatosInvalidosError(OBLIGATORIOS)
        assert datos.edad_meses is not None
        if datos.edad_meses < 0:
            raise DatosInvalidosError(EDAD_INVALIDA, "edad_meses")
        if (datos.surco_inicial is None) != (datos.surco_final is None):
            raise DatosInvalidosError(SURCOS_INCOMPLETOS, "surcos")
        if datos.surco_inicial is not None and datos.surco_final is not None:
            if datos.surco_inicial < 0 or datos.surco_final < datos.surco_inicial:
                raise DatosInvalidosError(SURCO_FINAL_MENOR, "surcos")
        observaciones = _limpio(datos.observaciones) or None
        if len(lote) > 50 or (observaciones and len(observaciones) > 500):
            raise DatosInvalidosError(OBLIGATORIOS)
        # Las listas solo aceptan valores del catálogo (HU_NTP_11 4.2, T2).
        validos = {(i.tipo, i.id) for i in await self._repo.catalogo()}
        for tipo, valor in ((TipoCatalogo.CULTIVO, datos.nombre_cultivo_id), (TipoCatalogo.VARIEDAD, datos.variedad_id),
                            (TipoCatalogo.SUELO, datos.suelo_id), (TipoCatalogo.ETAPA, datos.etapa_id)):
            if (tipo, valor) not in validos:
                raise DatosInvalidosError(OBLIGATORIOS)
        return {
            "finca_id": datos.finca_id, "lote": lote,
            "surco_inicial": datos.surco_inicial, "surco_final": datos.surco_final,
            "nombre_cultivo_id": datos.nombre_cultivo_id, "variedad_id": datos.variedad_id,
            "suelo_id": datos.suelo_id, "etapa_id": datos.etapa_id,
            "edad_meses": datos.edad_meses, "observaciones": observaciones,
        }

    async def _sin_cruce(self, cultivo: Cultivo) -> None:
        for otro in await self._repo.cultivos_en_lote(cultivo.finca_id, cultivo.lote):
            if otro.id != cultivo.id and misma_clave(otro.lote) == misma_clave(cultivo.lote) \
                    and surcos_se_cruzan(otro, cultivo):
                # Sin surcos en los dos: el caso del numeral 3 del backlog. Con surcos que se
                # cruzan: el texto nuevo de la guía G05 (HU_NTP_11 A1).
                sin_surcos = cultivo.surco_inicial is None
                raise DuplicadoError(CULTIVO_DUPLICADO if sin_surcos else SURCOS_CRUZADOS, "surcos")

    async def _vista(self, cultivo_id: UUID) -> CultivoVista:
        vista = await self._repo.vista_cultivo(cultivo_id)
        if vista is None:
            raise NoExisteError(CULTIVO_NO_EXISTE)
        return vista
