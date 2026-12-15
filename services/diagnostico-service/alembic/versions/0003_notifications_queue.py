"""Install exactly the pinned Procrastinate schema, owned by diagnostico.

Runs only as an explicit Alembic deployment/test migration, never API startup.
"""
from alembic import op
from procrastinate.schema import SchemaManager

revision = '0003_notifications_queue'
down_revision = '0002_create_diagnosticos_planes'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute('CREATE SCHEMA procrastinate')
    op.execute('SET LOCAL search_path = procrastinate, pg_catalog')
    op.get_bind().exec_driver_sql(SchemaManager.get_schema(), execution_options={"no_parameters": True})
    op.execute('SET LOCAL search_path = public, pg_catalog')


def downgrade() -> None:
    raise RuntimeError('Notification queue contains durable work; destructive rollback requires an approved recovery plan')
