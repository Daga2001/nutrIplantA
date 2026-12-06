"""Read-only worker adapter; no auth models or password columns imported."""

from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from diagnostico.domain.providers.i_registration_notification_data import NotificationUser
from diagnostico.domain.providers.notification_failures import TransientNotificationError


class PostgresRegistrationNotificationData:
    def __init__(self, conninfo: str) -> None:
        self._conninfo = conninfo

    async def read_user(self, identifier: UUID) -> NotificationUser | None:
        try:
            async with await psycopg.AsyncConnection.connect(
                self._conninfo, row_factory=dict_row
            ) as connection:
                await connection.execute("SET TRANSACTION READ ONLY")
                cursor = await connection.execute(
                    "SELECT id, full_name, email, role, status, created_at FROM auth.users WHERE id = %s",
                    (identifier,),
                )
                row = await cursor.fetchone()
                return NotificationUser(**row) if row else None
        except psycopg.OperationalError as exc:
            raise TransientNotificationError() from exc
