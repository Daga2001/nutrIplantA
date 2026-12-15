"""Repositorios PostgreSQL del inicio de sesión: bloqueo, registro de seguridad y segundo paso."""
import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, text
from sqlalchemy.ext.asyncio import AsyncSession

from auth.domain.models.login import (
    LoginAttemptState,
    LoginChallenge,
    LoginClient,
    LoginOutcome,
    SecondStepMethod,
)
from auth.domain.repositories.i_login_security import (
    ILoginAttemptRepository,
    ILoginChallengeRepository,
    ILoginEventRepository,
    ITransaction,
)
from auth.infrastructure.observability import trace_id_var
from auth.infrastructure.persistence.login_security_models import (
    LoginAttemptModel,
    LoginChallengeModel,
    LoginEventModel,
)

_REGISTER_FAILURE = text(
    """
    INSERT INTO auth.login_attempts (key, failed_count, locked_until, updated_at)
    VALUES (:key,
            CASE WHEN 1 >= :threshold THEN 0 ELSE 1 END,
            CASE WHEN 1 >= :threshold THEN CAST(:lock_until AS timestamptz) END,
            :now)
    ON CONFLICT (key) DO UPDATE SET
        failed_count = CASE WHEN auth.login_attempts.failed_count + 1 >= :threshold
                            THEN 0 ELSE auth.login_attempts.failed_count + 1 END,
        locked_until = CASE WHEN auth.login_attempts.failed_count + 1 >= :threshold
                            THEN CAST(:lock_until AS timestamptz) ELSE NULL END,
        updated_at = :now
    RETURNING failed_count, locked_until
    """
)


logger = logging.getLogger("auth.security")


class PostgresLoginAttemptRepository(ILoginAttemptRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, key: str) -> LoginAttemptState:
        row = await self._session.get(LoginAttemptModel, key)
        if row is None:
            return LoginAttemptState(key)
        return LoginAttemptState(key, row.failed_count, row.locked_until)

    async def register_failure(
        self, key: str, now: datetime, threshold: int, lock_until: datetime
    ) -> LoginAttemptState:
        # Una sola sentencia atómica: dos intentos simultáneos no se pisan.
        result = await self._session.execute(
            _REGISTER_FAILURE,
            {"key": key, "threshold": threshold, "lock_until": lock_until, "now": now},
        )
        failed_count, locked_until = result.one()
        self._session.expire_all()
        return LoginAttemptState(key, failed_count, locked_until)

    async def reset(self, key: str) -> None:
        await self._session.execute(delete(LoginAttemptModel).where(LoginAttemptModel.key == key))


class PostgresLoginEventRepository(ILoginEventRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self, user_id: UUID | None, client: LoginClient, outcome: LoginOutcome, at: datetime
    ) -> None:
        self._session.add(
            LoginEventModel(user_id=user_id, client=client.value, outcome=outcome.value, occurred_at=at)
        )
        await self._session.flush()
        # Log estructurado: sin contraseñas, códigos, correos ni nombres de usuario.
        logger.info(
            "login_event outcome=%s client=%s user_id=%s trace_id=%s",
            outcome.value, client.value, user_id or "-", trace_id_var.get(),
        )


class PostgresLoginChallengeRepository(ILoginChallengeRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, challenge: LoginChallenge) -> None:
        row = await self._session.get(LoginChallengeModel, challenge.id)
        if row is None:
            row = LoginChallengeModel(id=challenge.id, user_id=challenge.user_id,
                                      client=challenge.client.value, created_at=challenge.created_at)
            self._session.add(row)
        row.remember = challenge.remember
        row.expires_at = challenge.expires_at
        row.method = challenge.method.value if challenge.method else None
        row.code_hash = challenge.code_hash
        row.code_expires_at = challenge.code_expires_at
        row.failed_attempts = challenge.failed_attempts
        row.sends = challenge.sends
        row.last_sent_at = challenge.last_sent_at
        row.consumed_at = challenge.consumed_at
        await self._session.flush()

    async def get(self, challenge_id: UUID) -> LoginChallenge | None:
        row = await self._session.get(LoginChallengeModel, challenge_id, with_for_update=True)
        if row is None:
            return None
        return LoginChallenge(
            id=row.id, user_id=row.user_id, client=LoginClient(row.client), remember=row.remember,
            expires_at=row.expires_at, method=SecondStepMethod(row.method) if row.method else None,
            code_hash=row.code_hash, code_expires_at=row.code_expires_at,
            failed_attempts=row.failed_attempts, sends=row.sends, last_sent_at=row.last_sent_at,
            consumed_at=row.consumed_at, created_at=row.created_at,
        )


class SessionTransaction(ITransaction):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def commit(self) -> None:
        await self._session.commit()
