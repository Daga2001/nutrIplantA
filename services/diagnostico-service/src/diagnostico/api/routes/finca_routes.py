"""
Fincas y cultivos del supervisor (HU_NTP_07 a HU_NTP_14) y listas del formulario.

Las respuestas de error llevan el texto exacto del backlog en «message» y, si
corresponde a un campo, su nombre en «field».
"""
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from diagnostico.api.dependencies import CLAIMS, Claims
from diagnostico.domain.exceptions.fincas import EXITO, VACIO
from diagnostico.domain.models.finca import CultivoVista, FincaResumen, TipoCatalogo
from diagnostico.domain.services.finca_service import DatosCultivo, DatosFinca, FincaService

router = APIRouter(tags=["fincas"])


def get_finca_service() -> FincaService:
    raise NotImplementedError  # lo reemplaza main.py con la sesión de base de datos


SERVICE = Depends(get_finca_service)


class FincaRequest(BaseModel):
    nombre: str = Field(default="", max_length=300)
    ubicacion: str = Field(default="", max_length=600)
    descripcion: str | None = Field(default=None, max_length=1500)


class FincaDto(BaseModel):
    id: UUID
    nombre: str
    ubicacion: str
    descripcion: str | None
    cultivos: int
    agricultores: int
    created_at: datetime


class FincaListResponse(BaseModel):
    items: list[FincaDto]
    message: str | None = None


class MessageResponse(BaseModel):
    message: str


class FincaSavedResponse(BaseModel):
    message: str
    finca: FincaDto


class CultivoRequest(BaseModel):
    finca_id: UUID | None = None
    lote: str = Field(default="", max_length=200)
    surco_inicial: int | None = Field(default=None, ge=-2147483648, le=2147483647)
    surco_final: int | None = Field(default=None, ge=-2147483648, le=2147483647)
    nombre_cultivo_id: int | None = None
    variedad_id: int | None = None
    suelo_id: int | None = None
    etapa_id: int | None = None
    edad_meses: int | None = Field(default=None, ge=-2147483648, le=2147483647)
    observaciones: str | None = Field(default=None, max_length=1500)

    def datos(self) -> DatosCultivo:
        return DatosCultivo(**self.model_dump())


class CultivoDto(BaseModel):
    id: UUID
    finca_id: UUID
    finca_nombre: str
    lote: str
    surco_inicial: int | None
    surco_final: int | None
    nombre_cultivo_id: int
    nombre_cultivo: str
    variedad_id: int
    variedad: str
    suelo_id: int
    suelo: str
    etapa_id: int
    etapa: str
    edad_meses: int
    observaciones: str | None
    created_at: datetime


class CultivoListResponse(BaseModel):
    items: list[CultivoDto]
    message: str | None = None


class CultivoSavedResponse(BaseModel):
    message: str
    cultivo: CultivoDto


class OpcionDto(BaseModel):
    id: int
    nombre: str


class CatalogoResponse(BaseModel):
    cultivos: list[OpcionDto]
    variedades: list[OpcionDto]
    suelos: list[OpcionDto]
    etapas: list[OpcionDto]


def _finca(r: FincaResumen) -> FincaDto:
    return FincaDto(id=r.id, nombre=r.nombre, ubicacion=r.ubicacion, descripcion=r.descripcion,
                    cultivos=r.cultivos, agricultores=r.agricultores, created_at=r.created_at)


def _cultivo(v: CultivoVista) -> CultivoDto:
    c = v.cultivo
    return CultivoDto(
        id=c.id, finca_id=c.finca_id, finca_nombre=v.finca_nombre, lote=c.lote, surco_inicial=c.surco_inicial,
        surco_final=c.surco_final, nombre_cultivo_id=c.nombre_cultivo_id, nombre_cultivo=v.nombre_cultivo,
        variedad_id=c.variedad_id, variedad=v.variedad, suelo_id=c.suelo_id, suelo=v.suelo, etapa_id=c.etapa_id,
        etapa=v.etapa, edad_meses=c.edad_meses, observaciones=c.observaciones, created_at=c.created_at,
    )


# ------------------------------------------------------------------- listas
@router.get("/api/v1/catalogos", response_model=CatalogoResponse, summary="Listas del formulario de cultivo")
async def catalogos(_: Claims = CLAIMS, service: FincaService = SERVICE) -> CatalogoResponse:
    items = await service.catalogo()

    def opciones(tipo: TipoCatalogo) -> list[OpcionDto]:
        return [OpcionDto(id=i.id, nombre=i.nombre) for i in items[tipo]]

    return CatalogoResponse(cultivos=opciones(TipoCatalogo.CULTIVO), variedades=opciones(TipoCatalogo.VARIEDAD),
                            suelos=opciones(TipoCatalogo.SUELO), etapas=opciones(TipoCatalogo.ETAPA))


