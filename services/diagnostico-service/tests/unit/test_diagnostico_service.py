"""Tests unitarios del DiagnosticoService."""
from uuid import uuid4

import pytest

from diagnostico.domain.exceptions import CultivoNoAutorizadoError, CultivoNotFoundError
from diagnostico.domain.models.diagnostico import EstadoGeneral
from diagnostico.domain.models.finca import Cultivo, Finca, RolFinca
from diagnostico.domain.services.diagnostico_service import DiagnosticoService
from diagnostico.infrastructure.persistence.in_memory_diagnostico_repository import (
    InMemoryDiagnosticoRepository,
)
from diagnostico.infrastructure.persistence.in_memory_finca_repository import (
    InMemoryFincaRepository,
)
from diagnostico.infrastructure.vision.mock_vision_provider import MockVisionProvider

USER_ID = uuid4()
OTRO_USER_ID = uuid4()


@pytest.fixture
def cultivo_repo() -> InMemoryFincaRepository:
    return InMemoryFincaRepository()


async def cultivo_de(repo: InMemoryFincaRepository, user_id, nombre: str) -> Cultivo:
    """Un cultivo en una finca donde [user_id] es supervisor."""
    finca = Finca(nombre=nombre, ubicacion="La Unión", descripcion=None, created_by=user_id)
    await repo.crear_finca(finca, user_id)
    cultivo = Cultivo(finca_id=finca.id, lote="3", surco_inicial=None, surco_final=None, nombre_cultivo_id=1,
                      variedad_id=10, suelo_id=20, etapa_id=30, edad_meses=12, observaciones=None,
                      created_by=user_id)
    await repo.guardar_cultivo(cultivo)
    assert repo.miembros[(finca.id, user_id)] == RolFinca.SUPERVISOR
    return cultivo


@pytest.fixture
def diagnostico_repo() -> InMemoryDiagnosticoRepository:
    return InMemoryDiagnosticoRepository()


@pytest.fixture
def service(
    cultivo_repo: InMemoryFincaRepository,
    diagnostico_repo: InMemoryDiagnosticoRepository,
) -> DiagnosticoService:
    return DiagnosticoService(diagnostico_repo, cultivo_repo, MockVisionProvider())


@pytest.fixture
async def cultivo_guardado(cultivo_repo: InMemoryFincaRepository) -> Cultivo:
    return await cultivo_de(cultivo_repo, USER_ID, "Finca Test")


class TestDiagnosticoServiceCrear:
    @pytest.mark.asyncio
    async def test_crea_diagnostico_para_cultivo_propio(
        self,
        service: DiagnosticoService,
        cultivo_guardado: Cultivo,
    ) -> None:
        diag = await service.crear_diagnostico(
            cultivo_id=cultivo_guardado.id,
            user_id=USER_ID,
            foto_url="minio://diagnosticos/foto.jpg",
        )

        assert diag.id is not None
        assert diag.cultivo_id == cultivo_guardado.id
        assert diag.user_id == USER_ID
        assert diag.estado_general in list(EstadoGeneral)
        assert 0.0 <= diag.confianza_global <= 1.0

    @pytest.mark.asyncio
    async def test_falla_si_cultivo_no_existe(
        self, service: DiagnosticoService
    ) -> None:
        with pytest.raises(CultivoNotFoundError):
            await service.crear_diagnostico(
                cultivo_id=uuid4(),
                user_id=USER_ID,
                foto_url="minio://diagnosticos/foto.jpg",
            )

    @pytest.mark.asyncio
    async def test_falla_si_cultivo_es_de_otro_usuario(
        self,
        service: DiagnosticoService,
        cultivo_guardado: Cultivo,
    ) -> None:
        with pytest.raises(CultivoNoAutorizadoError):
            await service.crear_diagnostico(
                cultivo_id=cultivo_guardado.id,
                user_id=OTRO_USER_ID,
                foto_url="minio://diagnosticos/foto.jpg",
            )

    @pytest.mark.asyncio
    async def test_mock_provider_es_determinista(
        self,
        service: DiagnosticoService,
        cultivo_guardado: Cultivo,
    ) -> None:
        """Misma URL siempre da mismo resultado."""
        url = "minio://diagnosticos/foto_fija.jpg"
        diag1 = await service.crear_diagnostico(cultivo_guardado.id, USER_ID, url)
        diag2 = await service.crear_diagnostico(cultivo_guardado.id, USER_ID, url)

        assert diag1.estado_general == diag2.estado_general
        assert diag1.confianza_global == diag2.confianza_global


class TestDiagnosticoServiceHistorial:
    @pytest.mark.asyncio
    async def test_historial_usuario_solo_muestra_sus_diagnosticos(
        self,
        service: DiagnosticoService,
        cultivo_repo: InMemoryFincaRepository,
        cultivo_guardado: Cultivo,
    ) -> None:
        cultivo_otro = await cultivo_de(cultivo_repo, OTRO_USER_ID, "Finca Otro")

        await service.crear_diagnostico(cultivo_guardado.id, USER_ID, "url1.jpg")
        await service.crear_diagnostico(cultivo_guardado.id, USER_ID, "url2.jpg")
        await service.crear_diagnostico(cultivo_otro.id, OTRO_USER_ID, "url3.jpg")

        historial = await service.historial_usuario(USER_ID)

        assert len(historial) == 2
        assert all(d.user_id == USER_ID for d in historial)
