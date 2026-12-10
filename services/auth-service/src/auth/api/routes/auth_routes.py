"""
Endpoints HTTP del auth-service.

Capa delgada: recibe DTO, delega al servicio, retorna respuesta.
"""
from fastapi import APIRouter, Depends, Query, Response, status

from auth.api.dependencies import get_auth_service
from auth.api.dtos.register_dto import RegisterRequest, RegisterResponse
from auth.domain.models.user import UserRole
from auth.domain.services.auth_service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.get("/usernames/availability")
async def username_availability(
    response: Response,
    username: str = Query(min_length=4, max_length=20, pattern=r"^[A-Za-z0-9._]+$"),
    auth_service: AuthService = Depends(get_auth_service),
) -> dict[str, str | bool]:
    """Public binary advisory check, never a reservation or user lookup API."""
    response.headers["Cache-Control"] = "no-store"
    canonical = username.lower()
    return {"username": canonical, "available": await auth_service.check_username_availability(canonical)}


@router.get("/health", summary="Estado del auth-service")
async def health() -> dict[str, str]:
    """Endpoint de salud del servicio."""
    return {
        "status": "ok",
        "service": "auth-service",
        "version": "0.1.0",
    }


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar nueva cuenta de usuario",
    description=(
        "Agricultor y Supervisor quedan activos; Investigador requiere aprobación. "
        "Registra el consentimiento de la política versión 1.0."
    ),
    responses={
        409: {"description": "Email ya registrado"},
        422: {"description": "Datos de entrada inválidos"},
    },
)
async def register(
    payload: RegisterRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> RegisterResponse:
    """Registro de usuario (HU-01)."""
    user = await auth_service.register(
        email=payload.email,
        full_name=payload.full_name,
        plain_password=payload.password,
        username=payload.username,
        role=UserRole(payload.role),
        policy_accepted=payload.policy_accepted,
    )
    return RegisterResponse(
        id=user.id,
        username=payload.username,
        role=payload.role,
        email=user.email,
        full_name=user.full_name,
        status=user.status.value,
        created_at=user.created_at,
        message=(
            "Su cuenta fue registrada y está pendiente de aprobación. Le avisaremos por correo cuando un administrador la apruebe."
            if user.role == UserRole.INVESTIGADOR else
            "Su cuenta ha sido registrada correctamente. Puede iniciar sesión."
        ),
    )
