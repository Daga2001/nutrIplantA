from uuid import uuid4

import pytest

from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.services.auth_service import AuthService


@pytest.mark.asyncio
async def test_only_eligible_admins_receive_uuid_only_researcher_intents(
    in_memory_repo, fake_hasher
):
    eligible = []
    for role, status, email in [
        (UserRole.ADMIN, UserStatus.APROBADO, "a@example.test"),
        (UserRole.ADMIN, UserStatus.APROBADO, "b@example.test"),
        (UserRole.ADMIN, UserStatus.APROBADO, None),
        (UserRole.ADMIN, UserStatus.PENDIENTE_APROBACION, "pending@example.test"),
        (UserRole.AGRICULTOR, UserStatus.APROBADO, "farmer@example.test"),
    ]:
        user = User(
            id=uuid4(),
            email=email,
            full_name="Local admin fixture",
            password_hash="test-only",
            role=role,
            status=status,
        )
        await in_memory_repo.save(user)
        if role == UserRole.ADMIN and status == UserStatus.APROBADO and email:
            eligible.append(user.id)
    jobs = []

    class Queue:
        async def enqueue(self, researcher_id, administrator_id):
            jobs.append((researcher_id, administrator_id))

    service = AuthService(in_memory_repo, fake_hasher, registration_queue=Queue())
    user = await service.register(
        None,
        "Researcher fixture",
        "Uva-Isabella7",
        username="new.researcher",
        role=UserRole.INVESTIGADOR,
        policy_accepted=True,
    )
    assert jobs == [(user.id, administrator_id) for administrator_id in eligible]
    await service.register(
        None,
        "Farmer fixture",
        "Uva-Isabella7",
        username="new.farmer",
        role=UserRole.AGRICULTOR,
        policy_accepted=True,
    )
    assert len(jobs) == 2
