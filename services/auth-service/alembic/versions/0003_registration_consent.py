"""SCRUM-16: optional email, case-insensitive username and policy consent.

Legacy users retain NULL username/consent: do not invent identities or legal acceptance.
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_registration_consent"
down_revision = "0002_create_refresh_tokens_table"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("users", "email", nullable=True, schema="auth")
    op.add_column("users", sa.Column("username", sa.String(20), nullable=True), schema="auth")
    op.add_column("users", sa.Column("policy_accepted_at", sa.DateTime(timezone=True), nullable=True), schema="auth")
    op.add_column("users", sa.Column("policy_version", sa.String(16), nullable=True), schema="auth")
    op.create_index("ix_users_username_lower", "users", [sa.text("lower(username)")], unique=True, schema="auth")
    op.create_check_constraint("ck_users_username", "users", "username IS NULL OR username ~ '^[A-Za-z0-9._]{4,20}$'", schema="auth")
    op.create_check_constraint("ck_users_policy", "users", "(policy_accepted_at IS NULL AND policy_version IS NULL) OR (policy_accepted_at IS NOT NULL AND policy_version IS NOT NULL)", schema="auth")


def downgrade() -> None:
    # Refuse lossy rollback once optional-email accounts or actual consent exist.
    connection = op.get_bind()
    count = connection.scalar(sa.text("SELECT count(*) FROM auth.users WHERE email IS NULL OR username IS NOT NULL OR policy_accepted_at IS NOT NULL"))
    if count:
        raise RuntimeError("Registration data exists; export/migrate it before rollback.")
    op.drop_constraint("ck_users_policy", "users", schema="auth")
    op.drop_constraint("ck_users_username", "users", schema="auth")
    op.drop_index("ix_users_username_lower", table_name="users", schema="auth")
    for column in ("policy_version", "policy_accepted_at", "username"):
        op.drop_column("users", column, schema="auth")
    op.alter_column("users", "email", nullable=False, schema="auth")
