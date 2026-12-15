"""Worker de HU_NTP_03 (T3): «Su contraseña fue cambiada» se envía siempre, si la cuenta tiene correo."""
import logging
from datetime import datetime
from uuid import UUID

from diagnostico.domain.providers.i_password_emails import (
    IPasswordChangedProvider,
    PasswordChangedNotice,
)
from diagnostico.domain.providers.i_registration_notification_data import (
    IRegistrationNotificationData,
)

logger = logging.getLogger(__name__)


class PasswordChangedNotificationService:
    def __init__(self, data: IRegistrationNotificationData, provider: IPasswordChangedProvider | None) -> None:
        self._data = data
        self._provider = provider

    async def deliver(self, user_id: UUID, changed_at: datetime) -> None:
        user = await self._data.read_user(user_id)
        if user is None or not user.email or not user.email.strip():
            logger.info("password_changed_notification_skipped user=%s", user_id)
            return
        if self._provider is None:
            logger.error("password_changed_provider_not_configured user=%s", user_id)
            return
        first = user.full_name.strip().split(" ")[0] if user.full_name else ""
        await self._provider.password_changed(
            PasswordChangedNotice(user_id=user.id, first_name=first, email=user.email, changed_at=changed_at)
        )
