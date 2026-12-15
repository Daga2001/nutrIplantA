"""Worker de HU_NTP_42: envía siempre el correo de la decisión, salvo que la persona no tenga correo (A2)."""
import logging

from diagnostico.domain.providers.i_account_decision import (
    IAccountDecisionData,
    IAccountDecisionProvider,
)

logger = logging.getLogger(__name__)


class AccountDecisionNotificationService:
    def __init__(self, data: IAccountDecisionData, provider: IAccountDecisionProvider | None) -> None:
        self._data = data
        self._provider = provider

    async def deliver(self, decision_id: int) -> None:
        notice = await self._data.read_decision(decision_id)
        if notice is None or not notice.email or not notice.email.strip():
            logger.info("account_decision_notification_skipped decision=%s", decision_id)
            return
        if self._provider is None:
            # Sin flujos de Novu configurados no se puede enviar: queda en el log para el operador.
            logger.error("account_decision_provider_not_configured decision=%s", decision_id)
            return
        await self._provider.account_decision(notice)
