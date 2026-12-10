"""HU_NTP_05 (parte de seguridad): celular comprobado por SMS y app de códigos.

- users.totp_pending_secret_encrypted: clave nueva mientras se configura la app.
- phone_checks: códigos para comprobar el celular (6 números, 5 minutos, un
  solo uso y 3 intentos; T3). Se guarda solo el hash del código.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0006_profile_security"
down_revision = "0005_account_decisions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("totp_pending_secret_encrypted", sa.Text(), nullable=True), schema="auth")
    op.create_table(
        "phone_checks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("code_hash", sa.String(255), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(r"phone ~ '^\+[1-9][0-9]{7,14}$'", name="ck_phone_checks_phone"),
        schema="auth",
    )
    op.create_index("ix_phone_checks_user_created", "phone_checks", ["user_id", "created_at"], schema="auth")


def downgrade() -> None:
    op.drop_table("phone_checks", schema="auth")
    op.drop_column("users", "totp_pending_secret_encrypted", schema="auth")
