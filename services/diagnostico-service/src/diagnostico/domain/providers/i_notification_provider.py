"""Notification port selected in DAS ADR-10. No provider types in the domain."""

from typing import Protocol
from uuid import UUID


class INotificationProvider(Protocol):
    async def researcher_pending(
        self,
        researcher_id: UUID,
        full_name: str,
        researcher_email: str | None,
        registered_at: str,
        administrator_id: UUID,
        administrator_email: str | None,
        *,
        administrator_name: str | None = None,
    ) -> None: ...
