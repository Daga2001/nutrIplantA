from datetime import UTC, datetime, timedelta

from procrastinate.jobs import Job

from diagnostico.domain.providers.notification_failures import (
    PermanentNotificationError,
    TransientNotificationError,
)
from diagnostico.infrastructure.notifications.worker import NotificationRetry


def test_retry_is_bounded_increasing_honors_retry_after_and_retains_permanent_failures():
    retry = NotificationRetry()
    now = datetime.now(UTC)
    failure = TransientNotificationError(retry_after=7, deadline=now + timedelta(hours=1))
    times = []
    for attempt in range(4):
        job = Job(
            queue="notifications", lock=None, queueing_lock=None, task_name="test", attempts=attempt
        )
        decision = retry.get_retry_decision(exception=failure, job=job)
        assert decision is not None
        times.append((decision.retry_at - now).total_seconds())
    assert times == sorted(times)
    assert times[0] >= 7
    assert (
        retry.get_retry_decision(
            exception=failure,
            job=Job(
                queue="notifications", lock=None, queueing_lock=None, task_name="test", attempts=4
            ),
        )
        is None
    )
    assert retry.get_retry_decision(exception=PermanentNotificationError(422), job=job) is None
    assert (
        retry.get_retry_decision(
            exception=TransientNotificationError(
                retry_after=90000, deadline=now + timedelta(hours=24)
            ),
            job=job,
        )
        is None
    )
