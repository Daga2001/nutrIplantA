"""Diagnostico-owned Procrastinate notifications worker, independent of the HTTP API."""

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

import procrastinate
from procrastinate.jobs import Job
from procrastinate.retry import BaseRetryStrategy, RetryDecision

from diagnostico.domain.providers.i_account_decision import (
    IAccountDecisionData,
    IAccountDecisionProvider,
)
from diagnostico.domain.providers.i_notification_provider import INotificationProvider
from diagnostico.domain.providers.i_password_emails import IPasswordChangedProvider
from diagnostico.domain.providers.i_registration_notification_data import (
    IRegistrationNotificationData,
)
from diagnostico.domain.providers.notification_failures import TransientNotificationError
from diagnostico.domain.services.account_decision_notification_service import (
    AccountDecisionNotificationService,
)
from diagnostico.domain.services.password_changed_notification_service import (
    PasswordChangedNotificationService,
)
from diagnostico.domain.services.registration_notification_service import (
    RegistrationNotificationService,
)

logger = logging.getLogger(__name__)
TASK_NAME = "diagnostico.notifications.researcher_pending_approval"
ACCOUNT_DECISION_TASK = "diagnostico.notifications.account_decision"
PASSWORD_CHANGED_TASK = "diagnostico.notifications.password_changed"


class NotificationRetry(BaseRetryStrategy):
    def get_retry_decision(self, *, exception: BaseException, job: Job) -> RetryDecision | None:
        if not isinstance(exception, TransientNotificationError) or job.attempts >= 4:
            logger.error(
                "registration_notification_failed job=%s attempts=%s kind=%s",
                job.id,
                job.attempts,
                type(exception).__name__,
            )
            return None
        delay = max((15, 60, 300, 1800)[job.attempts], exception.retry_after)
        retry_at = datetime.now(UTC) + timedelta(seconds=delay)
        if delay >= 86400 or (exception.deadline is not None and retry_at >= exception.deadline):
            logger.error("registration_notification_retry_window_exhausted job=%s", job.id)
            return None
        return RetryDecision(retry_at=retry_at)


def create_worker(
    *,
    conninfo: str,
    data: IRegistrationNotificationData,
    provider: INotificationProvider,
    decision_data: IAccountDecisionData | None = None,
    decision_provider: IAccountDecisionProvider | None = None,
    password_changed_provider: IPasswordChangedProvider | None = None,
) -> procrastinate.App:
    app = procrastinate.App(
        connector=procrastinate.PsycopgConnector(
            conninfo=conninfo,
            kwargs={"options": "-csearch_path=procrastinate,pg_catalog"},
        )
    )
    service = RegistrationNotificationService(data, provider)

    @app.task(name=TASK_NAME, queue="notifications", retry=NotificationRetry())
    async def researcher_pending_approval(researcher_id: str, administrator_id: str) -> None:
        await service.deliver(UUID(researcher_id), UUID(administrator_id))

    changed = PasswordChangedNotificationService(data, password_changed_provider)

    @app.task(name=PASSWORD_CHANGED_TASK, queue="notifications", retry=NotificationRetry())
    async def password_changed(user_id: str, changed_at: str) -> None:
        await changed.deliver(UUID(user_id), datetime.fromisoformat(changed_at))

    if decision_data is not None:
        decisions = AccountDecisionNotificationService(decision_data, decision_provider)

        @app.task(name=ACCOUNT_DECISION_TASK, queue="notifications", retry=NotificationRetry())
        async def account_decision(decision_id: int) -> None:
            await decisions.deliver(decision_id)

    return app
