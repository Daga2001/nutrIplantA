"""Pure worker use case: reload only the snapshotted recipient, never discover new admins."""

import logging
from datetime import timedelta
from uuid import UUID

from diagnostico.domain.providers.i_notification_provider import INotificationProvider
from diagnostico.domain.providers.i_registration_notification_data import (
    IRegistrationNotificationData,
)
from diagnostico.domain.providers.notification_failures import TransientNotificationError


class RegistrationNotificationService:
    def __init__(
        self, data: IRegistrationNotificationData, provider: INotificationProvider
    ) -> None:
        self._data = data
        self._provider = provider

    async def deliver(self, researcher_id: UUID, administrator_id: UUID) -> None:
        administrator = await self._data.read_user(administrator_id)
        if (
            administrator is None
            or administrator.role != "ADMIN"
            or administrator.status != "APROBADO"
            or not administrator.email
            or not administrator.email.strip()
        ):
            logging.getLogger(__name__).info("registration_notification_recipient_ineligible")
            return
        researcher = await self._data.read_user(researcher_id)
        if researcher is None:
            logging.getLogger(__name__).warning("registration_notification_researcher_missing")
            return
        try:
            await self._provider.researcher_pending(
                researcher.id,
                researcher.full_name,
                researcher.email,
                researcher.created_at.isoformat(),
                administrator.id,
                administrator.email,
                administrator_name=administrator.full_name,
            )
        except TransientNotificationError as exc:
            exc.deadline = researcher.created_at + timedelta(hours=24)
            raise
