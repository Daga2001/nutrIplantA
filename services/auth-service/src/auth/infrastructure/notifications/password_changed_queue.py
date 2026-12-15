"""Encola «Su contraseña fue cambiada» (C-02 / C-W02) en la misma transacción del cambio (HU_NTP_03 T3)."""
from datetime import datetime
from uuid import UUID

import procrastinate
import psycopg
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from auth.domain.repositories.i_recovery import IPasswordChangedQueue

TASK = "diagnostico.notifications.password_changed"


class ProcrastinatePasswordChangedQueue(IPasswordChangedQueue):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._app = procrastinate.App(connector=procrastinate.PsycopgConnector())

    async def enqueue(self, user_id: UUID, changed_at: datetime) -> None:
        # La cola solo lleva el id y la hora: el worker lee el nombre y el correo de la base.
        await self._session.execute(text("SET LOCAL search_path = procrastinate, pg_catalog"))
        connection = await self._session.connection()
        raw = await connection.get_raw_connection()
        driver = raw.driver_connection
        if not isinstance(driver, psycopg.AsyncConnection):
            raise RuntimeError("Atomic notification enqueue requires the configured Psycopg async driver")
        await self._app.configure_task(name=TASK, queue="notifications", connection=driver).defer_async(
            user_id=str(user_id), changed_at=changed_at.isoformat(),
        )


class InMemoryPasswordChangedQueue(IPasswordChangedQueue):
    def __init__(self) -> None:
        self.jobs: list[tuple[UUID, datetime]] = []

    async def enqueue(self, user_id: UUID, changed_at: datetime) -> None:
        self.jobs.append((user_id, changed_at))
