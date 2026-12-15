"""Application-level real PostgreSQL atomic producer tests, never provider calls."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.services.auth_service import AuthService
from auth.infrastructure.notifications.procrastinate_queue import ProcrastinateRegistrationQueue
from auth.infrastructure.persistence.postgres_user_repository import PostgresUserRepository
from auth.infrastructure.persistence.registration_transaction import PostgresRegistrationTransaction
from auth.infrastructure.security.argon2_password_hasher import Argon2PasswordHasher

pytestmark = pytest.mark.skipif(
    not os.getenv("REGISTRATION_TEST_DATABASE_URL"), reason="Dedicated PostgreSQL required"
)


@pytest.mark.asyncio
@pytest.mark.parametrize("fail", [False, True])
async def test_registration_and_per_admin_jobs_are_atomic(fail):
    engine = create_async_engine(
        os.environ["REGISTRATION_TEST_DATABASE_URL"].replace(
            "postgresql+asyncpg:", "postgresql+psycopg:"
        )
    )
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    administrators = []
    for i in range(3):
        administrators.append(
            User(
                full_name="Local notification admin",
                email=f"{uuid4().hex}@example.test" if i < 2 else None,
                password_hash="LOCAL-TEST",
                role=UserRole.ADMIN,
                status=UserStatus.APROBADO,
            )
        )
    username = uuid4().hex[:20]
    try:
        async with sessions() as session:
            repo = PostgresUserRepository(session)
            for administrator in administrators:
                await repo.save(administrator)
            await session.commit()
        async with sessions() as session:

            class FailingQueue(ProcrastinateRegistrationQueue):
                async def enqueue(self, researcher_id, administrator_id):
                    await super().enqueue(researcher_id, administrator_id)
                    raise RuntimeError("injected local enqueue failure")

            service = AuthService(
                PostgresUserRepository(session),
                Argon2PasswordHasher(),
                registration_queue=(
                    FailingQueue(session) if fail else ProcrastinateRegistrationQueue(session)
                ),
                registration_transaction=PostgresRegistrationTransaction(session),
            )
            if fail:
                with pytest.raises(RuntimeError, match="injected local enqueue failure"):
                    await service.register(
                        None,
                        "Atomic researcher",
                        "Uva-Isabella7",
                        username=username,
                        role=UserRole.INVESTIGADOR,
                        policy_accepted=True,
                    )
            else:
                user = await service.register(
                    None,
                    "Atomic researcher",
                    "Uva-Isabella7",
                    username=username,
                    role=UserRole.INVESTIGADOR,
                    policy_accepted=True,
                )
        # New session sees only committed data, just as a restarted worker does.
        async with sessions() as session:
            stored = (
                await session.execute(
                    text("SELECT id FROM auth.users WHERE username=:username"),
                    {"username": username},
                )
            ).scalar_one_or_none()
            assert (stored is None) == fail
            if stored:
                jobs = (
                    (
                        await session.execute(
                            text(
                                "SELECT args FROM procrastinate.procrastinate_jobs WHERE args->>'researcher_id'=:id"
                            ),
                            {"id": str(user.id)},
                        )
                    )
                    .scalars()
                    .all()
                )
                assert {j["administrator_id"] for j in jobs} == {
                    str(a.id) for a in administrators[:2]
                }
                assert all(set(j) == {"researcher_id", "administrator_id"} for j in jobs)
                assert len(jobs) == 2
    finally:
        async with sessions() as session:
            for administrator in administrators:
                await session.execute(
                    text("DELETE FROM auth.users WHERE id=:id"), {"id": administrator.id}
                )
            await session.commit()
        await engine.dispose()
