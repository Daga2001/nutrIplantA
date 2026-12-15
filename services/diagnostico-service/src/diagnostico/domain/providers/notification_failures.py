"""Provider-neutral failure taxonomy. Messages must not contain recipient data."""

from datetime import datetime


class TransientNotificationError(Exception):
    def __init__(self, *, retry_after: int = 0, deadline: datetime | None = None) -> None:
        super().__init__("Transient registration notification failure")
        self.retry_after = retry_after
        self.deadline = deadline


class PermanentNotificationError(Exception):
    def __init__(self, status_code: int | None = None) -> None:
        super().__init__(f"Permanent registration notification failure (status={status_code})")
        self.status_code = status_code
