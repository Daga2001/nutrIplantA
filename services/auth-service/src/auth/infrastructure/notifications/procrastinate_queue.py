"""Transaction-neutral producer: use only the registration session's Psycopg connection."""
from uuid import UUID

import procrastinate
import psycopg
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


class ProcrastinateRegistrationQueue:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._app = procrastinate.App(connector=procrastinate.PsycopgConnector())

    async def enqueue(self, researcher_id: UUID, administrator_id: UUID) -> None:
        await self._session.execute(text('SET LOCAL search_path = procrastinate, pg_catalog'))
        connection = await self._session.connection()
        raw = await connection.get_raw_connection()
        driver = raw.driver_connection
        if not isinstance(driver, psycopg.AsyncConnection):
            raise RuntimeError('Atomic notification enqueue requires the configured Psycopg async driver')
        await self._app.configure_task(
            name='diagnostico.notifications.researcher_pending_approval',
            queue='notifications', connection=driver,
            queueing_lock=f'researcher-pending:{researcher_id}:{administrator_id}',
        ).defer_async(researcher_id=str(researcher_id), administrator_id=str(administrator_id))
