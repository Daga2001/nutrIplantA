"""Puertos de HU_NTP_03: enlaces guardados, envío del enlace y aviso de contraseña cambiada."""
from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from auth.domain.models.recovery import PasswordReset
from auth.domain.models.user import User


class IPasswordResetRepository(ABC):
    @abstractmethod
    async def add(self, reset: PasswordReset) -> None: ...

    @abstractmethod
    async def find_by_hash(self, token_hash: str) -> PasswordReset | None: ...

    @abstractmethod
    async def latest_created_at(self, user_id: UUID) -> datetime | None: ...

    @abstractmethod
    async def consume(self, reset_id: UUID, now: datetime) -> bool:
        """Marca el enlace como usado solo si nadie lo usó antes; False si llegó tarde."""

    @abstractmethod
    async def close_all(self, user_id: UUID, now: datetime) -> None:
        """Deja sin uso los enlaces pendientes de la persona."""


class IResetLinkSender(ABC):
    @abstractmethod
    async def send_reset_link(self, user: User, link: str, minutes: int) -> None:
        """Pide a diagnostico-service enviar el correo C-01 / C-W01. El enlace no pasa por la cola."""


class IPasswordChangedQueue(ABC):
    @abstractmethod
    async def enqueue(self, user_id: UUID, changed_at: datetime) -> None:
        """Encola C-02 / C-W02 en la misma transacción del cambio (T3)."""
