"""Real PostgreSQL external Psycopg/SQLAlchemy transaction tracer, no provider."""

import os
from uuid import uuid4

import procrastinate
import psycopg
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from auth.domain.models.user import User, UserRole, UserStatus
from auth.infrastructure.persistence.postgres_user_repository import PostgresUserRepository

pytestmark = pytest.mark.skipif(
    not os.getenv("REGISTRATION_TEST_DATABASE_URL"), reason="Requires dedicated migrated PostgreSQL"
)


@pytest.mark.asyncio
@pytest.mark.parametrize("commit", [False, True])
async def test_external_psycopg_connection_shares_actual_user_transaction(commit):
    url = os.environ["REGISTRATION_TEST_DATABASE_URL"].replace(
        "postgresql+asyncpg:", "postgresql+psycopg:"
    )
    engine = create_async_engine(url)
    user = User(
        email=None,
        full_name="Atomic local tracer",
        password_hash="LOCAL-TEST-NOT-LOGIN",
        username=uuid4().hex[:20],
        role=UserRole.INVESTIGADOR,
        status=UserStatus.PENDIENTE_APROBACION,
    )
    app = procrastinate.App(connector=procrastinate.PsycopgConnector())
    job_id = None
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            await PostgresUserRepository(session).save(user)
            await session.execute(text("SET LOCAL search_path = procrastinate, pg_catalog"))
            sqlalchemy_connection = await session.connection()
            raw = await sqlalchemy_connection.get_raw_connection()
            driver = raw.driver_connection
            assert isinstance(driver, psycopg.AsyncConnection)
            txid = (await session.execute(text("SELECT txid_current()"))).scalar_one()
            cursor = await driver.execute("SELECT txid_current()")
            assert (await cursor.fetchone())[0] == txid
            job_id = await app.configure_task(
                name="diagnostico.notifications.researcher_pending_approval",
                queue="notifications",
                connection=driver,
                queueing_lock=f"researcher-pending:{user.id}:{user.id}",
            ).defer_async(researcher_id=str(user.id), administrator_id=str(user.id))
            if commit:
                await session.commit()
            else:
                await session.rollback()
        # A fresh connection simulates process restart; no in-process job state.
        async with engine.connect() as connection:
            found = (
                await connection.execute(
                    text("SELECT count(*) FROM auth.users WHERE id=:id"), {"id": user.id}
                )
            ).scalar_one()
            jobs = (
                await connection.execute(
                    text("SELECT count(*) FROM procrastinate.procrastinate_jobs WHERE id=:id"),
                    {"id": job_id},
                )
            ).scalar_one()
            assert found == jobs == int(commit)
    finally:
        await engine.dispose()
