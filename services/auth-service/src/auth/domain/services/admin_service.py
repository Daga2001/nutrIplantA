"""
Servicio de dominio: gestión administrativa de usuarios.

Sprint 7 — HU-18, HU-19, HU-20.
Solo accesible por usuarios con rol ADMIN.
"""
from uuid import UUID

from auth.domain.exceptions import UserNotFoundError
from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.repositories.i_user_repository import IUserRepository


class AdminService:
    """Caso de uso: aprobación y gestión de usuarios por administradores."""

    def __init__(self, user_repository: IUserRepository) -> None:
        self._repo = user_repository


    async def listar_todos(self) -> list[User]:
        """Listar todos los usuarios del sistema."""
        return await self._repo.find_all()



    async def desactivar(self, user_id: UUID) -> User:
        """
        Desactivar un usuario aprobado.

        Raises:
            UserNotFoundError: si el usuario no existe.
        """
        user = await self._repo.find_by_id(user_id)
        if user is None:
            raise UserNotFoundError(str(user_id))
        if user.is_superadmin:
            # DAS 2.1: el superadministrador no se modifica desde la aplicación.
            raise ValueError("El superadministrador no se puede desactivar desde la aplicación.")

        user.deactivate()
        return await self._repo.save(user)

    async def reactivar(self, user_id: UUID, rol: UserRole) -> User:
        """Reactivar un usuario desactivado asignándole un rol."""
        user = await self._repo.find_by_id(user_id)
        if user is None:
            raise UserNotFoundError(str(user_id))

        if user.status != UserStatus.DESACTIVADO:
            raise ValueError(
                f"Solo se pueden reactivar usuarios desactivados. "
                f"Estado actual: {user.status.value}"
            )

        user.status = UserStatus.APROBADO
        user.role = rol
        return await self._repo.save(user)
