"""Narrow read port for registration notifications; never exposes credentials/hashes."""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class NotificationUser:
    id: UUID
    full_name: str
    email: str | None
    role: str | None
    status: str
    created_at: datetime


class IRegistrationNotificationData(Protocol):
    async def read_user(self, identifier: UUID) -> NotificationUser | None: ...
