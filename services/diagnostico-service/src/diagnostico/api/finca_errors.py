"""Traduce los errores de fincas y cultivos a respuestas HTTP con el texto del backlog."""
import logging
import re

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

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
    for method, pattern, key in _RUTAS:
        if request.method == method and re.match(pattern, request.url.path):
            return FALLA[key]
    return None


async def finca_error(request: Request, exc: FincaError) -> JSONResponse:
    content: dict[str, object] = {"error": type(exc).__name__, "message": exc.message}
    if exc.field:
        content["field"] = exc.field
    return JSONResponse(status_code=exc.status, content=content)


def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse | None:
    """Datos mal formados en fincas o cultivos: se responde con el texto de campos obligatorios."""
    if falla_de(request) is None:
        return None
    return JSONResponse(status_code=422, content={"error": "validation_error", "message": OBLIGATORIOS})
