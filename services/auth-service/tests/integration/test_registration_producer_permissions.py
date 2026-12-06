"""Real auth UoW using exactly the producer grants shipped for Operations."""

import os
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from auth.domain.models.user import UserRole
from auth.domain.services.auth_service import AuthService
from auth.infrastructure.notifications.procrastinate_queue import ProcrastinateRegistrationQueue
from auth.infrastructure.persistence.postgres_user_repository import PostgresUserRepository
from auth.infrastructure.persistence.registration_transaction import PostgresRegistrationTransaction
from auth.infrastructure.security.argon2_password_hasher import Argon2PasswordHasher

pytestmark = pytest.mark.skipif(
    not os.getenv("REGISTRATION_TEST_DATABASE_URL"), reason="Dedicated migrated PostgreSQL required"
)


@pytest.mark.asyncio
async def test_producer_grants_allow_atomic_defer_but_not_queue_read_or_mutation():
    url = make_url(os.environ["REGISTRATION_TEST_DATABASE_URL"]).set(
        drivername="postgresql+psycopg"
    )
    conninfo = url.set(drivername="postgresql").render_as_string(hide_password=False)
    role = "ntp_producer_" + uuid4().hex[:12]
    administrator = uuid4()
    username = uuid4().hex[:20]
    owner = await psycopg.AsyncConnection.connect(conninfo, autocommit=True)
    engine = create_async_engine(url.set(username=role))
    try:
        await owner.execute(sql.SQL("CREATE ROLE {} LOGIN").format(sql.Identifier(role)))
        await owner.execute(
            sql.SQL("GRANT USAGE ON SCHEMA auth TO {}").format(sql.Identifier(role))
        )
        await owner.execute(
            sql.SQL("GRANT SELECT, INSERT, UPDATE ON auth.users TO {}").format(sql.Identifier(role))
        )
        script = (
            Path(__file__).resolve().parents[3] / "diagnostico-service" / "notifications-grants.sql"
        ).read_text()
        producer_grants, delimiter, _ = script.partition(
            "\n\nGRANT USAGE ON SCHEMA auth, procrastinate"
        )
        assert delimiter, "Expected the reviewed producer/worker grants boundary"
        await owner.execute(
            producer_grants.replace(':"auth_producer_role"', sql.Identifier(role).as_string(owner))
        )
        await owner.execute(
            "INSERT INTO auth.users (id,email,full_name,password_hash,role,status,created_at,updated_at) VALUES (%s,%s,%s,%s,'ADMIN','APROBADO',now(),now())",
            (
                administrator,
                f"{administrator}@example.test",
                "Local admin fixture",
                "LOCAL-NOT-LOGIN",
            ),
        )
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            service = AuthService(
                PostgresUserRepository(session),
                Argon2PasswordHasher(),
                registration_queue=ProcrastinateRegistrationQueue(session),
                registration_transaction=PostgresRegistrationTransaction(session),
            )
            user = await service.register(
                None,
                "Restricted producer",
                "Uva-Isabella7",
                username=username,
                role=UserRole.INVESTIGADOR,
                policy_accepted=True,
            )
        cursor = await owner.execute(
            "SELECT count(*) FROM procrastinate.procrastinate_jobs WHERE args->>'researcher_id'=%s AND args->>'administrator_id'=%s",
            (str(user.id), str(administrator)),
        )
        assert (await cursor.fetchone())[0] == 1
        async with await psycopg.AsyncConnection.connect(
            psycopg.conninfo.make_conninfo(conninfo, user=role), autocommit=True
        ) as restricted:
            for query in (
                "SELECT args FROM procrastinate.procrastinate_jobs",
                "UPDATE procrastinate.procrastinate_jobs SET status='succeeded' WHERE false",
                "DELETE FROM procrastinate.procrastinate_jobs WHERE false",
            ):
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    await restricted.execute(query)
    finally:
        await engine.dispose()
        await owner.execute(
            "DELETE FROM auth.users WHERE id=%s OR username=%s", (administrator, username)
        )
        for statement in (
            "REVOKE SELECT (id) ON procrastinate.procrastinate_jobs FROM {}",
            "REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA auth, procrastinate FROM {}",
            "REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA procrastinate FROM {}",
            "REVOKE ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA procrastinate FROM {}",
            "REVOKE ALL PRIVILEGES ON SCHEMA auth, procrastinate FROM {}",
        ):
            await owner.execute(sql.SQL(statement).format(sql.Identifier(role)))
        await owner.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))
        await owner.close()
