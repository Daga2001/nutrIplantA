"""Real PostgreSQL worker + least-privilege read port; local recording provider only."""

import asyncio
import os
from datetime import UTC, datetime
from uuid import uuid4

import procrastinate
import psycopg
import pytest
from psycopg import sql

from diagnostico.infrastructure.notifications.postgres_data import (
    PostgresRegistrationNotificationData,
)
from diagnostico.infrastructure.notifications.worker import TASK_NAME, create_worker

pytestmark = pytest.mark.skipif(
    not os.getenv("NOTIFICATION_TEST_CONNINFO"), reason="Dedicated migrated PostgreSQL required"
)


@pytest.mark.asyncio
async def test_fresh_worker_consumes_durable_job_with_restricted_auth_columns():
    conninfo = os.environ["NOTIFICATION_TEST_CONNINFO"]
    role = "ntp_worker_" + uuid4().hex[:12]
    researcher, administrator = uuid4(), uuid4()
    owner = await psycopg.AsyncConnection.connect(conninfo, autocommit=True)
    try:
        await owner.execute(sql.SQL("CREATE ROLE {} LOGIN").format(sql.Identifier(role)))
        for statement in (
            "GRANT USAGE ON SCHEMA auth, procrastinate TO {}",
            "GRANT SELECT (id, full_name, email, role, status, created_at) ON auth.users TO {}",
            "GRANT SELECT, UPDATE ON procrastinate.procrastinate_jobs TO {}",
            "GRANT SELECT, INSERT ON procrastinate.procrastinate_events TO {}",
            "GRANT SELECT, INSERT, UPDATE, DELETE ON procrastinate.procrastinate_workers TO {}",
            "GRANT USAGE ON ALL SEQUENCES IN SCHEMA procrastinate TO {}",
            "GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA procrastinate TO {}",
        ):
            await owner.execute(sql.SQL(statement).format(sql.Identifier(role)))
        for identifier, user_role, user_status, email in [
            (researcher, "INVESTIGADOR", "PENDIENTE_APROBACION", None),
            (administrator, "ADMIN", "APROBADO", "local-admin@example.test"),
        ]:
            await owner.execute(
                "INSERT INTO auth.users (id,email,full_name,password_hash,role,status,created_at,updated_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    identifier,
                    email,
                    "Local worker fixture",
                    "LOCAL-TEST-NOT-LOGIN",
                    user_role,
                    user_status,
                    datetime.now(UTC),
                    datetime.now(UTC),
                ),
            )
        restricted = psycopg.conninfo.make_conninfo(conninfo, user=role)
        data = PostgresRegistrationNotificationData(restricted)
        record = await data.read_user(researcher)
        assert record.id == researcher
        async with await psycopg.AsyncConnection.connect(restricted, autocommit=True) as connection:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                await connection.execute("SELECT password_hash FROM auth.users")
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                await connection.execute(
                    "UPDATE auth.users SET full_name=%s WHERE id=%s", ("blocked", researcher)
                )
        producer = procrastinate.App(
            connector=procrastinate.PsycopgConnector(
                conninfo=conninfo, kwargs={"options": "-csearch_path=procrastinate,pg_catalog"}
            )
        )
        async with producer.open_async():
            job_id = await producer.configure_task(
                name=TASK_NAME, queue="notifications"
            ).defer_async(researcher_id=str(researcher), administrator_id=str(administrator))
        calls = []

        class Provider:
            async def researcher_pending(self, *args, **kwargs):
                calls.append((args, kwargs))

        # Fresh worker App/pool is independent from the closed producer.
        worker = create_worker(conninfo=restricted, data=data, provider=Provider())
        async with worker.open_async():
            await asyncio.wait_for(
                worker.run_worker_async(
                    queues=["notifications"],
                    wait=False,
                    install_signal_handlers=False,
                    listen_notify=False,
                ),
                timeout=20,
            )
        cursor = await owner.execute(
            "SELECT status FROM procrastinate.procrastinate_jobs WHERE id=%s", (job_id,)
        )
        assert (await cursor.fetchone())[0] == "succeeded"
        assert len(calls) == 1
        assert calls[0][0][0] == researcher and calls[0][0][4] == administrator
        # A second independent worker sees no replay of completed work.
        again = create_worker(conninfo=restricted, data=data, provider=Provider())
        async with again.open_async():
            await asyncio.wait_for(
                again.run_worker_async(
                    queues=["notifications"],
                    wait=False,
                    install_signal_handlers=False,
                    listen_notify=False,
                ),
                timeout=20,
            )
        assert len(calls) == 1
    finally:
        await owner.execute(
            "DELETE FROM auth.users WHERE id IN (%s,%s)", (researcher, administrator)
        )
        for statement in (
            "REVOKE SELECT (id, full_name, email, role, status, created_at) ON auth.users FROM {}",
            "REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA auth, procrastinate FROM {}",
            "REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA procrastinate FROM {}",
            "REVOKE ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA procrastinate FROM {}",
            "REVOKE ALL PRIVILEGES ON SCHEMA auth, procrastinate FROM {}",
        ):
            await owner.execute(sql.SQL(statement).format(sql.Identifier(role)))
        await owner.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))
        await owner.close()
