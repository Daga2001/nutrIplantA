"""
Data Transfer Objects (DTOs) para el endpoint de registro.

Validación con Pydantic v2. Los mensajes de error de campo son
internos; el endpoint los traduce a mensajes en español para el usuario.
"""
import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

# De 8 a 64 caracteres: mayúscula, minúscula, número y carácter especial.
_PASSWORD_PATTERN = re.compile(r"^(?=.*[a-z])(?=.*[A-Z])(?=.*[0-9])(?=.*[^\w\s]|.*_).{8,64}$")


class RegisterRequest(BaseModel):
    """Cuerpo de la petición POST /auth/register."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    username: str = Field(min_length=4, max_length=20, pattern=r"^[A-Za-z0-9._]+$")
    email: EmailStr | None = Field(default=None, max_length=100)
    role: Literal["AGRICULTOR", "SUPERVISOR", "INVESTIGADOR"]
    policy_accepted: Literal[True]
    confirm_password: str = Field(max_length=64)
    full_name: str = Field(
        ...,
        min_length=3,
        max_length=100,
        description="Nombre completo del usuario",
        examples=["Manuel Pastrana"],
    )
    password: str = Field(
        ...,
        min_length=8,
        max_length=64,
        description="De 8 a 64 caracteres con mayúscula, minúscula, número y carácter especial",
    )

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        if not _PASSWORD_PATTERN.match(v):
            raise ValueError(
                "La contraseña no cumple los requisitos mínimos de seguridad."
            )
        return v

    @field_validator("email", mode="before")
    @classmethod
    def optional_email(cls, v: object) -> object:
        return None if v == "" else v

    @model_validator(mode="after")
    def passwords_match(self) -> "RegisterRequest":
        if self.password != self.confirm_password:
            raise ValueError("Las contraseñas no coinciden.")
        return self

    @field_validator("full_name", mode="before")
    @classmethod
    def strip_full_name(cls, v: object) -> str:
        if not isinstance(v, str):
            raise ValueError("Escriba su nombre completo, entre 3 y 100 caracteres.")
        stripped = v.strip()
        if not stripped:
            raise ValueError("El nombre no puede estar vacío")
        return stripped


class RegisterResponse(BaseModel):
    """Respuesta del POST /auth/register."""

    id: UUID
    username: str
    role: str
    email: EmailStr | None
    full_name: str
    status: str
    created_at: datetime
    message: str = Field(
        default="Su cuenta ha sido registrada correctamente. Puede iniciar sesión.",
        description="Mensaje en español para mostrar al usuario",
    )
