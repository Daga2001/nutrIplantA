"""
HU_NTP_32: cargar imágenes al conjunto de datos de entrenamiento.

Reglas: solo el rol INVESTIGADOR (4.1); las dos fotos van juntas o no se guarda
nada (4.3); el sistema pone identificador, fecha y usuario (4.4); la muestra queda
con la finca y el cultivo (4.5); se guarda en Garage (A4) en su resolución
original y sin GPS (4.8 y 4.11).
"""
import asyncio
from dataclasses import dataclass
from uuid import UUID, uuid4

from diagnostico.domain.exceptions.dataset import (
    OBLIGATORIOS,
    SELECCIONE_FINCA,
    SIN_CULTIVOS,
    SIN_PERMISO,
    SURCO_Y_PLANTA,
    DatasetError,
    DatoInvalidoError,
    MuestraNoExisteError,
    SinPermisoDatasetError,
)
from diagnostico.domain.models.muestra import (
    ArchivoSubido,
    Cara,
    Foto,
    FotoProcesada,
    Muestra,
    MuestraVista,
    NivelIncidencia,
    OpcionCultivo,
    OpcionFinca,
    Version,
    clave_foto,
    clave_miniatura,
)
from diagnostico.domain.repositories.i_dataset import (
    IDatasetRepository,
    IImageProcessor,
    IObjectStorage,
)

INVESTIGADOR = "INVESTIGADOR"


@dataclass(frozen=True)
class DatosMuestra:
    finca_id: UUID | None
    cultivo_id: UUID | None
    surco: str | None
    planta: str | None
    nivel_id: int | None
    observaciones: str | None


class DatasetService:
    def __init__(self, repo: IDatasetRepository, storage: IObjectStorage, images: IImageProcessor) -> None:
        self._repo = repo
        self._storage = storage
        self._images = images

    @staticmethod
    def _solo_investigador(rol: str) -> None:
        if rol != INVESTIGADOR:
            raise SinPermisoDatasetError(SIN_PERMISO)

    async def fincas(self, rol: str) -> list[OpcionFinca]:
        self._solo_investigador(rol)
        return await self._repo.fincas()

    async def cultivos(self, rol: str, finca_id: UUID) -> list[OpcionCultivo]:
        self._solo_investigador(rol)
        return await self._repo.cultivos(finca_id)

    async def niveles(self, rol: str) -> list[NivelIncidencia]:
        self._solo_investigador(rol)
        return await self._repo.niveles()

    async def recientes(self, rol: str, limite: int = 20) -> list[MuestraVista]:
        self._solo_investigador(rol)
        return await self._repo.recientes(limite)

    async def cargar(
        self,
        user_id: UUID,
        rol: str,
        datos: DatosMuestra,
        haz: ArchivoSubido | None,
        enves: ArchivoSubido | None,
    ) -> Muestra:
        self._solo_investigador(rol)
        surco, planta, observaciones = await self._validar(datos, haz, enves)
        assert haz is not None and enves is not None and datos.finca_id and datos.cultivo_id
        # El tratamiento de las fotos usa CPU: se hace fuera del hilo de las peticiones.
        foto_haz = await asyncio.to_thread(self._images.procesar, haz.nombre, haz.contenido)
        foto_enves = await asyncio.to_thread(self._images.procesar, enves.nombre, enves.contenido)

        muestra_id = uuid4()
        guardadas: list[str] = []
        try:
            fotos = {}
            for cara, foto in ((Cara.HAZ, foto_haz), (Cara.ENVES, foto_enves)):
                fotos[cara] = await self._guardar_foto(muestra_id, cara, foto, guardadas)
            muestra = Muestra(
                id=muestra_id,
                finca_id=datos.finca_id,
                cultivo_id=datos.cultivo_id,
                surco=surco,
                planta=planta,
                nivel_id=datos.nivel_id,
                observaciones=observaciones,
                created_by=user_id,
                haz=fotos[Cara.HAZ],
                enves=fotos[Cara.ENVES],
            )
            return await self._repo.guardar(muestra)
        except BaseException:
            # Todo o nada (4.3): si algo falla, no queda ninguna de las dos fotos.
            for clave in guardadas:
                try:
                    await self._storage.borrar(clave)
                except Exception:  # noqa: BLE001 - se intenta borrar todo lo que se pueda
                    pass
            raise

    async def _guardar_foto(self, muestra_id: UUID, cara: Cara, foto: FotoProcesada, guardadas: list[str]) -> Foto:
        clave = clave_foto(muestra_id, cara, foto.extension)
        await self._storage.guardar(clave, foto.contenido, foto.tipo)
        guardadas.append(clave)
        miniatura = clave_miniatura(muestra_id, cara)
        await self._storage.guardar(miniatura, foto.miniatura, "image/jpeg")
        guardadas.append(miniatura)
        return Foto(clave, miniatura, foto.tipo, foto.ancho, foto.alto, len(foto.contenido))

    async def _validar(
        self, datos: DatosMuestra, haz: ArchivoSubido | None, enves: ArchivoSubido | None
    ) -> tuple[str, int, str | None]:
        if datos.finca_id is None or not await self._repo.finca_existe(datos.finca_id):
            raise DatoInvalidoError(SELECCIONE_FINCA, "finca")
        if not await self._repo.cultivos(datos.finca_id):
            raise DatoInvalidoError(SIN_CULTIVOS, "cultivo")
        if datos.cultivo_id is None or not await self._repo.cultivo_de_finca(datos.cultivo_id, datos.finca_id):
            raise DatoInvalidoError(OBLIGATORIOS, "cultivo")
        surco = (datos.surco or "").strip()
        planta_texto = (datos.planta or "").strip()
        if not surco or len(surco) > 10 or not surco.isalnum() or not planta_texto.isdigit() or int(planta_texto) < 1:
            raise DatoInvalidoError(SURCO_Y_PLANTA, "surco")
        if haz is None or enves is None:
            raise DatoInvalidoError(OBLIGATORIOS, "haz" if haz is None else "enves")
        if datos.nivel_id is not None and datos.nivel_id not in {n.id for n in await self._repo.niveles()}:
            raise DatoInvalidoError(OBLIGATORIOS, "nivel")
        observaciones = (datos.observaciones or "").strip() or None
        if observaciones and len(observaciones) > 500:
            raise DatoInvalidoError(OBLIGATORIOS, "observaciones")
        return surco, int(planta_texto), observaciones

    async def archivo(self, muestra_id: UUID, cara: Cara, version: Version) -> tuple[bytes, str]:
        """Lee una foto para servirla con un enlace temporal (T1)."""
        muestra = await self._repo.obtener(muestra_id)
        if muestra is None:
            raise MuestraNoExisteError("La muestra no existe.")
        foto = muestra.foto(cara)
        if version == Version.MINIATURA:
            return await self._storage.leer(foto.miniatura), "image/jpeg"
        return await self._storage.leer(foto.clave), foto.tipo


__all__ = ["DatasetError", "DatasetService", "DatosMuestra"]
