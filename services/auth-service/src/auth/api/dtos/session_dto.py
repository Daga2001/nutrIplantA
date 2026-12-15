"""DTOs de sesión: inicio de sesión (HU_NTP_02), segundo paso, renovación y cierre."""
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from auth.domain.models.login import LoginClient, SecondStepMethod
from auth.domain.models.user import UserRole


class LoginRequest(BaseModel):
    """Cuerpo de POST /auth/login. Los campos vacíos los valida el caso de uso con el texto del backlog."""

    identifier: str = Field(default="", max_length=255, examples=["carlos.ramirez"])
    password: str = Field(default="", max_length=1024)
    client: LoginClient
    remember: bool = False


class SessionUserDto(BaseModel):
    id: UUID
    username: str | None
    full_name: str
    role: UserRole
    email: str | None


class AuthenticatedResponse(BaseModel):
    status: Literal["authenticated"] = "authenticated"
    message: str
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(default=900, description="Segundos de vida del access token (15 min)")
    user: SessionUserDto
    # Solo para la app: la web recibe el refresh token en una cookie HttpOnly.
    refresh_token: str | None = None
    refresh_expires_at: datetime | None = None


class SecondStepOptionDto(BaseModel):
    method: SecondStepMethod
    destination: str | None = None


class SecondStepRequiredResponse(BaseModel):
    status: Literal["second_step_required"] = "second_step_required"
    challenge_id: UUID
    methods: list[SecondStepOptionDto]
    default_method: SecondStepMethod
    expires_at: datetime


class SendCodeRequest(BaseModel):
    challenge_id: UUID
    method: SecondStepMethod


class SendCodeResponse(BaseModel):
    message: str
    destination: str | None
    resend_after: int = 30


class VerifyCodeRequest(BaseModel):
    challenge_id: UUID
    method: SecondStepMethod
    code: str = Field(default="", max_length=12)


class RefreshRequest(BaseModel):
    """La app manda el refresh token en el cuerpo; la web lo manda en la cookie."""

    refresh_token: str | None = None


class LogoutResponse(BaseModel):
    message: str = "La sesión ha finalizado correctamente."
