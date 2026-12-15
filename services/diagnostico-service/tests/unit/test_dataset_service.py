"""HU_NTP_32: reglas de la carga de muestras, fotos sin GPS y enlaces temporales."""
import io
from uuid import uuid4

import piexif
import pytest
from PIL import Image

from diagnostico.api.enlaces import FirmaEnlaces
from diagnostico.domain.exceptions.dataset import (
    FORMATO,
    INVALIDO,
    OBLIGATORIOS,
    SELECCIONE_FINCA,
    SIN_CULTIVOS,
    SIN_PERMISO,
    SURCO_Y_PLANTA,
    AlmacenamientoError,
    DatoInvalidoError,
    SinPermisoDatasetError,
)
from diagnostico.domain.models.muestra import ArchivoSubido, Cara, Version, nombre_corto
from diagnostico.domain.services.dataset_service import DatasetService, DatosMuestra
from diagnostico.infrastructure.images.pillow_processor import PillowImageProcessor
from diagnostico.infrastructure.persistence.in_memory_dataset_repository import (
    InMemoryDatasetRepository,
)
from diagnostico.infrastructure.storage.object_storage import (
    InMemoryObjectStorage,
    LocalObjectStorage,
)
from tests.fotos import gif, jpeg_con_gps, png_con_gps

INV = uuid4()
FINCA, OTRA_FINCA, CULTIVO = uuid4(), uuid4(), uuid4()


@pytest.fixture
def repo() -> InMemoryDatasetRepository:
    r = InMemoryDatasetRepository()
    r.fincas_ = {FINCA: "Finca El Recreo", OTRA_FINCA: "Finca Sin Cultivos"}
    r.cultivos_ = {CULTIVO: (FINCA, "Uva Isabella · Lote 3")}
    return r


@pytest.fixture
def storage() -> InMemoryObjectStorage:
    return InMemoryObjectStorage()


@pytest.fixture
def service(repo, storage) -> DatasetService:
    return DatasetService(repo, storage, PillowImageProcessor())


def datos(**cambios) -> DatosMuestra:
    base = {"finca_id": FINCA, "cultivo_id": CULTIVO, "surco": "3", "planta": "8", "nivel_id": 2,
            "observaciones": " Hoja de la parte media. "}
    return DatosMuestra(**{**base, **cambios})


HAZ = ArchivoSubido("haz.jpg", jpeg_con_gps())
ENVES = ArchivoSubido("envés.PNG", png_con_gps())


async def test_carga_las_dos_fotos_juntas_sin_gps_y_en_su_resolucion(service, repo, storage):
    muestra = await service.cargar(INV, "INVESTIGADOR", datos(), HAZ, ENVES)
    assert (muestra.numero, muestra.created_by, muestra.surco, muestra.planta) == (1, INV, "3", 8)
    assert muestra.observaciones == "Hoja de la parte media."
    assert len(storage.objetos) == 4  # haz, envés y sus miniaturas
    haz, _ = storage.objetos[muestra.haz.clave]
    assert piexif.load(haz)["GPS"] == {}
    assert Image.open(io.BytesIO(haz)).size == (900, 600) == (muestra.haz.ancho, muestra.haz.alto)
    assert haz[haz.index(b"\xff\xda"):] == HAZ.contenido[HAZ.contenido.index(b"\xff\xda"):]  # sin recomprimir
    enves, tipo = storage.objetos[muestra.enves.clave]
    assert tipo == "image/png" and muestra.enves.clave.endswith(".png")
    assert dict(Image.open(io.BytesIO(enves)).getexif().get_ifd(0x8825)) == {}
    assert Image.open(io.BytesIO(enves)).tobytes() == Image.open(io.BytesIO(ENVES.contenido)).tobytes()
    miniatura, _ = storage.objetos[muestra.haz.miniatura]
    assert max(Image.open(io.BytesIO(miniatura)).size) <= 480


@pytest.mark.parametrize("rol", ["SUPERVISOR", "AGRICULTOR", "ADMIN", ""])
async def test_solo_investigadores(service, rol):
    with pytest.raises(SinPermisoDatasetError) as exc:
        await service.cargar(INV, rol, datos(), HAZ, ENVES)
    assert exc.value.message == SIN_PERMISO
    with pytest.raises(SinPermisoDatasetError):
        await service.fincas(rol)


@pytest.mark.parametrize(("cambio", "mensaje"), [
    ({"finca_id": None}, SELECCIONE_FINCA),
    ({"finca_id": uuid4()}, SELECCIONE_FINCA),
    ({"finca_id": OTRA_FINCA}, SIN_CULTIVOS),
    ({"cultivo_id": None}, OBLIGATORIOS),
    ({"cultivo_id": uuid4()}, OBLIGATORIOS),
    ({"surco": ""}, SURCO_Y_PLANTA),
    ({"surco": "12345678901"}, SURCO_Y_PLANTA),
    ({"surco": "3-A"}, SURCO_Y_PLANTA),
    ({"planta": ""}, SURCO_Y_PLANTA),
    ({"planta": "0"}, SURCO_Y_PLANTA),
    ({"planta": "2.5"}, SURCO_Y_PLANTA),
    ({"nivel_id": 99}, OBLIGATORIOS),
    ({"observaciones": "x" * 501}, OBLIGATORIOS),
])
async def test_validaciones_con_su_texto(service, storage, cambio, mensaje):
    with pytest.raises(DatoInvalidoError) as exc:
        await service.cargar(INV, "INVESTIGADOR", datos(**cambio), HAZ, ENVES)
    assert exc.value.message == mensaje
    assert storage.objetos == {}


