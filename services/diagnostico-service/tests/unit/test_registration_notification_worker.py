"""Worker orchestration unit tests; provider port only, no external sends."""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from procrastinate.jobs import Job

from diagnostico.domain.providers.notification_failures import TransientNotificationError
from diagnostico.domain.services.registration_notification_service import (
    RegistrationNotificationService,
)
from diagnostico.infrastructure.notifications import worker as worker_module


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role,status,email,expected",
    [
        ("ADMIN", "APROBADO", "admin@example.test", 1),
        ("ADMIN", "APROBADO", None, 0),
        ("ADMIN", "APROBADO", "", 0),
        ("ADMIN", "APROBADO", "  ", 0),
        ("ADMIN", "PENDIENTE_APROBACION", "admin@example.test", 0),
        ("AGRICULTOR", "APROBADO", "admin@example.test", 0),
    ],
)
async def test_worker_rechecks_snapshot_recipient_before_provider(role, status, email, expected):
    researcher, admin = uuid4(), uuid4()
    records = {
        researcher: SimpleNamespace(
            id=researcher,
            full_name="Local researcher",
            email=None,
            role="INVESTIGADOR",
            status="PENDIENTE_APROBACION",
            created_at=datetime.now(UTC),
        ),
        admin: SimpleNamespace(
            id=admin,
            full_name="Local administrator",
            email=email,
            role=role,
            status=status,
            created_at=datetime.now(UTC),
        ),
    }

    class Reader:
        async def read_user(self, identifier):
            return records.get(identifier)

    calls = []

    class Provider:
        async def researcher_pending(self, *args, **kwargs):
            calls.append((args, kwargs))

    await RegistrationNotificationService(Reader(), Provider()).deliver(researcher, admin)
    assert len(calls) == expected
    if calls:
        assert calls[0][0][0] == researcher
        assert calls[0][0][4] == admin
        assert calls[0][1]["administrator_name"] == "Local administrator"


@pytest.mark.parametrize("deadline_offset,allowed", [(14, False), (15, False), (16, True)])
def test_retry_never_schedules_at_or_after_exact_deadline(monkeypatch, deadline_offset, allowed):
    now = datetime(2026, 12, 6, tzinfo=UTC)

    class FrozenDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            return now

    monkeypatch.setattr(worker_module, "datetime", FrozenDateTime)
    job = Job(queue="notifications", lock=None, queueing_lock=None, task_name="test", attempts=0)
    failure = TransientNotificationError(deadline=now + timedelta(seconds=deadline_offset))
    decision = worker_module.NotificationRetry().get_retry_decision(exception=failure, job=job)
    assert (decision is not None) is allowed
    if decision:
        assert decision.retry_at == now + timedelta(seconds=15)
        assert decision.retry_at < failure.deadline


@pytest.mark.asyncio
@pytest.mark.parametrize("missing", ["administrator", "researcher"])
async def test_missing_authoritative_user_is_noop_without_provider(missing):
    researcher, admin = uuid4(), uuid4()
    reads, calls = [], []

    class Reader:
        async def read_user(self, identifier):
            reads.append(identifier)
            if identifier == admin and missing != "administrator":
                return SimpleNamespace(role="ADMIN", status="APROBADO", email="admin@example.test")
            return None

    class Provider:
        async def researcher_pending(self, *args, **kwargs):
            calls.append((args, kwargs))

    await RegistrationNotificationService(Reader(), Provider()).deliver(researcher, admin)
    assert calls == []
    assert reads == ([admin] if missing == "administrator" else [admin, researcher])
