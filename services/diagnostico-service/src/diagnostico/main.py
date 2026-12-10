"""
nutrI-plantA diagnostico-service — Sprint 9.

Sprint 9: persistencia real en PostgreSQL para todos los repositorios.
"""
import logging
import os
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from diagnostico.api.enlaces import FirmaEnlaces
from diagnostico.api.finca_errors import dataset_error, falla_de, finca_error, validation_error
from diagnostico.api.routes.dataset_routes import get_dataset_service, get_firma
from diagnostico.api.routes.dataset_routes import router as dataset_router
from diagnostico.api.routes.diagnostico_routes import (
    _get_diagnostico_service,
    _get_plan_service,
)
from diagnostico.api.routes.diagnostico_routes import router as diagnostico_router
from diagnostico.api.routes.finca_routes import get_finca_service
from diagnostico.api.routes.finca_routes import router as finca_router
from diagnostico.api.routes.internal_notification_routes import router as internal_router
from diagnostico.config import Settings, get_settings
from diagnostico.domain.exceptions import (
    CultivoNoAutorizadoError,
    CultivoNotFoundError,
    DiagnosticoDomainError,
    DiagnosticoNotFoundError,
    PlantaEnfermaError,
    RecordatorioNotFoundError,
)
from diagnostico.domain.exceptions.dataset import DatasetError
from diagnostico.domain.exceptions.fincas import FincaError
from diagnostico.domain.repositories.i_dataset import IObjectStorage
from diagnostico.domain.services.dataset_service import DatasetService
from diagnostico.domain.services.diagnostico_service import DiagnosticoService
from diagnostico.domain.services.finca_service import FincaService
from diagnostico.domain.services.plan_abono_service import PlanAbonoService
from diagnostico.infrastructure.images.pillow_processor import PillowImageProcessor
from diagnostico.infrastructure.notifications.code_providers import (
    DevOutboxProvider,
    NovuVerificationCodeProvider,
)
from diagnostico.infrastructure.persistence.database import (
    create_engine,
    create_session_factory,
)
from diagnostico.infrastructure.persistence.postgres_dataset_repository import (
    PostgresDatasetRepository,
)
from diagnostico.infrastructure.persistence.postgres_diagnostico_repository import (
    PostgresDiagnosticoRepository,
)
from diagnostico.infrastructure.persistence.postgres_finca_repository import PostgresFincaRepository
from diagnostico.infrastructure.persistence.postgres_plan_abono_repository import (
    PostgresPlanAbonoRepository,
    PostgresRecordatorioRepository,
)
from diagnostico.infrastructure.storage.object_storage import LocalObjectStorage, S3ObjectStorage
from diagnostico.infrastructure.vision.mock_vision_provider import MockVisionProvider

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("diagnostico")

# Estado global inicializado en lifespan
_session_factory: async_sessionmaker[AsyncSession] | None = None
_vision_provider: MockVisionProvider | None = None
_storage: IObjectStorage | None = None
_firma: FirmaEnlaces | None = None
_images = PillowImageProcessor()

def _get_session_factory() -> async_sessionmaker[AsyncSession]:
    if _session_factory is None:
        raise RuntimeError("Session factory no inicializada")
    return _session_factory

def _get_vision_provider() -> MockVisionProvider:
    if _vision_provider is None:
        raise RuntimeError("Vision provider no inicializado")
    return _vision_provider

