"""Códigos para comprobar el celular (HU_NTP_05 A3)."""
from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, String, select
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from auth.domain.models.security import PhoneCheck
from auth.domain.repositories.i_security import IPhoneCheckRepository
from auth.infrastructure.persistence.user_model import Base


class PhoneCheckModel(Base):
    __tablename__ = "phone_checks"
    __table_args__ = {"schema": "auth"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("auth.users.id", ondelete="CASCADE"))
    phone: Mapped[str] = mapped_column(String(20))
    code_hash: Mapped[str] = mapped_column(String(255))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class PostgresPhoneCheckRepository(IPhoneCheckRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def latest(self, user_id: UUID) -> PhoneCheck | None:
        row = (await self._session.execute(
            select(PhoneCheckModel).where(PhoneCheckModel.user_id == user_id)
            .order_by(PhoneCheckModel.created_at.desc()).limit(1)
        )).scalar_one_or_none()
        if row is None:
            return None
        return PhoneCheck(id=row.id, user_id=row.user_id, phone=row.phone, code_hash=row.code_hash,
                          expires_at=row.expires_at, attempts=row.attempts, used_at=row.used_at,
                          created_at=row.created_at)

    async def save(self, check: PhoneCheck) -> None:
        row = await self._session.get(PhoneCheckModel, check.id)
        if row is None:
            row = PhoneCheckModel(id=check.id, user_id=check.user_id, created_at=check.created_at)
            self._session.add(row)
        row.phone, row.code_hash, row.expires_at = check.phone, check.code_hash, check.expires_at
        row.attempts, row.used_at = check.attempts, check.used_at
        await self._session.flush()


class InMemoryPhoneCheckRepository(IPhoneCheckRepository):
    def __init__(self) -> None:
        self.checks: list[PhoneCheck] = []

    async def latest(self, user_id: UUID) -> PhoneCheck | None:
        mine = [c for c in self.checks if c.user_id == user_id]
        return max(mine, key=lambda c: c.created_at) if mine else None

    async def save(self, check: PhoneCheck) -> None:
        if check not in self.checks:
            self.checks.append(check)
