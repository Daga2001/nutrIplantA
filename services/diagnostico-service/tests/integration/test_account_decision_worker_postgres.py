"""HU_NTP_42: el worker con permisos mínimos lee la decisión y envía el correo una sola vez."""
import asyncio
import os
from datetime import UTC, datetime
from uuid import uuid4

import procrastinate
import psycopg
import pytest
from psycopg import sql

from diagnostico.infrastructure.notifications.postgres_data import (
    PostgresAccountDecisionData,
    PostgresRegistrationNotificationData,
)
from diagnostico.infrastructure.notifications.worker import ACCOUNT_DECISION_TASK, create_worker

pytestmark = pytest.mark.skipif(
    not os.getenv("NOTIFICATION_TEST_CONNINFO"), reason="Dedicated migrated PostgreSQL required"
)


@pytest.mark.asyncio
async def test_worker_envia_el_correo_de_la_decision_con_permisos_minimos():
    conninfo = os.environ["NOTIFICATION_TEST_CONNINFO"]
    role = "ntp_worker_" + uuid4().hex[:12]
    researcher, administrator = uuid4(), uuid4()
    owner = await psycopg.AsyncConnection.connect(conninfo, autocommit=True)
    decision_id = None
    try:
        await owner.execute(sql.SQL("CREATE ROLE {} LOGIN").format(sql.Identifier(role)))
        for statement in (
            "GRANT USAGE ON SCHEMA auth, procrastinate TO {}",
            "GRANT SELECT (id, full_name, email, role, status, created_at) ON auth.users TO {}",
            "GRANT SELECT (id, user_id, decision, reason, decided_at) ON auth.account_decisions TO {}",
            "GRANT SELECT, UPDATE ON procrastinate.procrastinate_jobs TO {}",
            "GRANT SELECT, INSERT ON procrastinate.procrastinate_events TO {}",
            "GRANT SELECT, INSERT, UPDATE, DELETE ON procrastinate.procrastinate_workers TO {}",
            "GRANT USAGE ON ALL SEQUENCES IN SCHEMA procrastinate TO {}",
            "GRANT EXECUTE ON ALL FUNCTIONS IN SCHEMA procrastinate TO {}",
        ):
            await owner.execute(sql.SQL(statement).format(sql.Identifier(role)))
        now = datetime.now(UTC)
        for identifier, user_role, status, email in [
            (researcher, "INVESTIGADOR", "RECHAZADO", "oscar@example.test"),
            (administrator, "ADMIN", "APROBADO", None),
        ]:
            await owner.execute(
                "INSERT INTO auth.users (id,email,full_name,password_hash,role,status,created_at,updated_at) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (identifier, email, "Óscar Lemos", "LOCAL-TEST", user_role, status, now, now),
            )
        cursor = await owner.execute(
            "INSERT INTO auth.account_decisions (user_id, administrator_id, decision, reason, decided_at) "
            "VALUES (%s,%s,'RECHAZADA','No corresponde.',%s) RETURNING id",
            (researcher, administrator, now),
        )
        decision_id = (await cursor.fetchone())[0]
        restricted = psycopg.conninfo.make_conninfo(conninfo, user=role)
        async with await psycopg.AsyncConnection.connect(restricted, autocommit=True) as connection:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                await connection.execute("SELECT administrator_id FROM auth.account_decisions")

        producer = procrastinate.App(connector=procrastinate.PsycopgConnector(
            conninfo=conninfo, kwargs={"options": "-csearch_path=procrastinate,pg_catalog"}))
        async with producer.open_async():
            job_id = await producer.configure_task(
                name=ACCOUNT_DECISION_TASK, queue="notifications"
            ).defer_async(decision_id=decision_id)

        sent = []

        class Provider:
            async def account_decision(self, notice):
                sent.append(notice)

        class Unused:
            async def researcher_pending(self, *args, **kwargs):
                raise AssertionError("no debía llamarse")

        worker = create_worker(
            conninfo=restricted, data=PostgresRegistrationNotificationData(restricted), provider=Unused(),
            decision_data=PostgresAccountDecisionData(restricted), decision_provider=Provider(),
        )
        async with worker.open_async():
            await asyncio.wait_for(worker.run_worker_async(
                queues=["notifications"], wait=False, install_signal_handlers=False, listen_notify=False,
            ), timeout=20)
        status = await (await owner.execute(
            "SELECT status FROM procrastinate.procrastinate_jobs WHERE id=%s", (job_id,))).fetchone()
        assert status[0] == "succeeded"
        assert len(sent) == 1
        assert (sent[0].user_id, sent[0].email, sent[0].decision, sent[0].reason) == (
            researcher, "oscar@example.test", "RECHAZADA", "No corresponde.")
    finally:
        if decision_id is not None:
            await owner.execute("ALTER TABLE auth.account_decisions DISABLE TRIGGER account_decisions_append_only")
            await owner.execute("DELETE FROM auth.account_decisions WHERE id = %s", (decision_id,))
            await owner.execute("ALTER TABLE auth.account_decisions ENABLE TRIGGER account_decisions_append_only")
        await owner.execute("DELETE FROM auth.users WHERE id IN (%s,%s)", (researcher, administrator))
        for statement in (
            "REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA auth, procrastinate FROM {}",
            "REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA procrastinate FROM {}",
            "REVOKE ALL PRIVILEGES ON ALL FUNCTIONS IN SCHEMA procrastinate FROM {}",
            "REVOKE ALL PRIVILEGES ON SCHEMA auth, procrastinate FROM {}",
        ):
            await owner.execute(sql.SQL(statement).format(sql.Identifier(role)))
        await owner.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))
        await owner.close()
