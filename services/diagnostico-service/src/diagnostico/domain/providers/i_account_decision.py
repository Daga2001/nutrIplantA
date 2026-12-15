"""HU_NTP_42: datos y envío del correo de cuenta aprobada (C-W03) o rechazada (C-W04)."""
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class AccountDecisionNotice:
    decision_id: int
    user_id: UUID
    full_name: str
    email: str | None
    decision: str
    reason: str | None
    decided_at: datetime

    @property
    def first_name(self) -> str:
        return self.full_name.strip().split(" ")[0] if self.full_name else ""


class IAccountDecisionData(Protocol):
    async def read_decision(self, decision_id: int) -> AccountDecisionNotice | None: ...


class IAccountDecisionProvider(Protocol):
    async def account_decision(self, notice: AccountDecisionNotice) -> None: ...
