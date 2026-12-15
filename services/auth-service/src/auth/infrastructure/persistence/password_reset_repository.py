"""Enlaces para restablecer la contraseña (HU_NTP_03). Solo el hash del token."""
from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, func, select, update
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from auth.domain.models.recovery import PasswordReset
from auth.domain.repositories.i_recovery import IPasswordResetRepository
from auth.infrastructure.persistence.user_model import Base


class PasswordResetModel(Base):
    __tablename__ = "password_resets"
    __table_args__ = {"schema": "auth"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("auth.users.id", ondelete="CASCADE"))
    token_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


def _domain(row: PasswordResetModel) -> PasswordReset:
    return PasswordReset(id=row.id, user_id=row.user_id, token_hash=row.token_hash,
                         expires_at=row.expires_at, used_at=row.used_at, created_at=row.created_at)


class PostgresPasswordResetRepository(IPasswordResetRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, reset: PasswordReset) -> None:
        self._session.add(PasswordResetModel(
            id=reset.id, user_id=reset.user_id, token_hash=reset.token_hash,
            expires_at=reset.expires_at, used_at=reset.used_at, created_at=reset.created_at,
        ))
        await self._session.flush()

    async def find_by_hash(self, token_hash: str) -> PasswordReset | None:
        row = (await self._session.execute(
            select(PasswordResetModel).where(PasswordResetModel.token_hash == token_hash)
        )).scalar_one_or_none()
        return _domain(row) if row else None

    async def latest_created_at(self, user_id: UUID) -> datetime | None:
        value: datetime | None = (await self._session.execute(
            select(func.max(PasswordResetModel.created_at)).where(PasswordResetModel.user_id == user_id)
        )).scalar_one_or_none()
        return value

    async def consume(self, reset_id: UUID, now: datetime) -> bool:
        result = await self._session.execute(
            update(PasswordResetModel)
            .where(PasswordResetModel.id == reset_id, PasswordResetModel.used_at.is_(None),
                   PasswordResetModel.expires_at > now)
            .values(used_at=now)
            .returning(PasswordResetModel.id)
        )
        return result.scalar_one_or_none() is not None

    async def close_all(self, user_id: UUID, now: datetime) -> None:
        await self._session.execute(
            update(PasswordResetModel)
            .where(PasswordResetModel.user_id == user_id, PasswordResetModel.used_at.is_(None))
            .values(used_at=now)
        )


class InMemoryPasswordResetRepository(IPasswordResetRepository):
    def __init__(self) -> None:
        self.resets: list[PasswordReset] = []

    async def add(self, reset: PasswordReset) -> None:
        self.resets.append(reset)

    async def find_by_hash(self, token_hash: str) -> PasswordReset | None:
        return next((r for r in self.resets if r.token_hash == token_hash), None)

    async def latest_created_at(self, user_id: UUID) -> datetime | None:
        mine = [r.created_at for r in self.resets if r.user_id == user_id]
        return max(mine) if mine else None

    async def consume(self, reset_id: UUID, now: datetime) -> bool:
        reset = next((r for r in self.resets if r.id == reset_id), None)
        if reset is None or not reset.usable(now):
            return False
        reset.used_at = now
        return True

    async def close_all(self, user_id: UUID, now: datetime) -> None:
        for reset in self.resets:
            if reset.user_id == user_id and reset.used_at is None:
                reset.used_at = now
