"""
Caso de uso HU_NTP_42: aprobar o rechazar la cuenta de un investigador.

- Solo cuentas con rol Investigador en estado Pendiente de aprobación (4.2).
- Cualquier administrador puede atender cualquier cuenta pendiente (4.1), pero
  el rol se vuelve a consultar en la base (DAS: acciones de administrador).
- La fila se bloquea para que dos administradores no atiendan la misma cuenta (T2).
- Se registra administrador, fecha y hora, decisión y motivo (4.6), y el correo
  se encola en la misma transacción; sin correo no se envía nada (A2).
"""
from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from auth.domain.exceptions.account_exceptions import (
    REASON_MAX,
    AccountAlreadyHandledError,
    NotAnAdministratorError,
    RejectionReasonRequiredError,
)
from auth.domain.models.account_decision import Decision, PendingPage, PendingSort
from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.repositories.i_account_approval import (
    IAccountApprovalRepository,
    IAccountDecisionQueue,
)
from auth.domain.repositories.i_user_repository import IUserRepository

PAGE_SIZE = 10


class AccountApprovalService:
    def __init__(
        self,
        users: IUserRepository,
        approvals: IAccountApprovalRepository,
        queue: IAccountDecisionQueue,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._users = users
        self._approvals = approvals
        self._queue = queue
        self._clock = clock

    async def list_pending(self, page: int = 1, sort: PendingSort = PendingSort.REGISTRADA,
                           descending: bool = False) -> PendingPage:
        return await self._approvals.list_pending(max(1, page), PAGE_SIZE, sort, descending)

    async def approve(self, administrator_id: UUID, user_id: UUID) -> None:
        await self._decide(administrator_id, user_id, Decision.APROBADA, None)

    async def reject(self, administrator_id: UUID, user_id: UUID, reason: str) -> None:
        reason = (reason or "").strip()
        if not reason or len(reason) > REASON_MAX:
            raise RejectionReasonRequiredError()
        await self._decide(administrator_id, user_id, Decision.RECHAZADA, reason)

    async def _decide(self, administrator_id: UUID, user_id: UUID, decision: Decision, reason: str | None) -> None:
        await self._require_administrator(administrator_id)
        user = await self._approvals.lock_user(user_id)
        if user is None or user.role != UserRole.INVESTIGADOR or user.status != UserStatus.PENDIENTE_APROBACION:
            raise AccountAlreadyHandledError()
        now = self._clock()
        user.status = UserStatus.APROBADO if decision == Decision.APROBADA else UserStatus.RECHAZADO
        user.updated_at = now
        await self._users.save(user)
        decision_id = await self._approvals.add_decision(user.id, administrator_id, decision, reason, now)
        if user.email:
            await self._queue.enqueue(decision_id)

    async def _require_administrator(self, administrator_id: UUID) -> User:
        administrator = await self._users.find_by_id(administrator_id)
        if administrator is None or administrator.role != UserRole.ADMIN or not administrator.can_login():
            raise NotAnAdministratorError()
        return administrator
