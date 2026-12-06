"""Single explicit commit/rollback boundary for user + notification jobs."""
from types import TracebackType

from sqlalchemy.ext.asyncio import AsyncSession


class PostgresRegistrationTransaction:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def __aenter__(self) -> None:
        if not self._session.in_transaction():
            await self._session.begin()

    async def __aexit__(self, exc_type: type[BaseException] | None,
                        exc: BaseException | None, traceback: TracebackType | None) -> None:
        if exc_type is not None:
            await self._session.rollback()
            return
        try:
            await self._session.commit()
        except BaseException:
            await self._session.rollback()
            raise
