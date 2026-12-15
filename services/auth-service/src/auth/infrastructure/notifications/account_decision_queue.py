"""Encola el correo de aprobación o rechazo (C-W03 / C-W04) en la misma transacción de la decisión."""
import procrastinate
import psycopg
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from auth.domain.repositories.i_account_approval import IAccountDecisionQueue

TASK = "diagnostico.notifications.account_decision"


class ProcrastinateAccountDecisionQueue(IAccountDecisionQueue):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._app = procrastinate.App(connector=procrastinate.PsycopgConnector())

    async def enqueue(self, decision_id: int) -> None:
        await self._session.execute(text("SET LOCAL search_path = procrastinate, pg_catalog"))
        connection = await self._session.connection()
        raw = await connection.get_raw_connection()
        driver = raw.driver_connection
        if not isinstance(driver, psycopg.AsyncConnection):
            raise RuntimeError("Atomic notification enqueue requires the configured Psycopg async driver")
        await self._app.configure_task(
            name=TASK, queue="notifications", connection=driver,
            queueing_lock=f"account-decision:{decision_id}",
        ).defer_async(decision_id=decision_id)
