"""Identificador de la petición (trace_id) para los logs estructurados (T7)."""
from contextvars import ContextVar

trace_id_var: ContextVar[str] = ContextVar("trace_id", default="-")
