"""HU_NTP_07 a HU_NTP_14: fincas, personas de cada finca, catálogos y el cultivo nuevo.

La tabla vieja de cultivos (finca escrita como texto, sin lote ni surcos) se
conserva con el nombre cultivos_v0 para no perder datos; el cultivo nuevo
pertenece a una finca por llave foránea.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_fincas_cultivos"
down_revision = "0003_notifications_queue"
branch_labels = None
depends_on = None

# HU_NTP_11 A2: valores propuestos en el prototipo, pendientes de los investigadores.
# Se cambian en la tabla diagnostico.catalogo, sin tocar código.
CATALOGO = {
    "CULTIVO": ["Uva Isabella"],
    "VARIEDAD": ["Isabella"],
    "SUELO": ["Arenoso", "Franco arenoso", "Franco", "Franco limoso", "Franco arcilloso", "Arcilloso", "No lo sé"],
    "ETAPA": ["Reposo o poda", "Brotación", "Crecimiento de brotes y hojas", "Floración", "Cuajado",
              "Crecimiento del fruto", "Envero", "Maduración", "Cosecha"],
}


def upgrade() -> None:
    op.rename_table("cultivos", "cultivos_v0", schema="diagnostico")
    op.execute("ALTER INDEX diagnostico.ix_cultivos_user_id RENAME TO ix_cultivos_v0_user_id")
    op.execute("ALTER TABLE diagnostico.cultivos_v0 RENAME CONSTRAINT cultivos_pkey TO cultivos_v0_pkey")

    op.create_table(
        "fincas",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("ubicacion", sa.String(200), nullable=False),
        sa.Column("descripcion", sa.String(500), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("char_length(btrim(nombre)) BETWEEN 3 AND 100", name="ck_fincas_nombre"),
        sa.CheckConstraint("char_length(btrim(ubicacion)) > 0", name="ck_fincas_ubicacion"),
        schema="diagnostico",
    )
    # Decisión de David (5 dic 2026): el nombre de la finca es único en todo el sistema.
    op.create_index("ux_fincas_nombre", "fincas", [sa.text("lower(btrim(nombre))")], unique=True, schema="diagnostico")

    op.create_table(
        "finca_miembros",
        sa.Column("finca_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("diagnostico.fincas.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("rol", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("rol IN ('SUPERVISOR', 'AGRICULTOR')", name="ck_finca_miembros_rol"),
        schema="diagnostico",
    )
    op.create_index("ix_finca_miembros_user", "finca_miembros", ["user_id", "rol"], schema="diagnostico")

    catalogo = op.create_table(
        "catalogo",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tipo", sa.String(16), nullable=False),
        sa.Column("nombre", sa.String(80), nullable=False),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint("tipo IN ('CULTIVO', 'VARIEDAD', 'SUELO', 'ETAPA')", name="ck_catalogo_tipo"),
        sa.UniqueConstraint("tipo", "nombre", name="uq_catalogo_tipo_nombre"),
        schema="diagnostico",
    )
    op.bulk_insert(catalogo, [
        {"tipo": tipo, "nombre": nombre, "orden": orden}
        for tipo, valores in CATALOGO.items() for orden, nombre in enumerate(valores, start=1)
    ])

    op.create_table(
        "cultivos",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("finca_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("diagnostico.fincas.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("lote", sa.String(50), nullable=False),
        sa.Column("surco_inicial", sa.Integer(), nullable=True),
        sa.Column("surco_final", sa.Integer(), nullable=True),
        sa.Column("nombre_cultivo_id", sa.Integer(), sa.ForeignKey("diagnostico.catalogo.id"), nullable=False),
        sa.Column("variedad_id", sa.Integer(), sa.ForeignKey("diagnostico.catalogo.id"), nullable=False),
        sa.Column("suelo_id", sa.Integer(), sa.ForeignKey("diagnostico.catalogo.id"), nullable=False),
        sa.Column("etapa_id", sa.Integer(), sa.ForeignKey("diagnostico.catalogo.id"), nullable=False),
        sa.Column("edad_meses", sa.Integer(), nullable=False),
        sa.Column("observaciones", sa.String(500), nullable=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("edad_meses >= 0", name="ck_cultivos_edad"),
        sa.CheckConstraint("char_length(btrim(lote)) > 0", name="ck_cultivos_lote"),
        sa.CheckConstraint("(surco_inicial IS NULL) = (surco_final IS NULL)", name="ck_cultivos_surcos_pareja"),
        sa.CheckConstraint("surco_inicial IS NULL OR (surco_inicial >= 0 AND surco_final >= surco_inicial)",
                           name="ck_cultivos_surcos_orden"),
        schema="diagnostico",
    )
    op.create_index("ix_cultivos_finca_lote", "cultivos", ["finca_id", sa.text("lower(btrim(lote))")],
                    schema="diagnostico")


def downgrade() -> None:
    count = op.get_bind().scalar(sa.text("SELECT count(*) FROM diagnostico.fincas"))
    if count:
        raise RuntimeError("Hay fincas registradas; expórtelas antes de deshacer esta migración.")
    op.drop_table("cultivos", schema="diagnostico")
    op.drop_table("catalogo", schema="diagnostico")
    op.drop_table("finca_miembros", schema="diagnostico")
    op.drop_table("fincas", schema="diagnostico")
    op.execute("ALTER TABLE diagnostico.cultivos_v0 RENAME CONSTRAINT cultivos_v0_pkey TO cultivos_pkey")
    op.execute("ALTER INDEX diagnostico.ix_cultivos_v0_user_id RENAME TO ix_cultivos_user_id")
    op.rename_table("cultivos_v0", "cultivos", schema="diagnostico")