# ============================================================
# Dependencias de sesión
# ============================================================
async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Generador de sesión con rollback y close garantizados."""
    async with _get_session_factory()() as session:
        try:
            yield session
            # Una petición, una transacción: se confirma solo si todo salió bien.
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

# Singleton a nivel de módulo — evita B008
DB_SESSION = Depends(get_db_session)

async def get_finca_svc(session: AsyncSession = DB_SESSION) -> FincaService:
    return FincaService(PostgresFincaRepository(session))


async def get_dataset_svc(session: AsyncSession = DB_SESSION) -> DatasetService:
    if _storage is None:
        raise RuntimeError("Repositorio de objetos no inicializado")
    return DatasetService(PostgresDatasetRepository(session), _storage, _images)


def get_firma_enlaces() -> FirmaEnlaces:
    if _firma is None:
        raise RuntimeError("Firma de enlaces no inicializada")
    return _firma


def build_storage(settings: Settings) -> IObjectStorage:
    """Garage en producción (ADR-07); una carpeta local solo en desarrollo o pruebas."""
    if settings.storage_backend == "local":
        if settings.app_env not in ("development", "test"):
            raise RuntimeError("STORAGE_BACKEND=local solo se permite en desarrollo o pruebas")
        return LocalObjectStorage(settings.local_storage_dir)
    if not settings.garage_access_key_id or not settings.garage_secret_access_key:
        raise RuntimeError("Faltan GARAGE_ACCESS_KEY_ID y GARAGE_SECRET_ACCESS_KEY")
    return S3ObjectStorage(
        settings.garage_endpoint,
        settings.garage_region,
        settings.garage_access_key_id,
        settings.garage_secret_access_key,
        settings.garage_dataset_bucket,
    )


async def get_diagnostico_svc(
    session: AsyncSession = DB_SESSION,
) -> DiagnosticoService:
    return DiagnosticoService(
        PostgresDiagnosticoRepository(session),
        PostgresFincaRepository(session),
        _get_vision_provider(),
    )

async def get_plan_svc(
    session: AsyncSession = DB_SESSION,
) -> PlanAbonoService:
    return PlanAbonoService(
        PostgresDiagnosticoRepository(session),
        PostgresPlanAbonoRepository(session),
        PostgresRecordatorioRepository(session),
    )

def configure_code_provider(app: FastAPI, settings: Settings) -> None:
    """Elegir quién envía los códigos. El buzón en memoria nunca se usa en producción."""
    app.state.internal_api_token = settings.internal_api_token
    app.state.code_provider = None
    app.state.dev_outbox = None
    if settings.notification_provider == "outbox":
        if settings.app_env not in ("development", "test"):
            raise RuntimeError("NOTIFICATION_PROVIDER=outbox solo se permite en desarrollo o pruebas")
        app.state.dev_outbox = app.state.code_provider = DevOutboxProvider()
    elif settings.notification_provider == "novu":
        app.state.code_provider = NovuVerificationCodeProvider(
            api_key=settings.novu_api_key or "",
            email_workflow_id=settings.novu_verification_code_email_workflow_id or "",
            sms_workflow_id=settings.novu_verification_code_sms_workflow_id,
            reset_link_workflow_id=settings.novu_password_reset_workflow_id,
            base_url=settings.novu_base_url,
        )


# ============================================================
# Lifespan
# ============================================================
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    global _session_factory, _vision_provider, _storage, _firma

    settings = get_settings()
    engine = create_engine(settings.database_url)
    _session_factory = create_session_factory(engine)
    _vision_provider = MockVisionProvider()
    configure_code_provider(app, settings)
    _storage = build_storage(settings)
    _firma = FirmaEnlaces(settings.jwt_secret_key, settings.dataset_link_ttl_seconds)

    logger.info("diagnostico-service iniciando con PostgreSQL...")

    app.dependency_overrides[_get_diagnostico_service] = get_diagnostico_svc
    app.dependency_overrides[get_finca_service] = get_finca_svc
    app.dependency_overrides[get_dataset_service] = get_dataset_svc
    app.dependency_overrides[get_firma] = get_firma_enlaces
    app.dependency_overrides[_get_plan_service] = get_plan_svc

    yield

    await engine.dispose()
    logger.info("diagnostico-service detenido")

# ============================================================
# App
# ============================================================
app = FastAPI(
    title="nutrI-plantA diagnostico-service",
    description="Servicio de diagnóstico nutricional y fitosanitario en vid",
    version="0.3.0",
    docs_url="/api/v1/diagnostico/docs",
    openapi_url="/api/v1/diagnostico/openapi.json",
    lifespan=lifespan,
)

# ============================================================
# Exception handlers
# ============================================================
@app.exception_handler(CultivoNotFoundError)
async def cultivo_not_found(request: Request, exc: CultivoNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"error": "cultivo_not_found", "message": exc.message})

@app.exception_handler(DiagnosticoNotFoundError)
async def diagnostico_not_found(request: Request, exc: DiagnosticoNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"error": "diagnostico_not_found", "message": exc.message})

@app.exception_handler(RecordatorioNotFoundError)
async def recordatorio_not_found(request: Request, exc: RecordatorioNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"error": "recordatorio_not_found", "message": exc.message})

@app.exception_handler(CultivoNoAutorizadoError)
async def no_autorizado(request: Request, exc: CultivoNoAutorizadoError) -> JSONResponse:
    return JSONResponse(status_code=403, content={"error": "forbidden", "message": exc.message})

@app.exception_handler(PlantaEnfermaError)
async def planta_enferma(request: Request, exc: PlantaEnfermaError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"error": "planta_enferma", "message": exc.message})


@app.exception_handler(DiagnosticoDomainError)
async def domain_error(request: Request, exc: DiagnosticoDomainError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"error": "domain_error", "message": exc.message})

app.add_exception_handler(FincaError, finca_error)  # type: ignore[arg-type]
app.add_exception_handler(DatasetError, dataset_error)  # type: ignore[arg-type]


@app.exception_handler(RequestValidationError)
async def request_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
    response = validation_error(request, exc)
    if response is not None:
        return response
    return JSONResponse(status_code=422, content={"error": "validation_error", "message": "Datos inválidos"})


@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception) -> JSONResponse:
    # Solo el tipo: los datos de la petición no van al log.
    logger.error("Error no manejado: %s", type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"error": "internal_error", "message": falla_de(request) or "Error interno. Intente más tarde"},
    )

# ============================================================
# Routers
# ============================================================
app.include_router(diagnostico_router)
app.include_router(internal_router)
app.include_router(finca_router)
app.include_router(dataset_router)

@app.get("/api/v1/diagnostico/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "diagnostico-service", "version": "0.3.0"}
