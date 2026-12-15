"""Puertos de HU_NTP_42: cuentas pendientes, bloqueo, registro de decisiones y correos."""
from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from auth.domain.models.account_decision import Decision, PendingPage, PendingSort
from auth.domain.models.user import User


class IAccountApprovalRepository(ABC):
    @abstractmethod
    async def list_pending(self, page: int, page_size: int, sort: PendingSort, descending: bool) -> PendingPage: ...

    @abstractmethod
    async def lock_user(self, user_id: UUID) -> User | None:
        """Leer la cuenta bloqueando su fila hasta el fin de la transacción (T2)."""

    @abstractmethod
    async def add_decision(
        self, user_id: UUID, administrator_id: UUID, decision: Decision, reason: str | None, at: datetime
    ) -> int:
        """Insertar en el registro de decisiones, que es de solo inserción (numeral 4.6). Devuelve su id."""


class IAccountDecisionQueue(ABC):
    @abstractmethod
    async def enqueue(self, decision_id: int) -> None:
        """Encolar el correo de la decisión en la misma transacción (T3)."""
