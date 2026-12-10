"""PostgreSQL para HU_NTP_42: cuentas pendientes paginadas, bloqueo de fila y registro de decisiones."""
from datetime import datetime
from uuid import UUID

from sqlalchemy import func, nulls_last, select
from sqlalchemy.ext.asyncio import AsyncSession

from auth.domain.models.account_decision import Decision, PendingAccount, PendingPage, PendingSort
from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.repositories.i_account_approval import IAccountApprovalRepository
from auth.infrastructure.persistence.account_decision_model import AccountDecisionModel
from auth.infrastructure.persistence.postgres_user_repository import PostgresUserRepository
from auth.infrastructure.persistence.user_model import UserModel

_COLUMNS = {
    PendingSort.NOMBRE: func.lower(UserModel.full_name),
    PendingSort.USUARIO: func.lower(UserModel.username),
    PendingSort.CORREO: func.lower(UserModel.email),
    PendingSort.REGISTRADA: UserModel.created_at,
}


class PostgresAccountApprovalRepository(IAccountApprovalRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_pending(self, page: int, page_size: int, sort: PendingSort, descending: bool) -> PendingPage:
        pending = (
            UserModel.role == UserRole.INVESTIGADOR.value,
            UserModel.status == UserStatus.PENDIENTE_APROBACION.value,
        )
        total = (await self._session.execute(select(func.count()).select_from(UserModel).where(*pending))).scalar_one()
        column = _COLUMNS[sort]
        order = nulls_last(column.desc() if descending else column.asc())
        rows = (
            await self._session.execute(
                select(UserModel)
                .where(*pending)
                .order_by(order, UserModel.created_at.asc(), UserModel.id.asc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        ).scalars().all()
        items = [PendingAccount(r.id, r.full_name, r.username, r.email, r.created_at) for r in rows]
        return PendingPage(items, page, page_size, total)

    async def lock_user(self, user_id: UUID) -> User | None:
        row = (
            await self._session.execute(
                select(UserModel).where(UserModel.id == user_id).with_for_update()
            )
        ).scalar_one_or_none()
        return PostgresUserRepository._to_domain(row) if row else None

    async def add_decision(
        self, user_id: UUID, administrator_id: UUID, decision: Decision, reason: str | None, at: datetime
    ) -> int:
        row = AccountDecisionModel(
            user_id=user_id, administrator_id=administrator_id, decision=decision.value, reason=reason, decided_at=at
        )
        self._session.add(row)
        await self._session.flush()
        return row.id
