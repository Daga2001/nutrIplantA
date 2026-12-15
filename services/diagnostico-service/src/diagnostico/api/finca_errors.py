"""Traduce los errores de fincas y cultivos a respuestas HTTP con el texto del backlog."""
import logging
import re

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from diagnostico.domain.exceptions.dataset import FALLA as FALLA_DATASET
from diagnostico.domain.exceptions.dataset import OBLIGATORIOS as OBLIGATORIOS_DATASET
from diagnostico.domain.exceptions.dataset import DatasetError
from diagnostico.domain.exceptions.fincas import FALLA, OBLIGATORIOS, FincaError

logger = logging.getLogger(__name__)

_RUTAS = [
    ("POST", r"^/api/v1/fincas/?$", "registrar_finca"),
    ("GET", r"^/api/v1/fincas/?$", "consultar_fincas"),
    ("GET", r"^/api/v1/fincas/[^/]+/?$", "consultar_fincas"),
    ("PUT", r"^/api/v1/fincas/[^/]+/?$", "actualizar_finca"),
    ("DELETE", r"^/api/v1/fincas/[^/]+/?$", "eliminar_finca"),
    ("GET", r"^/api/v1/fincas/[^/]+/cultivos/?$", "consultar_cultivos"),
    ("GET", r"^/api/v1/catalogos/?$", "consultar_cultivos"),
    ("POST", r"^/api/v1/cultivos/?$", "registrar_cultivo"),
    ("PUT", r"^/api/v1/cultivos/[^/]+/?$", "actualizar_cultivo"),
    ("DELETE", r"^/api/v1/cultivos/[^/]+/?$", "eliminar_cultivo"),
]


def falla_de(request: Request) -> str | None:
    if request.method == "POST" and re.match(r"^/api/v1/dataset/muestras/?$", request.url.path):
        return FALLA_DATASET
    for method, pattern, key in _RUTAS:
        if request.method == method and re.match(pattern, request.url.path):
            return FALLA[key]
    return None


async def finca_error(request: Request, exc: FincaError) -> JSONResponse:
    content: dict[str, object] = {"error": type(exc).__name__, "message": exc.message}
    if exc.field:
        content["field"] = exc.field
    return JSONResponse(status_code=exc.status, content=content)


async def dataset_error(request: Request, exc: DatasetError) -> JSONResponse:
    content: dict[str, object] = {"error": type(exc).__name__, "message": exc.message}
    if exc.field:
        content["field"] = exc.field
    return JSONResponse(status_code=exc.status, content=content)


def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse | None:
    """Datos mal formados en fincas, cultivos o muestras: texto de campos obligatorios."""
    if request.url.path.startswith("/api/v1/dataset/"):
        return JSONResponse(status_code=422, content={"error": "validation_error", "message": OBLIGATORIOS_DATASET})
    if falla_de(request) is None:
        return None
    return JSONResponse(status_code=422, content={"error": "validation_error", "message": OBLIGATORIOS})
