"""Auth regressions using the current SCRUM-16 creation contract."""
import pytest

from auth.domain.exceptions import (
    EmailAlreadyRegisteredError,
)
from auth.domain.models.user import UserRole, UserStatus
from auth.domain.services.auth_service import AuthService


async def researcher(service, email="user@x.com", username="usuario"):
    return await service.register(email, "  Usuario Nuevo  ", "MiP@ssw0rd!", username=username, role=UserRole.INVESTIGADOR, policy_accepted=True)


@pytest.mark.asyncio
async def test_researcher_is_pending_with_selected_role(in_memory_repo, fake_hasher):
    user = await researcher(AuthService(in_memory_repo, fake_hasher))
    assert user.status == UserStatus.PENDIENTE_APROBACION
    assert user.role == UserRole.INVESTIGADOR
    assert user.full_name == "Usuario Nuevo"
    assert user.password_hash != "MiP@ssw0rd!"
    assert in_memory_repo.count == 1


@pytest.mark.asyncio
async def test_normalizes_email(in_memory_repo, fake_hasher):
    user = await researcher(AuthService(in_memory_repo, fake_hasher), email="MiCorreo@Example.COM")
    assert user.email == "micorreo@example.com"


@pytest.mark.asyncio
@pytest.mark.parametrize("email", ["user@x.com", "USER@x.com"])
async def test_duplicate_email(in_memory_repo, fake_hasher, email):
    service = AuthService(in_memory_repo, fake_hasher)
    await researcher(service)
    with pytest.raises(EmailAlreadyRegisteredError):
        await researcher(service, email=email, username="another")