async def test_sin_nivel_la_carga_sigue(service):
    muestra = await service.cargar(INV, "INVESTIGADOR", datos(nivel_id=None, observaciones=None), HAZ, ENVES)
    assert (muestra.nivel_id, muestra.observaciones) == (None, None)


@pytest.mark.parametrize("faltante", ["haz", "enves"])
async def test_no_se_carga_una_foto_sin_la_otra(service, storage, repo, faltante):
    with pytest.raises(DatoInvalidoError) as exc:
        await service.cargar(INV, "INVESTIGADOR", datos(), None if faltante == "haz" else HAZ,
                             None if faltante == "enves" else ENVES)
    assert (exc.value.message, exc.value.field) == (OBLIGATORIOS, faltante)
    assert storage.objetos == {} and repo.muestras == []


@pytest.mark.parametrize(("archivo", "mensaje"), [
    (ArchivoSubido("hoja.gif", gif()), FORMATO),
    (ArchivoSubido("hoja.heic", b"algo"), FORMATO),
    (ArchivoSubido("hoja.png", gif()), FORMATO),
    (ArchivoSubido("hoja.jpg", b""), INVALIDO),
    (ArchivoSubido("hoja.jpg", b"no es una imagen"), INVALIDO),
    (ArchivoSubido("hoja.jpg", jpeg_con_gps()[:4000]), INVALIDO),
])
async def test_archivos_no_permitidos_o_danados(service, storage, archivo, mensaje):
    with pytest.raises(DatoInvalidoError) as exc:
        await service.cargar(INV, "INVESTIGADOR", datos(), HAZ, archivo)
    assert exc.value.message == mensaje
    assert storage.objetos == {}


@pytest.mark.parametrize("falla_en", [1, 2, 3, 4])
async def test_todo_o_nada_si_garage_falla(service, storage, repo, falla_en):
    storage.falla_en = falla_en
    with pytest.raises(AlmacenamientoError):
        await service.cargar(INV, "INVESTIGADOR", datos(), HAZ, ENVES)
    assert storage.objetos == {} and repo.muestras == []


async def test_si_la_base_falla_se_borran_las_fotos(service, storage, repo):
    async def falla(muestra):
        raise RuntimeError("sin base")

    repo.guardar = falla  # type: ignore[method-assign]
    with pytest.raises(RuntimeError):
        await service.cargar(INV, "INVESTIGADOR", datos(), HAZ, ENVES)
    assert storage.objetos == {}


async def test_listas_recientes_y_archivo(service):
    muestra = await service.cargar(INV, "INVESTIGADOR", datos(), HAZ, ENVES)
    assert [f.nombre for f in await service.fincas("INVESTIGADOR")] == ["Finca El Recreo", "Finca Sin Cultivos"]
    assert [c.nombre for c in await service.cultivos("INVESTIGADOR", FINCA)] == ["Uva Isabella · Lote 3"]
    assert [n.nombre for n in await service.niveles("INVESTIGADOR")] == ["Baja", "Media"]
    [vista] = await service.recientes("INVESTIGADOR")
    assert (vista.finca_nombre, vista.nivel_nombre) == ("Finca El Recreo", "Media")
    contenido, tipo = await service.archivo(muestra.id, Cara.ENVES, Version.ORIGINAL)
    assert tipo == "image/png" and contenido.startswith(b"\x89PNG")
    _, tipo_min = await service.archivo(muestra.id, Cara.HAZ, Version.MINIATURA)
    assert tipo_min == "image/jpeg"


def test_enlaces_temporales_firmados():
    firma = FirmaEnlaces("s" * 40, vigencia=600)
    mid = uuid4()
    enlace = firma.enlace(mid, Cara.HAZ, Version.ORIGINAL, ahora=1_000_000)
    vence = int(enlace.split("vence=")[1].split("&")[0])
    valor = enlace.split("firma=")[1]
    assert vence == 1_000_600
    otra = FirmaEnlaces("s" * 40, vigencia=600)
    futuro = otra.enlace(mid, Cara.HAZ, Version.ORIGINAL)
    v2, f2 = int(futuro.split("vence=")[1].split("&")[0]), futuro.split("firma=")[1]
    assert otra.valido(mid, Cara.HAZ, Version.ORIGINAL, v2, f2)
    assert not otra.valido(mid, Cara.ENVES, Version.ORIGINAL, v2, f2)  # otra foto
    assert not otra.valido(mid, Cara.HAZ, Version.ORIGINAL, v2 + 3600, f2)  # alargar el plazo
    assert not otra.valido(mid, Cara.HAZ, Version.ORIGINAL, vence, valor)  # vencido
    assert not FirmaEnlaces("t" * 40, 600).valido(mid, Cara.HAZ, Version.ORIGINAL, v2, f2)  # otra llave


def test_nombre_corto():
    assert [nombre_corto(n) for n in ("Ana Rojas Pérez", "Javier", "", None)] == ["A. Rojas", "Javier", "—", "—"]


async def test_carpeta_local_no_sale_de_su_raiz(tmp_path):
    local = LocalObjectStorage(str(tmp_path / "datos"))
    await local.guardar("muestras/a/haz.jpg", b"x", "image/jpeg")
    assert await local.leer("muestras/a/haz.jpg") == b"x"
    await local.borrar("muestras/a/haz.jpg")
    with pytest.raises(AlmacenamientoError):
        await local.leer("muestras/a/haz.jpg")
    with pytest.raises(AlmacenamientoError):
        await local.guardar("../fuera.jpg", b"x", "image/jpeg")
