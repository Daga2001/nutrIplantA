"""Fixtures compartidas para tests del diagnostico-service."""
import pytest

from diagnostico.infrastructure.persistence.in_memory_diagnostico_repository import (
    InMemoryDiagnosticoRepository,
    InMemoryPlanAbonoRepository,
    InMemoryRecordatorioRepository,
)
from diagnostico.infrastructure.persistence.in_memory_finca_repository import (
    InMemoryFincaRepository,
)


@pytest.fixture
def finca_repo() -> InMemoryFincaRepository:
    return InMemoryFincaRepository()


@pytest.fixture
def diagnostico_repo() -> InMemoryDiagnosticoRepository:
    return InMemoryDiagnosticoRepository()


@pytest.fixture
def plan_repo() -> InMemoryPlanAbonoRepository:
    return InMemoryPlanAbonoRepository()


@pytest.fixture
def rec_repo() -> InMemoryRecordatorioRepository:
    return InMemoryRecordatorioRepository()
