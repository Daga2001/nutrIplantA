"""
Banco de imágenes de entrenamiento (HU_NTP_32): opciones del formulario W-06,
carga de muestras y últimas muestras de W-05. Solo para el rol INVESTIGADOR (el
gateway y el servicio lo revisan). Las fotos se sirven con enlaces temporales.
"""
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from pydantic import BaseModel

from diagnostico.api.dependencies import CLAIMS, Claims
from diagnostico.api.enlaces import FirmaEnlaces
from diagnostico.domain.exceptions.dataset import (
    EXITO,
    MAX_BYTES,
    SIN_CULTIVOS,
    TAMANO,
    ArchivoMuyGrandeError,
)
from diagnostico.domain.models.muestra import ArchivoSubido, Cara, Muestra, MuestraVista, Version
from diagnostico.domain.services.dataset_service import DatasetService, DatosMuestra

router = APIRouter(prefix="/api/v1/dataset", tags=["dataset"])


def get_dataset_service() -> DatasetService:
    raise NotImplementedError  # lo reemplaza main.py


def get_firma() -> FirmaEnlaces:
    raise NotImplementedError  # lo reemplaza main.py


SERVICE = Depends(get_dataset_service)
FIRMA = Depends(get_firma)


class OpcionDto(BaseModel):
    id: UUID
    nombre: str


class FincaOpcionDto(OpcionDto):
    # «Ver mapa»: los mapas llegan con HU_NTP_41 (A5).
    tiene_mapa: bool = False


class ListaFincas(BaseModel):
    items: list[FincaOpcionDto]


class ListaCultivos(BaseModel):
    items: list[OpcionDto]
    message: str | None = None


class NivelDto(BaseModel):
    id: int
    nombre: str
    imagen: str


class ListaNiveles(BaseModel):
    items: list[NivelDto]


class FotoDto(BaseModel):
    miniatura: str
    original: str
    ancho: int
    alto: int


class MuestraDto(BaseModel):
    id: UUID
    codigo: str
    finca: str | None = None
    cultivo: str | None = None
    lote: str | None = None
    surco: str
    planta: int
    ubicacion: str
    incidencia: str | None = None
    observaciones: str | None
    cargada: datetime
    cargada_por: str | None = None
    haz: FotoDto
    enves: FotoDto


class ListaMuestras(BaseModel):
    items: list[MuestraDto]


class MuestraCargada(BaseModel):
    message: str
    muestra: MuestraDto


def _fotos(muestra: Muestra, firma: FirmaEnlaces) -> dict[str, FotoDto]:
    return {
        cara.value: FotoDto(
            miniatura=firma.enlace(muestra.id, cara, Version.MINIATURA),
            original=firma.enlace(muestra.id, cara, Version.ORIGINAL),
            ancho=muestra.foto(cara).ancho,
            alto=muestra.foto(cara).alto,
        )
        for cara in Cara
    }


def _dto(muestra: Muestra, firma: FirmaEnlaces, vista: MuestraVista | None = None) -> MuestraDto:
    return MuestraDto(
        id=muestra.id,
        codigo=f"M-{muestra.numero}",
        finca=vista.finca_nombre if vista else None,
        cultivo=vista.cultivo_nombre if vista else None,
        lote=vista.lote if vista else None,
        surco=muestra.surco,
        planta=muestra.planta,
        # A1: la planta se muestra como «S3 · P8».
        ubicacion=f"S{muestra.surco} · P{muestra.planta}",
        incidencia=vista.nivel_nombre if vista else None,
        observaciones=muestra.observaciones,
        cargada=muestra.created_at,
        cargada_por=vista.cargada_por if vista else None,
        **_fotos(muestra, firma),
    )


