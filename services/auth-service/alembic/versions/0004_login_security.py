"""HU_NTP_02: bloqueo por intentos, registro de seguridad, segundo paso y «Recordarme».

También deja listos en auth.users el celular verificado, la verificación en dos
pasos y la clave cifrada de la app de códigos (los configura Mi perfil, HU_NTP_05).
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_login_security"
down_revision = "0003_registration_consent"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("phone", sa.String(20), nullable=True), schema="auth")
    op.add_column("users", sa.Column("phone_verified_at", sa.DateTime(timezone=True), nullable=True), schema="auth")
    op.add_column("users", sa.Column("two_factor_enabled", sa.Boolean(), nullable=False, server_default=sa.false()), schema="auth")
    op.add_column("users", sa.Column("totp_secret_encrypted", sa.Text(), nullable=True), schema="auth")
    op.add_column("users", sa.Column("totp_confirmed_at", sa.DateTime(timezone=True), nullable=True), schema="auth")
    op.add_column("users", sa.Column("totp_last_step", sa.BigInteger(), nullable=True), schema="auth")
    op.create_check_constraint("ck_users_phone", "users", r"phone IS NULL OR phone ~ '^\+[1-9][0-9]{7,14}$'", schema="auth")

    op.add_column("refresh_tokens", sa.Column("remember", sa.Boolean(), nullable=False, server_default=sa.false()), schema="auth")
    op.create_index("ix_refresh_tokens_parent_jti", "refresh_tokens", ["parent_jti"], schema="auth")

    op.create_table(
        "login_attempts",
        sa.Column("key", sa.String(80), primary_key=True),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        schema="auth",
    )
    op.create_table(
        "login_events",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("client", sa.String(8), nullable=False),
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("client IN ('web', 'app')", name="ck_login_events_client"),
        schema="auth",
    )
    op.create_index("ix_login_events_user_time", "login_events", ["user_id", "occurred_at"], schema="auth")
    op.create_table(
        "login_challenges",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("client", sa.String(8), nullable=False),
        sa.Column("remember", sa.Boolean(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("method", sa.String(8), nullable=True),
        sa.Column("code_hash", sa.Text(), nullable=True),
        sa.Column("code_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sends", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("method IS NULL OR method IN ('email', 'sms', 'totp')", name="ck_login_challenges_method"),
        schema="auth",
    )
    op.create_index("ix_login_challenges_user", "login_challenges", ["user_id"], schema="auth")


def downgrade() -> None:
    op.drop_table("login_challenges", schema="auth")
    op.drop_table("login_events", schema="auth")
    op.drop_table("login_attempts", schema="auth")
    op.drop_index("ix_refresh_tokens_parent_jti", table_name="refresh_tokens", schema="auth")
    op.drop_column("refresh_tokens", "remember", schema="auth")
    op.drop_constraint("ck_users_phone", "users", schema="auth")
    for column in ("totp_last_step", "totp_confirmed_at", "totp_secret_encrypted", "two_factor_enabled", "phone_verified_at", "phone"):
        op.drop_column("users", column, schema="auth")
