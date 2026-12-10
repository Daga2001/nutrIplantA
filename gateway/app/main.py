"""
nutrI-plantA API Gateway — Sprint 3.

Proxy real con validación JWT, autorización por rol y rate limiting básico.
"""
import logging
import os
from uuid import uuid4
from contextlib import asynccontextmanager
from typing import Any
from collections.abc import AsyncIterator

import httpx
from starlette.background import BackgroundTask
import jwt
from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from app.registration_rate_limit import RegistrationRateLimiter
from app.availability_privacy import configure_availability_log_privacy

configure_availability_log_privacy()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("gateway")

# ============================================================
# Configuración
# ============================================================
JWT_SECRET = os.getenv("JWT_SECRET_KEY", "")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

AUTH_SERVICE_URL = os.getenv("AUTH_SERVICE_URL", "http://auth-service:8001")
DIAGNOSTICO_SERVICE_URL = os.getenv("DIAGNOSTICO_SERVICE_URL", "http://diagnostico-service:8002")

# Rutas públicas: no requieren token
PUBLIC_PATHS = {
    "/api/v1/health",
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/usernames/availability",
    "/api/v1/auth/refresh",
    # El cierre de sesión funciona con la cookie aunque el access token ya haya vencido.
    "/api/v1/auth/logout",
    # HU_NTP_03: recuperar la contraseña (sin sesión; el enlace protege el cambio).
    "/api/v1/auth/recuperar",
    "/api/v1/auth/health",
    "/api/v1/docs",
    "/api/v1/openapi.json",
    # Fotos del banco de imágenes: las protege el enlace firmado que vence (HU_NTP_32 T1).
    "/api/v1/dataset/archivos",
}

# Rutas que requieren rol específico
ROLE_REQUIRED: dict[str, str] = {
    "/api/v1/investigador": "INVESTIGADOR",
    "/api/v1/admin": "ADMIN",
    # HU_NTP_07 a HU_NTP_14: fincas y cultivos son del supervisor (se revisa también en el servicio).
    "/api/v1/fincas": "SUPERVISOR",
    "/api/v1/cultivos": "SUPERVISOR",
    # HU_NTP_32: banco de imágenes de entrenamiento.
    "/api/v1/dataset": "INVESTIGADOR",
}
DIAGNOSTICO_PREFIXES = (
    "/api/v1/diagnostico", "/api/v1/cultivos", "/api/v1/fincas", "/api/v1/catalogos", "/api/v1/dataset",
)
# Dos fotos de hasta 50 MB cada una más los campos del formulario (HU_NTP_32 2.6 y 2.7).
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(101 * 1024 * 1024)))
UPLOAD_TOO_LARGE = "El archivo supera el tamaño permitido."


def _forbidden_message(path: str, method: str) -> str:
    """Textos del backlog para fincas y cultivos; el texto general para lo demás."""
    if path.startswith(("/api/v1/fincas", "/api/v1/cultivos")):
        if method == "POST" and path.rstrip("/") == "/api/v1/fincas":
            return "No posee permisos para registrar fincas."
        if method == "GET":
            return "No posee permisos para consultar esta información."
        return "No posee permisos para administrar esta finca."
    return "No tiene permisos para acceder a esta sección"


# ============================================================
# HTTP client compartido (connection pool)
# ============================================================
http_client: httpx.AsyncClient | None = None
registration_limiter = RegistrationRateLimiter(
    limit=int(os.getenv("REGISTRATION_RATE_LIMIT", "10")),
    window=int(os.getenv("REGISTRATION_RATE_WINDOW_SECONDS", "60")),
)
availability_limiter = RegistrationRateLimiter(
    limit=int(os.getenv("USERNAME_AVAILABILITY_RATE_LIMIT", "30")),
    window=int(os.getenv("USERNAME_AVAILABILITY_RATE_WINDOW_SECONDS", "60")),
)
# HU_NTP_02 T4: límite de peticiones sobre /login (incluye el segundo paso) y /refresh.
# Es aparte del bloqueo de 15 minutos por cuenta, que vive en auth-service y PostgreSQL.
login_limiter = RegistrationRateLimiter(
    limit=int(os.getenv("LOGIN_RATE_LIMIT", "20")),
    window=int(os.getenv("LOGIN_RATE_WINDOW_SECONDS", "60")),
)
refresh_limiter = RegistrationRateLimiter(
    limit=int(os.getenv("REFRESH_RATE_LIMIT", "30")),
    window=int(os.getenv("REFRESH_RATE_WINDOW_SECONDS", "60")),
)
LOGIN_RATE_MESSAGE = "No fue posible iniciar sesión. Intente nuevamente."
# HU_NTP_03 T4: límite sobre «Enviar enlace» (por IP) y sobre la página del enlace.
recovery_limiter = RegistrationRateLimiter(
    limit=int(os.getenv("RECOVERY_RATE_LIMIT", "10")),
    window=int(os.getenv("RECOVERY_RATE_WINDOW_SECONDS", "900")),
)
recovery_link_limiter = RegistrationRateLimiter(
    limit=int(os.getenv("RECOVERY_LINK_RATE_LIMIT", "30")),
    window=int(os.getenv("RECOVERY_LINK_RATE_WINDOW_SECONDS", "60")),
)
RECOVERY_RATE_MESSAGE = "No fue posible procesar la solicitud de recuperación. Intente nuevamente."


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global http_client
    http_client = httpx.AsyncClient(timeout=30.0)
    logger.info("Gateway iniciando. Auth: %s | Diagnostico: %s",
                AUTH_SERVICE_URL, DIAGNOSTICO_SERVICE_URL)
    yield
    if http_client:
        await http_client.aclose()
    logger.info("Gateway detenido")


