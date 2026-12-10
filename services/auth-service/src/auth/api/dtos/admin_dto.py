"""DTOs para endpoints de administración de usuarios."""
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from auth.domain.models.user import UserRole, UserStatus


class UserAdminResponse(BaseModel):
    """Respuesta con datos de usuario para admin."""
    id: UUID
    email: str | None
    full_name: str
    status: UserStatus
    role: UserRole | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ReactivarUsuarioRequest(BaseModel):
    """Request para reactivar un usuario."""
    rol: UserRole


class MeResponse(BaseModel):
    """Datos del usuario autenticado (endpoint /me)."""
    id: UUID
    email: str | None
    full_name: str
    status: UserStatus
    role: UserRole | None


class PendingAccountDto(BaseModel):
    id: UUID
    full_name: str
    username: str | None
    email: str | None
    registered_at: datetime


class PendingPageResponse(BaseModel):
    items: list[PendingAccountDto]
    page: int
    page_size: int
    total: int
    pages: int
    message: str | None = None


class RejectRequest(BaseModel):
    """El motivo vacío lo valida el caso de uso con el texto del backlog."""

    reason: str = Field(default="", max_length=2000)


class DecisionResponse(BaseModel):
    message: str
