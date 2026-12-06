"""Real PostgreSQL registration tests. Requires dedicated migrated test database."""
import asyncio
import os
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from auth.domain.exceptions import UsernameAlreadyRegisteredError
from auth.domain.models.user import UserRole, UserStatus
from auth.domain.services.auth_service import AuthService
from auth.infrastructure.notifications.procrastinate_queue import ProcrastinateRegistrationQueue
from auth.infrastructure.persistence.postgres_user_repository import PostgresUserRepository
from auth.infrastructure.persistence.registration_transaction import PostgresRegistrationTransaction
from auth.infrastructure.security.argon2_password_hasher import Argon2PasswordHasher

pytestmark = pytest.mark.skipif(
    not os.getenv("REGISTRATION_TEST_DATABASE_URL"), reason="Requires a dedicated migrated PostgreSQL test database"
)


@pytest.mark.asyncio
@pytest.mark.parametrize("role", [UserRole.AGRICULTOR, UserRole.SUPERVISOR, UserRole.INVESTIGADOR])
async def test_registration_roundtrip_postgres(role):
    engine = create_async_engine(os.environ["REGISTRATION_TEST_DATABASE_URL"])
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            repo = PostgresUserRepository(session)
            user = await AuthService(repo, Argon2PasswordHasher(), registration_transaction=PostgresRegistrationTransaction(session), registration_queue=ProcrastinateRegistrationQueue(session)).register(
                email=None, username=uuid4().hex[:20], full_name="Carlos Ramírez",
                plain_password="Uva-Isabella7", role=role, policy_accepted=True,
            )
            session.expunge_all()
            stored = await repo.find_by_id(user.id)
            assert stored.username == user.username
            assert stored.email is None
            assert stored.role == role
            assert stored.status == (UserStatus.PENDIENTE_APROBACION if role == UserRole.INVESTIGADOR else UserStatus.APROBADO)
            assert stored.policy_version == "1.0"
            assert stored.policy_accepted_at == user.policy_accepted_at
            assert stored.password_hash.startswith("$argon2id$")
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_concurrent_username_registration_has_one_winner():
    engine = create_async_engine(os.environ["REGISTRATION_TEST_DATABASE_URL"])
    username = uuid4().hex[:20]
    async def create():
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            return await AuthService(PostgresUserRepository(session), Argon2PasswordHasher(), registration_transaction=PostgresRegistrationTransaction(session), registration_queue=ProcrastinateRegistrationQueue(session)).register(
                email=None, username=username, full_name="Concurrent Test",
                plain_password="Uva-Isabella7", role=UserRole.AGRICULTOR, policy_accepted=True,
            )
    try:
        results = await asyncio.gather(create(), create(), return_exceptions=True)
        assert sum(isinstance(result, UsernameAlreadyRegisteredError) for result in results) == 1
        assert sum(not isinstance(result, BaseException) for result in results) == 1
    finally:
        await engine.dispose()
