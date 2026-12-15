"""HU_NTP_03: enlaces para restablecer la contraseña.

Se guarda solo el hash SHA-256 del token (T1). El enlace vence a los 30 minutos
y sirve una sola vez (used_at). Al borrar la cuenta se borran sus enlaces.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007_password_resets"
down_revision = "0006_profile_security"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "password_resets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name="ck_password_resets_hash"),
        sa.CheckConstraint("expires_at > created_at", name="ck_password_resets_expiry"),
        schema="auth",
    )
    op.create_index("ux_password_resets_token", "password_resets", ["token_hash"], unique=True, schema="auth")
    op.create_index("ix_password_resets_user_created", "password_resets", ["user_id", "created_at"], schema="auth")


def downgrade() -> None:
    op.drop_table("password_resets", schema="auth")
