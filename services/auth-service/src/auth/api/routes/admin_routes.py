"""
Endpoints de administración de usuarios y /me.
Sprint 7 — HU-18, HU-19, HU-20.
Sprint 8 — HU-15 (/me).
"""
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from auth.api.dependencies import (
    get_account_approval_service,
    get_admin_service,
    get_current_claims,
    get_user_repository,
    require_admin,
)
from auth.api.dtos.admin_dto import (
    DecisionResponse,
    MeResponse,
    PendingAccountDto,
    PendingPageResponse,
    ReactivarUsuarioRequest,
    RejectRequest,
    UserAdminResponse,
)
from auth.domain.exceptions.account_exceptions import MSG_APPROVED, MSG_EMPTY, MSG_REJECTED
from auth.domain.models.account_decision import PendingSort
from auth.domain.models.user import User
from auth.domain.services.account_approval_service import AccountApprovalService
from auth.domain.services.admin_service import AdminService
from auth.infrastructure.persistence.postgres_user_repository import (
    PostgresUserRepository,
)

router = APIRouter(tags=["admin"])


def _user_to_response(user: User) -> UserAdminResponse:
    return UserAdminResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        status=user.status,
        role=user.role,
        created_at=user.created_at,
    )


# ============================================================
# /me — Sprint 8
# ============================================================
@router.get(
    "/api/v1/auth/me",
    response_model=MeResponse,
    summary="Datos del usuario autenticado (HU-15)",
)
async def me(
    claims: dict[str, object] = Depends(get_current_claims),
    user_repo: PostgresUserRepository = Depends(get_user_repository),
) -> MeResponse:
    """Retornar datos del usuario autenticado extraídos del JWT."""
    user_id = UUID(str(claims["sub"]))
    user = await user_repo.find_by_id(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    return MeResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        status=user.status,
        role=user.role,
    )


# ============================================================
# Admin — Sprint 7
# ============================================================
@router.get(
    "/api/v1/admin/users",
    response_model=list[UserAdminResponse],
    summary="Listar todos los usuarios (HU-18)",
)
async def listar_usuarios(
    _: dict[str, object] = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
) -> list[UserAdminResponse]:
    """Listar todos los usuarios del sistema. Solo ADMIN."""
    users = await service.listar_todos()
    return [_user_to_response(u) for u in users]





@router.post(
    "/api/v1/admin/users/{user_id}/desactivar",
    response_model=UserAdminResponse,
    summary="Desactivar usuario (HU-20)",
)
async def desactivar_usuario(
    user_id: UUID,
    _: dict[str, object] = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
) -> UserAdminResponse:
    """Desactivar un usuario aprobado."""
    user = await service.desactivar(user_id)
    return _user_to_response(user)


@router.post(
    "/api/v1/admin/users/{user_id}/reactivar",
    response_model=UserAdminResponse,
    summary="Reactivar usuario",
)
async def reactivar_usuario(
    user_id: UUID,
    payload: ReactivarUsuarioRequest,
    _: dict[str, object] = Depends(require_admin),
    service: AdminService = Depends(get_admin_service),
) -> UserAdminResponse:
    """Reactivar un usuario desactivado."""
    user = await service.reactivar(user_id, payload.rol)
    return _user_to_response(user)



# ============================================================
# HU_NTP_42 — Cuentas por aprobar (W-16 y W-16b)
# ============================================================
@router.get(
    "/api/v1/admin/accounts/pending",
    response_model=PendingPageResponse,
    summary="Cuentas de investigador pendientes de aprobación (HU_NTP_42)",
)
async def pending_accounts(
    page: int = Query(default=1, ge=1),
    sort: PendingSort = Query(default=PendingSort.REGISTRADA),
    direction: Literal["asc", "desc"] = Query(default="asc"),
    _: dict[str, object] = Depends(require_admin),
    service: AccountApprovalService = Depends(get_account_approval_service),
) -> PendingPageResponse:
    result = await service.list_pending(page, sort, direction == "desc")
    return PendingPageResponse(
        items=[PendingAccountDto(**item.__dict__) for item in result.items],
        page=result.page,
        page_size=result.page_size,
        total=result.total,
        pages=result.pages,
        message=MSG_EMPTY if result.total == 0 else None,
    )


@router.post(
    "/api/v1/admin/accounts/{user_id}/approve",
    response_model=DecisionResponse,
    summary="Aprobar la cuenta de un investigador (HU_NTP_42)",
    responses={409: {"description": "La cuenta ya fue atendida."}},
)
async def approve_account(
    user_id: UUID,
    claims: dict[str, object] = Depends(require_admin),
    service: AccountApprovalService = Depends(get_account_approval_service),
) -> DecisionResponse:
    await service.approve(UUID(str(claims["sub"])), user_id)
    return DecisionResponse(message=MSG_APPROVED)


@router.post(
    "/api/v1/admin/accounts/{user_id}/reject",
    response_model=DecisionResponse,
    summary="Rechazar la cuenta de un investigador con un motivo (HU_NTP_42)",
    responses={409: {"description": "La cuenta ya fue atendida."}, 422: {"description": "Falta el motivo."}},
)
async def reject_account(
    user_id: UUID,
    payload: RejectRequest,
    claims: dict[str, object] = Depends(require_admin),
    service: AccountApprovalService = Depends(get_account_approval_service),
) -> DecisionResponse:
    await service.reject(UUID(str(claims["sub"])), user_id, payload.reason)
    return DecisionResponse(message=MSG_REJECTED)
