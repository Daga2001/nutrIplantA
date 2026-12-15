"""HU_NTP_42: registro de decisiones sobre cuentas (solo inserción) y superadministrador.

El superadministrador (DAS 2.1, T4) se crea con `python -m auth.tools.create_user
--superadmin`; la aplicación no lo puede modificar ni eliminar.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005_account_decisions"
down_revision = "0004_login_security"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("is_superadmin", sa.Boolean(), nullable=False, server_default=sa.false()), schema="auth")
    op.create_check_constraint("ck_users_superadmin_role", "users", "NOT is_superadmin OR role = 'ADMIN'", schema="auth")
    op.create_table(
        "account_decisions",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id"), nullable=False),
        sa.Column("administrator_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id"), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("reason", sa.String(300), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("decision IN ('APROBADA', 'RECHAZADA')", name="ck_account_decisions_decision"),
        sa.CheckConstraint(
            "(decision = 'RECHAZADA' AND reason IS NOT NULL AND length(btrim(reason)) > 0) "
            "OR (decision = 'APROBADA' AND reason IS NULL)",
            name="ck_account_decisions_reason",
        ),
        schema="auth",
    )
    op.create_index("ix_account_decisions_user", "account_decisions", ["user_id"], schema="auth")
    # Solo inserción (T3): la base rechaza cambiar o borrar decisiones.
    op.execute(
        """
        CREATE FUNCTION auth.account_decisions_append_only() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
          RAISE EXCEPTION 'auth.account_decisions es de solo inserción';
        END;
        $$;
        CREATE TRIGGER account_decisions_append_only
          BEFORE UPDATE OR DELETE ON auth.account_decisions
          FOR EACH ROW EXECUTE FUNCTION auth.account_decisions_append_only();
        """
    )


def downgrade() -> None:
    count = op.get_bind().scalar(sa.text("SELECT count(*) FROM auth.account_decisions"))
    if count:
        raise RuntimeError("Hay decisiones registradas; expórtelas antes de deshacer esta migración.")
    op.execute("DROP TRIGGER account_decisions_append_only ON auth.account_decisions")
    op.execute("DROP FUNCTION auth.account_decisions_append_only()")
    op.drop_table("account_decisions", schema="auth")
    op.drop_constraint("ck_users_superadmin_role", "users", schema="auth")
    op.drop_column("users", "is_superadmin", schema="auth")
