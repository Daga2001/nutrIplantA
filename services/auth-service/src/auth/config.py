"""
Configuración del auth-service vía variables de entorno.

Usa pydantic-settings para validación tipada de la configuración.
"""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración cargada desde variables de entorno."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- App ---
    app_env: str = Field(default="development", description="Entorno: development | staging | production")
    log_level: str = Field(default="INFO")

    # --- Database ---
    postgres_host: str = Field(default="postgres")
    postgres_port: int = Field(default=5432)
    postgres_user: str = Field(default="nutriplanta")
    postgres_password: str = Field(default="changeme")
    postgres_db: str = Field(default="nutriplanta")

    # --- JWT ---
    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = Field(default="HS256")
    jwt_access_token_expire_minutes: int = Field(default=15, ge=1, le=60)
    jwt_refresh_token_expire_days: int = Field(default=7, ge=1, le=30)

    # --- Segundo paso (HU_NTP_02 A2) ---
    # Conexión privada con diagnostico-service, que envía correos y SMS (ADR-12).
    diagnostico_internal_url: str | None = Field(default=None)
    internal_api_token: str | None = Field(default=None, min_length=32)
    # Clave Fernet para cifrar la clave de la app de códigos.
    totp_encryption_key: str | None = Field(default=None)
    # --- Recuperar la contraseña (HU_NTP_03) ---
    # Dirección pública de la web: el enlace del correo abre su página «Crear contraseña nueva».
    public_web_url: str = Field(default="http://localhost:3000")

    @property
    def database_url(self) -> str:
        """URL de conexión async a PostgreSQL."""
        return (
            f"postgresql+psycopg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def database_url_sync(self) -> str:
        """URL de conexión sync (para Alembic, que no soporta async)."""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    """Singleton de configuración (cacheado)."""
    return Settings()  # type: ignore[call-arg]
