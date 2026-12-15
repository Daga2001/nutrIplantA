"""Registro de decisiones sobre cuentas (HU_NTP_42, numeral 4.6). Solo inserción."""
from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID as PgUUID  # noqa: N811
from sqlalchemy.orm import Mapped, mapped_column

from auth.infrastructure.persistence.user_model import Base


class AccountDecisionModel(Base):
    __tablename__ = "account_decisions"
    __table_args__ = {"schema": "auth"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[UUID] = mapped_column(PgUUID(as_uuid=True), ForeignKey("auth.users.id"), nullable=False)
    administrator_id: Mapped[UUID] = mapped_column(PgUUID(as_uuid=True), ForeignKey("auth.users.id"), nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
