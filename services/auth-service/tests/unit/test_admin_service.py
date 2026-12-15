"""Tests unitarios del AdminService."""
from uuid import uuid4

import pytest

from auth.domain.exceptions import UserNotFoundError
from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.services.admin_service import AdminService
from auth.infrastructure.persistence.in_memory_user_repository import (
    InMemoryUserRepository,
)


@pytest.fixture
def repo() -> InMemoryUserRepository:
    return InMemoryUserRepository()


@pytest.fixture
def service(repo: InMemoryUserRepository) -> AdminService:
    return AdminService(repo)


def _make_user(
    status: UserStatus = UserStatus.PENDIENTE_APROBACION,
    role: UserRole | None = None,
) -> User:
    return User(
        email=f"user_{uuid4().hex[:6]}@test.com",
        full_name="Test User",
        password_hash="hashed",
        status=status,
        role=role,
    )



class TestAdminServiceDesactivar:
    @pytest.mark.asyncio
    async def test_desactiva_usuario_aprobado(
        self, service: AdminService, repo: InMemoryUserRepository
    ) -> None:
        user = _make_user(status=UserStatus.APROBADO, role=UserRole.AGRICULTOR)
        await repo.save(user)

        desactivado = await service.desactivar(user.id)

        assert desactivado.status == UserStatus.DESACTIVADO

    @pytest.mark.asyncio
    async def test_falla_si_usuario_no_existe(self, service: AdminService) -> None:
        with pytest.raises(UserNotFoundError):
            await service.desactivar(uuid4())

    @pytest.mark.asyncio
    async def test_el_superadministrador_no_se_desactiva(
        self, service: AdminService, repo: InMemoryUserRepository
    ) -> None:
        user = _make_user(status=UserStatus.APROBADO, role=UserRole.ADMIN)
        user.is_superadmin = True
        await repo.save(user)
        with pytest.raises(ValueError, match="superadministrador"):
            await service.desactivar(user.id)


class TestAdminServiceListar:
    @pytest.mark.asyncio
    async def test_lista_todos(
        self, service: AdminService, repo: InMemoryUserRepository
    ) -> None:
        await repo.save(_make_user())
        await repo.save(_make_user())
        await repo.save(_make_user())

        todos = await service.listar_todos()

        assert len(todos) == 3
