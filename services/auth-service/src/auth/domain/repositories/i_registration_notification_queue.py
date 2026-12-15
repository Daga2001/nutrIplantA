"""Registration's durable-notification output port; no queue library in domain."""
from typing import Protocol
from uuid import UUID


class IRegistrationNotificationQueue(Protocol):
    async def enqueue(self, researcher_id: UUID, administrator_id: UUID) -> None: ...