# ------------------------------------------------------------------- fincas
@router.get("/api/v1/fincas", response_model=FincaListResponse, summary="Mis fincas (HU_NTP_08)")
async def mis_fincas(claims: Claims = CLAIMS, service: FincaService = SERVICE) -> FincaListResponse:
    fincas = await service.mis_fincas(claims.user_id, claims.role)
    return FincaListResponse(items=[_finca(f) for f in fincas], message=None if fincas else VACIO["fincas"])


@router.post("/api/v1/fincas", response_model=FincaSavedResponse, status_code=status.HTTP_201_CREATED,
             summary="Registrar finca (HU_NTP_07)")
async def registrar_finca(payload: FincaRequest, claims: Claims = CLAIMS,
                          service: FincaService = SERVICE) -> FincaSavedResponse:
    finca = await service.registrar_finca(claims.user_id, claims.role, DatosFinca(**payload.model_dump()))
    detalle = await service.detalle_finca(claims.user_id, claims.role, finca.id)
    return FincaSavedResponse(message=EXITO["finca_creada"], finca=_finca(detalle))


@router.get("/api/v1/fincas/{finca_id}", response_model=FincaDto, summary="Detalle de finca (HU_NTP_08 A4)")
async def detalle_finca(finca_id: UUID, claims: Claims = CLAIMS, service: FincaService = SERVICE) -> FincaDto:
    return _finca(await service.detalle_finca(claims.user_id, claims.role, finca_id))


@router.put("/api/v1/fincas/{finca_id}", response_model=FincaSavedResponse, summary="Actualizar finca (HU_NTP_09)")
async def actualizar_finca(finca_id: UUID, payload: FincaRequest, claims: Claims = CLAIMS,
                           service: FincaService = SERVICE) -> FincaSavedResponse:
    await service.actualizar_finca(claims.user_id, claims.role, finca_id, DatosFinca(**payload.model_dump()))
    detalle = await service.detalle_finca(claims.user_id, claims.role, finca_id)
    return FincaSavedResponse(message=EXITO["finca_actualizada"], finca=_finca(detalle))


@router.delete("/api/v1/fincas/{finca_id}", response_model=MessageResponse, summary="Eliminar finca (HU_NTP_10)")
async def eliminar_finca(finca_id: UUID, claims: Claims = CLAIMS, service: FincaService = SERVICE) -> MessageResponse:
    await service.eliminar_finca(claims.user_id, claims.role, finca_id)
    return MessageResponse(message=EXITO["finca_eliminada"])


# ----------------------------------------------------------------- cultivos
@router.get("/api/v1/fincas/{finca_id}/cultivos", response_model=CultivoListResponse,
            summary="Cultivos de una finca (HU_NTP_12)")
async def cultivos_de_finca(finca_id: UUID, claims: Claims = CLAIMS,
                            service: FincaService = SERVICE) -> CultivoListResponse:
    cultivos = await service.cultivos_de_finca(claims.user_id, claims.role, finca_id)
    return CultivoListResponse(items=[_cultivo(c) for c in cultivos],
                               message=None if cultivos else VACIO["cultivos"])


@router.post("/api/v1/cultivos", response_model=CultivoSavedResponse, status_code=status.HTTP_201_CREATED,
             summary="Registrar cultivo (HU_NTP_11)")
async def registrar_cultivo(payload: CultivoRequest, claims: Claims = CLAIMS,
                            service: FincaService = SERVICE) -> CultivoSavedResponse:
    vista = await service.registrar_cultivo(claims.user_id, claims.role, payload.datos())
    return CultivoSavedResponse(message=EXITO["cultivo_creado"], cultivo=_cultivo(vista))


@router.put("/api/v1/cultivos/{cultivo_id}", response_model=CultivoSavedResponse,
            summary="Actualizar cultivo (HU_NTP_13)")
async def actualizar_cultivo(cultivo_id: UUID, payload: CultivoRequest, claims: Claims = CLAIMS,
                             service: FincaService = SERVICE) -> CultivoSavedResponse:
    vista = await service.actualizar_cultivo(claims.user_id, claims.role, cultivo_id, payload.datos())
    return CultivoSavedResponse(message=EXITO["cultivo_actualizado"], cultivo=_cultivo(vista))


@router.delete("/api/v1/cultivos/{cultivo_id}", response_model=MessageResponse, summary="Eliminar cultivo (HU_NTP_14)")
async def eliminar_cultivo(cultivo_id: UUID, claims: Claims = CLAIMS,
                           service: FincaService = SERVICE) -> MessageResponse:
    await service.eliminar_cultivo(claims.user_id, claims.role, cultivo_id)
    return MessageResponse(message=EXITO["cultivo_eliminado"])