async def _leer(archivo: UploadFile | None) -> ArchivoSubido | None:
    """Lee el archivo por partes y se detiene si pasa de 50 MB (numerales 2.6 y 2.7)."""
    if archivo is None or not archivo.filename:
        return None
    partes: list[bytes] = []
    total = 0
    while parte := await archivo.read(1024 * 1024):
        total += len(parte)
        if total > MAX_BYTES:
            raise ArchivoMuyGrandeError(TAMANO, "archivo")
        partes.append(parte)
    return ArchivoSubido(archivo.filename, b"".join(partes))


@router.get("/fincas", response_model=ListaFincas, summary="Fincas para cargar imágenes")
async def fincas(claims: Claims = CLAIMS, service: DatasetService = SERVICE) -> ListaFincas:
    return ListaFincas(items=[FincaOpcionDto(id=f.id, nombre=f.nombre) for f in await service.fincas(claims.role)])


@router.get("/fincas/{finca_id}/cultivos", response_model=ListaCultivos, summary="Cultivos de la finca elegida")
async def cultivos(finca_id: UUID, claims: Claims = CLAIMS, service: DatasetService = SERVICE) -> ListaCultivos:
    items = await service.cultivos(claims.role, finca_id)
    return ListaCultivos(
        items=[OpcionDto(id=c.id, nombre=c.nombre) for c in items], message=None if items else SIN_CULTIVOS
    )


@router.get("/niveles", response_model=ListaNiveles, summary="Niveles de incidencia con su imagen de referencia")
async def niveles(claims: Claims = CLAIMS, service: DatasetService = SERVICE) -> ListaNiveles:
    return ListaNiveles(items=[NivelDto(id=n.id, nombre=n.nombre, imagen=n.imagen) for n in await service.niveles(claims.role)])


@router.get("/muestras", response_model=ListaMuestras, summary="Últimas muestras cargadas")
async def muestras(
    limite: int = Query(default=20, ge=1, le=100),
    claims: Claims = CLAIMS,
    service: DatasetService = SERVICE,
    firma: FirmaEnlaces = FIRMA,
) -> ListaMuestras:
    vistas = await service.recientes(claims.role, limite)
    return ListaMuestras(items=[_dto(v.muestra, firma, v) for v in vistas])


@router.post("/muestras", response_model=MuestraCargada, status_code=status.HTTP_201_CREATED,
             summary="Cargar una muestra: haz y envés de la misma hoja (HU_NTP_32)")
async def cargar(
    finca_id: UUID | None = Form(default=None),
    cultivo_id: UUID | None = Form(default=None),
    surco: str | None = Form(default=None, max_length=50),
    planta: str | None = Form(default=None, max_length=12),
    nivel_id: int | None = Form(default=None),
    observaciones: str | None = Form(default=None, max_length=2000),
    haz: UploadFile | None = File(default=None),
    enves: UploadFile | None = File(default=None),
    claims: Claims = CLAIMS,
    service: DatasetService = SERVICE,
    firma: FirmaEnlaces = FIRMA,
) -> MuestraCargada:
    datos = DatosMuestra(finca_id, cultivo_id, surco, planta, nivel_id, observaciones)
    muestra = await service.cargar(claims.user_id, claims.role, datos, await _leer(haz), await _leer(enves))
    return MuestraCargada(message=EXITO, muestra=_dto(muestra, firma))


@router.get("/archivos/{muestra_id}/{cara}/{version}", summary="Foto por enlace temporal", include_in_schema=False)
async def archivo(
    muestra_id: UUID,
    cara: Cara,
    version: Version,
    vence: int = Query(...),
    firma_enlace: str = Query(..., alias="firma", max_length=64),
    service: DatasetService = SERVICE,
    firma: FirmaEnlaces = FIRMA,
) -> Response:
    if not firma.valido(muestra_id, cara, version, vence, firma_enlace):
        raise HTTPException(status_code=403, detail="El enlace venció. Recargue la página.")
    contenido, tipo = await service.archivo(muestra_id, cara, version)
    return Response(
        content=contenido,
        media_type=tipo,
        headers={
            "Cache-Control": "private, max-age=300",
            "Content-Disposition": "inline",
            "X-Content-Type-Options": "nosniff",
        },
    )
