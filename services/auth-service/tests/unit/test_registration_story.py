"""SCRUM-16 role activation and consent, independent of HTTP/database."""
from datetime import UTC, datetime

import pytest

from auth.domain.models.user import UserRole, UserStatus
from auth.domain.services.auth_service import AuthService


@pytest.mark.asyncio
async def test_farmer_registers_without_email_and_can_login(in_memory_repo, fake_hasher):
    before = datetime.now(UTC)
    user = await AuthService(in_memory_repo, fake_hasher).register(
        email=None, full_name="Carlos Ramírez", plain_password="Uva-Isabella7",
        username="Carlos.R", role=UserRole.AGRICULTOR, policy_accepted=True,
    )
    assert user.username == "Carlos.R"
    assert user.email is None
    assert user.status == UserStatus.APROBADO
    assert user.role == UserRole.AGRICULTOR
    assert user.can_login()
    assert user.policy_version == "1.0"
    assert before <= user.policy_accepted_at <= datetime.now(UTC)
    assert fake_hasher.verify("Uva-Isabella7", user.password_hash)


@pytest.mark.asyncio
async def test_username_is_unique_ignoring_case(in_memory_repo, fake_hasher):
    service = AuthService(in_memory_repo, fake_hasher)
    payload = {"email": None, "full_name": "Carlos Ramírez", "plain_password": "Uva-Isabella7",
               "role": UserRole.AGRICULTOR, "policy_accepted": True}
    await service.register(username="Carlos", **payload)
    with pytest.raises(Exception, match="Ese nombre de usuario ya lo tiene otra persona"):
        await service.register(username="carlos", **payload)
    assert in_memory_repo.count == 1
