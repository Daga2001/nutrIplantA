"""Real queue execution/restart; HTTP responses below are LOCAL mocks, not Novu."""

import asyncio
import hashlib
import json
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import procrastinate
import psycopg
import pytest

from diagnostico.infrastructure.notifications.novu_provider import NovuNotificationProvider
from diagnostico.infrastructure.notifications.postgres_data import (
    PostgresRegistrationNotificationData,
)
from diagnostico.infrastructure.notifications.worker import TASK_NAME, create_worker

pytestmark = pytest.mark.skipif(
    not os.getenv("NOTIFICATION_TEST_CONNINFO"), reason="Dedicated migrated PostgreSQL required"
)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "scenario,first_status,attempts,terminal",
    [
        ("transient_recovered", 503, 2, "succeeded"),
        ("unchanged_409", 409, 2, "succeeded"),
        ("timeout_recovered", 0, 2, "succeeded"),
        ("network_recovered", 0, 2, "succeeded"),
        ("permanent_retained", 422, 1, "failed"),
        ("permanent_401", 401, 1, "failed"),
        ("transient_exhausted", 429, 5, "failed"),
        ("changed_admin_email", 503, 2, "succeeded"),
        ("changed_admin_name", 503, 2, "succeeded"),
        ("changed_researcher_name", 503, 2, "succeeded"),
        ("changed_researcher_email", 503, 2, "succeeded"),
        ("ineligible_role", 503, 2, "succeeded"),
        ("ineligible_status", 503, 2, "succeeded"),
        ("ineligible_email_null", 503, 2, "succeeded"),
        ("ineligible_email_blank", 503, 2, "succeeded"),
        ("missing_admin", 503, 2, "succeeded"),
        ("missing_researcher", 503, 2, "succeeded"),
        ("ambiguous_accepted_changed_email", 0, 2, "succeeded"),
        ("deadline_elapsed", 503, 1, "failed"),
    ],
)
async def test_real_worker_restart_persists_retry_or_terminal_failure(
    scenario, first_status, attempts, terminal
):
    conninfo = os.environ["NOTIFICATION_TEST_CONNINFO"]
    researcher, administrator = uuid4(), uuid4()
    requests, cached, locally_accepted_versions = [], {}, []
    # Leave room for Procrastinate's LISTEN/NOTIFY prefix (PostgreSQL 63-byte limit).
    queue = f"nt-{researcher.hex}"
    created_at = datetime.now(UTC)
    if scenario == "deadline_elapsed":
        created_at -= timedelta(hours=24)
    owner = await psycopg.AsyncConnection.connect(conninfo, autocommit=True)
    await owner.execute("SET search_path=procrastinate,pg_catalog")
    try:
        for identifier, role, status, email in [
            (researcher, "INVESTIGADOR", "PENDIENTE_APROBACION", None),
            (administrator, "ADMIN", "APROBADO", f"{administrator}@example.test"),
        ]:
            await owner.execute(
                "INSERT INTO auth.users (id,email,full_name,password_hash,role,status,created_at,updated_at) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    identifier,
                    email,
                    "Local retry fixture",
                    "LOCAL-NOT-LOGIN",
                    role,
                    status,
                    created_at,
                    datetime.now(UTC),
                ),
            )
        producer = procrastinate.App(
            connector=procrastinate.PsycopgConnector(
                conninfo=conninfo,
                kwargs={"options": "-csearch_path=procrastinate,pg_catalog"},
            )
        )
        async with producer.open_async():
            job_id = await producer.configure_task(
                name=TASK_NAME, queue=queue
            ).defer_async(
                researcher_id=str(researcher),
                administrator_id=str(administrator),
            )

        cursor = await owner.execute(
            "SELECT args FROM procrastinate.procrastinate_jobs WHERE id=%s", (job_id,)
        )
        assert (await cursor.fetchone())[0] == {
            "researcher_id": str(researcher), "administrator_id": str(administrator)
        }

        def respond(request):
            body = json.loads(request.content)
            if body["payload"]["researcherId"] != str(researcher):
                return httpx.Response(201)
            key = request.headers["Idempotency-Key"]
            if key in cached and cached[key] != request.content:
                return httpx.Response(422)  # Strict LOCAL key/body model, NOT live Novu.
            cached[key] = request.content
            requests.append((key, body, request.content))
            if len(requests) == 1:
                if scenario == "ambiguous_accepted_changed_email":
                    locally_accepted_versions.append(body["to"]["email"])
                    raise httpx.ReadTimeout("local ambiguous response", request=request)
                if scenario == "timeout_recovered":
                    raise httpx.ReadTimeout("local timeout", request=request)
                if scenario == "network_recovered":
                    raise httpx.ConnectError("local unavailable", request=request)
            status = first_status if len(requests) == 1 or scenario == "transient_exhausted" else 201
            if status == 201:
                locally_accepted_versions.append(body["to"]["email"])
            return httpx.Response(status, headers={"Retry-After": "7"})

        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            provider = NovuNotificationProvider(
                client, api_key="LOCAL-MOCK-ONLY", workflow_id="local-workflow"
            )
            for attempt in range(attempts):
                worker = create_worker(
                    conninfo=conninfo,
                    data=PostgresRegistrationNotificationData(conninfo),
                    provider=provider,
                )
                async with worker.open_async():
                    started = datetime.now(UTC)
                    await asyncio.wait_for(
                        worker.run_worker_async(
                            queues=[queue],
                            wait=False,
                            install_signal_handlers=False,
                            listen_notify=False,
                        ),
                        timeout=20,
                    )
                cursor = await owner.execute(
                    "SELECT status,attempts,scheduled_at FROM procrastinate.procrastinate_jobs WHERE id=%s",
                    (job_id,),
                )
                status, recorded_attempts, scheduled_at = await cursor.fetchone()
                assert recorded_attempts == attempt + 1
                if attempt < attempts - 1:
                    assert status == "todo"
                    assert scheduled_at > datetime.now(UTC)
                    assert (scheduled_at - started).total_seconds() >= 7
                    assert scheduled_at < created_at + timedelta(hours=24)
                    # Previous worker/pool is closed. Mutate committed PostgreSQL rows
                    # before constructing the next worker; never cache a body in the job.
                    if attempt == 0:
                        mutations = {
                            "changed_admin_email": ("UPDATE auth.users SET email=%s WHERE id=%s", ("changed@example.test", administrator)),
                            "ambiguous_accepted_changed_email": ("UPDATE auth.users SET email=%s WHERE id=%s", ("changed@example.test", administrator)),
                            "changed_admin_name": ("UPDATE auth.users SET full_name=%s WHERE id=%s", ("Changed admin", administrator)),
                            "changed_researcher_name": ("UPDATE auth.users SET full_name=%s WHERE id=%s", ("Changed researcher", researcher)),
                            "changed_researcher_email": ("UPDATE auth.users SET email=%s WHERE id=%s", ("researcher@example.test", researcher)),
                            "ineligible_role": ("UPDATE auth.users SET role=%s WHERE id=%s", ("AGRICULTOR", administrator)),
                            "ineligible_status": ("UPDATE auth.users SET status=%s WHERE id=%s", ("PENDIENTE_APROBACION", administrator)),
                            "ineligible_email_null": ("UPDATE auth.users SET email=NULL WHERE id=%s", (administrator,)),
                            "ineligible_email_blank": ("UPDATE auth.users SET email=%s WHERE id=%s", ("  ", administrator)),
                            "missing_admin": ("DELETE FROM auth.users WHERE id=%s", (administrator,)),
                            "missing_researcher": ("DELETE FROM auth.users WHERE id=%s", (researcher,)),
                        }
                        if scenario in mutations:
                            sql, parameters = mutations[scenario]
                            await owner.execute(sql, parameters)
                    # Advance ONLY this synthetic job's due time; no wall-clock sleeping,
                    # fake worker, altered production retry policy, or provider network call.
                    await owner.execute(
                        "UPDATE procrastinate.procrastinate_jobs SET scheduled_at=now() WHERE id=%s",
                        (job_id,),
                    )
                else:
                    assert status == terminal
        no_op = scenario.startswith("ineligible_") or scenario.startswith("missing_")
        changed = scenario.startswith("changed_") or scenario == "ambiguous_accepted_changed_email"
        assert len(requests) == (1 if no_op else attempts)
        assert len({key for key, _, _ in requests}) == (2 if changed else 1)
        assert len({raw for _, _, raw in requests}) == (2 if changed else 1)
        assert len({body["transactionId"] for _, body, _ in requests}) == 1
        for key, body, raw in requests:
            assert key == f"rp:v1:{researcher}:{administrator}:{hashlib.sha256(raw).hexdigest()}"
            assert body["transactionId"] == f"researcher-pending:{researcher}:{administrator}"
        if changed:
            expected = {
                "changed_admin_email": ("to", "email", "changed@example.test"),
                "ambiguous_accepted_changed_email": ("to", "email", "changed@example.test"),
                "changed_admin_name": ("payload", "administratorName", "Changed admin"),
                "changed_researcher_name": ("payload", "researcherName", "Changed researcher"),
                "changed_researcher_email": ("payload", "researcherEmail", "researcher@example.test"),
            }
            section, field, value = expected[scenario]
            assert requests[1][1][section][field] == value
        if scenario == "ambiguous_accepted_changed_email":
            assert locally_accepted_versions == [f"{administrator}@example.test", "changed@example.test"]
            # Potentially two processed addresses, NOT actual sends or exactly-once proof.
        cursor = await owner.execute("SELECT count(*) FROM auth.users WHERE id=%s", (researcher,))
        assert (await cursor.fetchone())[0] == (0 if scenario == "missing_researcher" else 1)
        # Delivery failure never reverses committed registration; failed jobs retained above.
    finally:
        await owner.execute(
            "DELETE FROM auth.users WHERE id IN (%s,%s)", (researcher, administrator)
        )
        await owner.close()
