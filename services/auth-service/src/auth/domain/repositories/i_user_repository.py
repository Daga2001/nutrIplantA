"""
Interfaz del repositorio de usuarios.

Actualizada en Sprint 7 con métodos para gestión admin.
"""
from abc import ABC, abstractmethod
from uuid import UUID

from auth.domain.models.user import User, UserStatus


class IUserRepository(ABC):
    """Contrato para persistencia de usuarios."""

    @abstractmethod
    async def save(self, user: User) -> User: ...

    @abstractmethod
    async def find_by_email(self, email: str) -> User | None: ...

    @abstractmethod
    async def find_by_id(self, user_id: UUID) -> User | None: ...

    async def find_by_id_for_update(self, user_id: UUID) -> User | None:
        """Como find_by_id, pero bloquea la fila hasta el final de la transacción (cambios que no deben cruzarse)."""
        return await self.find_by_id(user_id)

    @abstractmethod
    async def find_by_username(self, username: str) -> User | None: ...

    @abstractmethod
    async def email_exists(self, email: str) -> bool: ...

    @abstractmethod
    async def username_exists(self, username: str) -> bool: ...

    @abstractmethod
    async def eligible_administrator_ids(self) -> list[UUID]: ...

    # Métodos Sprint 7
    @abstractmethod
    async def find_by_status(self, status: UserStatus) -> list[User]: ...

    @abstractmethod
    async def find_all(self) -> list[User]: ...
