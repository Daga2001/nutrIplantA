"""Read-only worker adapter; no auth models or password columns imported."""

from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from diagnostico.domain.providers.i_account_decision import AccountDecisionNotice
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


class PostgresAccountDecisionData:
    """Lee la decisión y el destinatario. Sin contraseñas ni nombres de usuario."""

    def __init__(self, conninfo: str) -> None:
        self._conninfo = conninfo

    async def read_decision(self, decision_id: int) -> AccountDecisionNotice | None:
        try:
            async with await psycopg.AsyncConnection.connect(
                self._conninfo, row_factory=dict_row
            ) as connection:
                await connection.execute("SET TRANSACTION READ ONLY")
                cursor = await connection.execute(
                    "SELECT d.id AS decision_id, d.user_id, u.full_name, u.email, d.decision, d.reason, d.decided_at "
                    "FROM auth.account_decisions d JOIN auth.users u ON u.id = d.user_id WHERE d.id = %s",
                    (decision_id,),
                )
                row = await cursor.fetchone()
                return AccountDecisionNotice(**row) if row else None
        except psycopg.OperationalError as exc:
            raise TransientNotificationError() from exc
