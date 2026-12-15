"""
Modelos SQLAlchemy para el diagnostico-service.

Mapean las entidades de dominio a tablas en el esquema 'diagnostico'.
No deben ser importados por el dominio — solo por infrastructure.
"""
from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class DiagnosticoBase(DeclarativeBase):
    """Base declarativa para todos los modelos del diagnostico-service."""
    pass


class FincaModel(DiagnosticoBase):
    """Tabla diagnostico.fincas (HU_NTP_07)."""

    __tablename__ = "fincas"
    __table_args__ = {"schema": "diagnostico"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    ubicacion: Mapped[str] = mapped_column(String(200), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class FincaMiembroModel(DiagnosticoBase):
    """Personas de una finca: supervisores y agricultores (muchos a muchos, HU_NTP_07 T1)."""

    __tablename__ = "finca_miembros"
    __table_args__ = {"schema": "diagnostico"}

    finca_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("diagnostico.fincas.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    rol: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class CatalogoModel(DiagnosticoBase):
    """Listas del formulario de cultivo (HU_NTP_11 T2), sembradas por migración."""

    __tablename__ = "catalogo"
    __table_args__ = {"schema": "diagnostico"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tipo: Mapped[str] = mapped_column(String(16), nullable=False)
    nombre: Mapped[str] = mapped_column(String(80), nullable=False)
    orden: Mapped[int] = mapped_column(Integer, nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class CultivoModel(DiagnosticoBase):
    """Tabla diagnostico.cultivos (HU_NTP_11). Cada cultivo pertenece a una finca."""

    __tablename__ = "cultivos"
    __table_args__ = {"schema": "diagnostico"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    finca_id: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True), ForeignKey("diagnostico.fincas.id", ondelete="RESTRICT"), nullable=False
    )
    lote: Mapped[str] = mapped_column(String(50), nullable=False)
    surco_inicial: Mapped[int | None] = mapped_column(Integer, nullable=True)
    surco_final: Mapped[int | None] = mapped_column(Integer, nullable=True)
    nombre_cultivo_id: Mapped[int] = mapped_column(Integer, ForeignKey("diagnostico.catalogo.id"), nullable=False)
    variedad_id: Mapped[int] = mapped_column(Integer, ForeignKey("diagnostico.catalogo.id"), nullable=False)
    suelo_id: Mapped[int] = mapped_column(Integer, ForeignKey("diagnostico.catalogo.id"), nullable=False)
    etapa_id: Mapped[int] = mapped_column(Integer, ForeignKey("diagnostico.catalogo.id"), nullable=False)
    edad_meses: Mapped[int] = mapped_column(Integer, nullable=False)
    observaciones: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_by: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class DiagnosticoModel(DiagnosticoBase):
    """Tabla diagnostico.diagnosticos."""

    __tablename__ = "diagnosticos"
    __table_args__ = {"schema": "diagnostico"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    cultivo_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    foto_url: Mapped[str] = mapped_column(Text, nullable=False)
    confianza_global: Mapped[float] = mapped_column(Float, nullable=False)
    estado_general: Mapped[str] = mapped_column(String(30), nullable=False)
    es_imagen_valida: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    razon_invalidez: Mapped[str | None] = mapped_column(Text, nullable=True)
    estado_fenologico: Mapped[str | None] = mapped_column(String(100), nullable=True)
    deficiencias_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    patologias_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    descripcion_hallazgo: Mapped[str] = mapped_column(Text, nullable=False, default="")
    recomendacion_tecnica: Mapped[str] = mapped_column(Text, nullable=False, default="")
    recomendacion_natural: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PlanAbonoModel(DiagnosticoBase):
    """Tabla diagnostico.planes_abono."""

    __tablename__ = "planes_abono"
    __table_args__ = {"schema": "diagnostico"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    diagnostico_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    cultivo_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    aplicaciones_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    observaciones_generales: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class RecordatorioModel(DiagnosticoBase):
    """Tabla diagnostico.recordatorios."""

    __tablename__ = "recordatorios"
    __table_args__ = {"schema": "diagnostico"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    plan_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    cultivo_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    user_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    producto: Mapped[str] = mapped_column(String(255), nullable=False)
    dosis: Mapped[str] = mapped_column(String(100), nullable=False)
    fecha_programada: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    hora_programada: Mapped[str] = mapped_column(String(5), nullable=False)
    estado: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDIENTE")
    notas: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class NivelIncidenciaModel(DiagnosticoBase):
    """Niveles de incidencia con su imagen de referencia (HU_NTP_32 A3)."""

    __tablename__ = "niveles_incidencia"
    __table_args__ = {"schema": "diagnostico"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(40), nullable=False)
    imagen: Mapped[str] = mapped_column(String(200), nullable=False)
    orden: Mapped[int] = mapped_column(Integer, nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class MuestraModel(DiagnosticoBase):
    """Muestra del banco de imágenes: haz y envés de una misma hoja (HU_NTP_32)."""

    __tablename__ = "muestras"
    __table_args__ = {"schema": "diagnostico"}

    id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), primary_key=True)
    numero: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("nextval('diagnostico.muestras_numero_seq')"))
    finca_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("diagnostico.fincas.id"), nullable=False)
    cultivo_id: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), ForeignKey("diagnostico.cultivos.id"), nullable=False)
    surco: Mapped[str] = mapped_column(String(10), nullable=False)
    planta: Mapped[int] = mapped_column(Integer, nullable=False)
    nivel_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("diagnostico.niveles_incidencia.id"), nullable=True)
    observaciones: Mapped[str | None] = mapped_column(String(500), nullable=True)
    haz_clave: Mapped[str] = mapped_column(String(200), nullable=False)
    haz_miniatura: Mapped[str] = mapped_column(String(200), nullable=False)
    haz_tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    haz_ancho: Mapped[int] = mapped_column(Integer, nullable=False)
    haz_alto: Mapped[int] = mapped_column(Integer, nullable=False)
    haz_tamano: Mapped[int] = mapped_column(Integer, nullable=False)
    enves_clave: Mapped[str] = mapped_column(String(200), nullable=False)
    enves_miniatura: Mapped[str] = mapped_column(String(200), nullable=False)
    enves_tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    enves_ancho: Mapped[int] = mapped_column(Integer, nullable=False)
    enves_alto: Mapped[int] = mapped_column(Integer, nullable=False)
    enves_tamano: Mapped[int] = mapped_column(Integer, nullable=False)
    created_by: Mapped[UUID] = mapped_column(PGUUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