# ============================================================
# App
# ============================================================
app = FastAPI(
    title="nutrI-plantA API Gateway",
    description="Punto único de entrada con validación JWT y routing",
    version="0.3.0",
    docs_url="/api/v1/docs",
    openapi_url="/api/v1/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# Helpers
# ============================================================
def _is_public(path: str) -> bool:
    """Verificar si la ruta es pública."""
    if path in PUBLIC_PATHS:
        return True
    # Prefijos públicos
    for pub in PUBLIC_PATHS:
        if path.startswith(pub + "/"):
            return True
    return False


def _required_role(path: str) -> str | None:
    """Retorna el rol requerido para el path, o None si no aplica."""
    for prefix, role in ROLE_REQUIRED.items():
        if path == prefix or path.startswith(prefix + "/"):
            return role
    return None


def _validate_jwt(token: str) -> dict[str, Any]:
    """
    Validar JWT y retornar payload.

    Raises:
        jwt.InvalidTokenError si el token es inválido o expiró.
    """
    payload: dict[str, Any] = jwt.decode(
        token, JWT_SECRET, algorithms=[JWT_ALGORITHM]
    )
    return payload


def _get_target_url(path: str) -> str:
    """Determinar el servicio destino según el path."""
    if path.startswith("/api/v1/auth"):
        return AUTH_SERVICE_URL
    if any(path == p or path.startswith(p + "/") for p in DIAGNOSTICO_PREFIXES):
        return DIAGNOSTICO_SERVICE_URL
    return AUTH_SERVICE_URL


# ============================================================
# Middleware de autenticación
# ============================================================
@app.middleware("http")
async def auth_middleware(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
    path = request.url.path

    if request.method == "GET" and path.rstrip("/") == "/api/v1/auth/usernames/availability":
        retry_after = availability_limiter.retry_after(request.client.host if request.client else "unknown")
        if retry_after:
            return JSONResponse(status_code=429, headers={"Retry-After": str(retry_after), "Cache-Control": "no-store"}, content={
                "error": "rate_limited", "message": "No fue posible completar el registro. Intente nuevamente.",
            })
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    if request.method == "POST" and path.rstrip("/") == "/api/v1/auth/register":
        retry_after = registration_limiter.retry_after(request.client.host if request.client else "unknown")
        if retry_after:
            return JSONResponse(status_code=429, headers={"Retry-After": str(retry_after)}, content={
                "error": "rate_limited", "message": "No fue posible completar el registro. Intente nuevamente.",
            })

    if request.method == "POST":
        normalized = path.rstrip("/")
        limiter = None
        if normalized == "/api/v1/auth/login" or normalized.startswith("/api/v1/auth/login/"):
            limiter = login_limiter
        elif normalized == "/api/v1/auth/refresh":
            limiter = refresh_limiter
        elif normalized == "/api/v1/auth/recuperar":
            limiter = recovery_limiter
        elif normalized.startswith("/api/v1/auth/recuperar/"):
            limiter = recovery_link_limiter
        if limiter is not None:
            retry_after = limiter.retry_after(request.client.host if request.client else "unknown")
            if retry_after:
                message = RECOVERY_RATE_MESSAGE if normalized.startswith("/api/v1/auth/recuperar") else LOGIN_RATE_MESSAGE
                return JSONResponse(status_code=429, headers={"Retry-After": str(retry_after), "Cache-Control": "no-store"},
                                    content={"error": "rate_limited", "message": message})

    # Rutas de health y docs siempre pasan
    if path in {"/api/v1/health", "/", "/api/v1/docs", "/api/v1/openapi.json"}:
        return await call_next(request)

    # Rutas públicas pasan sin validación
    if _is_public(path):
        return await call_next(request)

    # Extraer token del header Authorization
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"error": "unauthorized", "message": "Token de acceso requerido"},
        )

    token = auth_header.removeprefix("Bearer ").strip()

    try:
        payload = _validate_jwt(token)
    except jwt.ExpiredSignatureError:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"error": "token_expired", "message": "Su sesión expiró. Inicie sesión nuevamente"},
        )
    except jwt.InvalidTokenError:
        return JSONResponse(
            status_code=status.HTTP_401_UNAUTHORIZED,
            content={"error": "invalid_token", "message": "Token inválido"},
        )

    # Verificar rol si la ruta lo requiere
    required = _required_role(path)
    if required and payload.get("role") != required:
        return JSONResponse(
            status_code=status.HTTP_403_FORBIDDEN,
            content={"error": "forbidden", "message": _forbidden_message(path, request.method)},
        )

    # Añadir headers internos con datos del usuario
    # (los servicios downstream confían en estos headers)
    request.state.user_id = payload.get("sub", "")
    request.state.user_role = payload.get("role", "")

    return await call_next(request)


