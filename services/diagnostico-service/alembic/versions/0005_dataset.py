"""HU_NTP_32: banco de imágenes de entrenamiento (muestras y niveles de incidencia).

Las fotos viven en Garage (ADR-07); aquí quedan sus claves, tamaños y quién y
cuándo las cargó (numeral 4.4).
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005_dataset"
down_revision = "0004_fincas_cultivos"
branch_labels = None
depends_on = None

# A3: los niveles reales y sus imágenes están pendientes de los investigadores.
# Mientras tanto, Baja, Media y Alta con los dibujos de ejemplo del prototipo.
NIVELES = [("Baja", "/niveles/baja.svg"), ("Media", "/niveles/media.svg"), ("Alta", "/niveles/alta.svg")]


def _foto(prefijo: str) -> list[sa.Column]:  # type: ignore[type-arg]
    return [
        sa.Column(f"{prefijo}_clave", sa.String(200), nullable=False),
        sa.Column(f"{prefijo}_miniatura", sa.String(200), nullable=False),
        sa.Column(f"{prefijo}_tipo", sa.String(20), nullable=False),
        sa.Column(f"{prefijo}_ancho", sa.Integer(), nullable=False),
        sa.Column(f"{prefijo}_alto", sa.Integer(), nullable=False),
        sa.Column(f"{prefijo}_tamano", sa.Integer(), nullable=False),
    ]


def upgrade() -> None:
    niveles = op.create_table(
        "niveles_incidencia",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nombre", sa.String(40), nullable=False, unique=True),
        sa.Column("imagen", sa.String(200), nullable=False),
        sa.Column("orden", sa.Integer(), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False, server_default=sa.true()),
        schema="diagnostico",
    )
    op.bulk_insert(niveles, [{"nombre": n, "imagen": i, "orden": o} for o, (n, i) in enumerate(NIVELES, 1)])

    op.execute("CREATE SEQUENCE diagnostico.muestras_numero_seq START 1")
    op.create_table(
        "muestras",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("numero", sa.Integer(), nullable=False, unique=True,
                  server_default=sa.text("nextval('diagnostico.muestras_numero_seq')")),
        # Una muestra no se pierde al borrar su finca o su cultivo: se impide borrarlos.
        sa.Column("finca_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("diagnostico.fincas.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("cultivo_id", postgresql.UUID(as_uuid=True),
                  sa.ForeignKey("diagnostico.cultivos.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("surco", sa.String(10), nullable=False),
        sa.Column("planta", sa.Integer(), nullable=False),
        sa.Column("nivel_id", sa.Integer(), sa.ForeignKey("diagnostico.niveles_incidencia.id"), nullable=True),
        sa.Column("observaciones", sa.String(500), nullable=True),
        *_foto("haz"),
        *_foto("enves"),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("planta >= 1", name="ck_muestras_planta"),
        sa.CheckConstraint("char_length(btrim(surco)) > 0", name="ck_muestras_surco"),
        schema="diagnostico",
    )
    op.execute("ALTER SEQUENCE diagnostico.muestras_numero_seq OWNED BY diagnostico.muestras.numero")
    op.create_index("ix_muestras_created_at", "muestras", ["created_at"], schema="diagnostico")
    op.create_index("ix_muestras_cultivo", "muestras", ["cultivo_id"], schema="diagnostico")


def downgrade() -> None:
    count = op.get_bind().scalar(sa.text("SELECT count(*) FROM diagnostico.muestras"))
    if count:
        raise RuntimeError("Hay muestras en el banco de imágenes; expórtelas antes de deshacer esta migración.")
    op.drop_table("muestras", schema="diagnostico")
    op.drop_table("niveles_incidencia", schema="diagnostico")
