"""Configuración del diagnostico-service."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: str = Field(default="development")
    log_level: str = Field(default="INFO")

    postgres_host: str = Field(default="postgres")
    postgres_port: int = Field(default=5432)
    postgres_user: str = Field(default="nutriplanta")
    postgres_password: str = Field(default="changeme")
    postgres_db: str = Field(default="nutriplanta")

    jwt_secret_key: str = Field(min_length=32)
    jwt_algorithm: str = Field(default="HS256")

    # --- Conexión privada con auth-service (ADR-12) y códigos de verificación ---
    internal_api_token: str | None = Field(default=None, min_length=32)
    # novu (producción) | outbox (solo desarrollo y pruebas automáticas)
    notification_provider: str | None = Field(default=None)
    novu_api_key: str | None = Field(default=None)
    novu_base_url: str = Field(default="https://api.novu.co")
    novu_verification_code_email_workflow_id: str | None = Field(default=None)
    novu_verification_code_sms_workflow_id: str | None = Field(default=None)
    # HU_NTP_03: correo con el enlace para crear una contraseña nueva (C-01 / C-W01).
    novu_password_reset_workflow_id: str | None = Field(default=None)

    # --- Banco de imágenes (HU_NTP_32): Garage por API S3 (ADR-07) ---
    # garage (producción) | local (carpeta, solo desarrollo y pruebas sin Garage)
    storage_backend: str = Field(default="garage")
    garage_endpoint: str = Field(default="http://garage:3900")
    garage_region: str = Field(default="garage")
    garage_access_key_id: str | None = Field(default=None)
    garage_secret_access_key: str | None = Field(default=None)
    garage_dataset_bucket: str = Field(default="dataset")
    local_storage_dir: str = Field(default="/tmp/nutriplanta-dataset")
    # Los enlaces a las fotos vencen (T1); el navegador los pide de nuevo al recargar.
    dataset_link_ttl_seconds: int = Field(default=600, ge=30, le=3600)

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