# ============================================================
# Endpoints propios del gateway
# ============================================================
@app.get("/api/v1/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "gateway", "version": "0.3.0"}


@app.get("/", tags=["root"])
async def root() -> dict[str, str]:
    return {
        "service": "nutrI-plantA Gateway",
        "docs": "/api/v1/docs",
        "health": "/api/v1/health",
    }


# ============================================================
# Proxy: reenvía peticiones a los servicios downstream
# ============================================================
@app.api_route(
    "/api/v1/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    tags=["proxy"],
)
async def proxy(request: Request, path: str) -> Response:
    """Reenvía la petición al servicio correspondiente."""
    # Las fotos del banco de imágenes pasan en streaming, sin guardarlas completas
    # en la memoria del gateway (HU_NTP_32 T1); el resto se lee completo.
    streaming_upload = request.headers.get("content-type", "").startswith("multipart/form-data")
    if streaming_upload:
        declared = request.headers.get("content-length", "")
        if not declared.isdigit():
            return JSONResponse(
                status_code=411,
                content={"error": "length_required", "message": "No fue posible cargar las imágenes. Intente nuevamente."},
            )
        if int(declared) > MAX_UPLOAD_BYTES:
            return JSONResponse(
                status_code=413, content={"error": "payload_too_large", "message": UPLOAD_TOO_LARGE}
            )
    if http_client is None:
        return JSONResponse(
            status_code=503,
            content={"error": "service_unavailable", "message": "Gateway no disponible"},
        )

    full_path = f"/api/v1/{path}"
    target_base = _get_target_url(full_path)
    target_url = f"{target_base}{full_path}"

    # Construir headers: copiar los del request y añadir los internos
    # IMPORTANTE: eliminar X-User-* entrantes para evitar inyección
    headers = {
        k: v for k, v in request.headers.items()
        if k.lower() not in {"host", "x-user-id", "x-user-role", "x-forwarded-for", "x-trace-id"}
    }

    # trace_id para unir los logs de todos los servicios (T7).
    incoming_trace = request.headers.get("x-trace-id", "")
    headers["X-Trace-Id"] = incoming_trace if incoming_trace.isalnum() and len(incoming_trace) <= 64 else uuid4().hex

    # Añadir headers internos si el usuario está autenticado
    if hasattr(request.state, "user_id") and request.state.user_id:
        headers["X-User-Id"] = request.state.user_id
        headers["X-User-Role"] = request.state.user_role

    body = request.stream() if streaming_upload else await request.body()
    streaming_download = full_path.startswith("/api/v1/dataset/archivos/")

    try:
        extra: dict[str, Any] = {"timeout": httpx.Timeout(30.0, read=300.0, write=300.0)} if streaming_upload else {}
        upstream = http_client.build_request(
            method=request.method,
            url=target_url,
            headers=headers,
            content=body,
            params=dict(request.query_params),
            **extra,
        )
        response = await http_client.send(upstream, stream=streaming_download)
    except httpx.ConnectError:
        logger.error("No se puede conectar a %s", target_url)
        return JSONResponse(
            status_code=503,
            content={"error": "service_unavailable", "message": "Servicio no disponible. Intente más tarde"},
        )
    except httpx.TimeoutException:
        logger.error("Timeout conectando a %s", target_url)
        return JSONResponse(
            status_code=504,
            content={"error": "timeout", "message": "El servicio tardó demasiado en responder"},
        )

    # Filtrar headers de respuesta que no deben propagarse. Set-Cookie puede venir
    # varias veces (por ejemplo, al borrar la cookie de sesión): se copian todas.
    response_headers = {
        k: v for k, v in response.headers.items()
        if k.lower() not in {"transfer-encoding", "connection", "set-cookie", "content-length"}
    }

    if streaming_download:
        return StreamingResponse(
            response.aiter_bytes(),
            status_code=response.status_code,
            headers=response_headers,
            media_type=response.headers.get("content-type"),
            background=BackgroundTask(response.aclose),
        )

    proxied = Response(
        content=response.content,
        status_code=response.status_code,
        headers=response_headers,
        media_type=response.headers.get("content-type"),
    )
    for cookie in response.headers.get_list("set-cookie"):
        proxied.headers.append("set-cookie", cookie)
    return proxied
