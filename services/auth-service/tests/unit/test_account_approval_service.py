"""HU_NTP_42: reglas de aprobar y rechazar, con repositorios falsos."""
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from auth.domain.exceptions.account_exceptions import (
    MSG_ALREADY_HANDLED,
    MSG_REASON_REQUIRED,
    AccountAlreadyHandledError,
    NotAnAdministratorError,
    RejectionReasonRequiredError,
)
from auth.domain.models.account_decision import Decision, PendingPage, PendingSort
from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.repositories.i_account_approval import (
    IAccountApprovalRepository,
    IAccountDecisionQueue,
)
from auth.domain.services.account_approval_service import AccountApprovalService
from auth.infrastructure.persistence.in_memory_user_repository import InMemoryUserRepository


class FakeApprovals(IAccountApprovalRepository):
    def __init__(self, users: InMemoryUserRepository) -> None:
        self.users = users
        self.decisions: list[tuple[UUID, UUID, Decision, str | None, datetime]] = []
        self.listed: tuple[int, int, PendingSort, bool] | None = None

    async def list_pending(self, page, page_size, sort, descending):  # type: ignore[no-untyped-def]
        self.listed = (page, page_size, sort, descending)
        return PendingPage([], page, page_size, 0)

    async def lock_user(self, user_id):  # type: ignore[no-untyped-def]
        return await self.users.find_by_id(user_id)

    async def add_decision(self, user_id, administrator_id, decision, reason, at):  # type: ignore[no-untyped-def]
        self.decisions.append((user_id, administrator_id, decision, reason, at))
        return len(self.decisions)


class FakeQueue(IAccountDecisionQueue):
    def __init__(self) -> None:
        self.jobs: list[int] = []

    async def enqueue(self, decision_id: int) -> None:
        self.jobs.append(decision_id)


NOW = datetime(2026, 12, 10, 15, 0, tzinfo=UTC)


@pytest.fixture
async def env():
    users = InMemoryUserRepository()
    approvals = FakeApprovals(users)
    queue = FakeQueue()
    admin = await users.save(User(email="a@u.co", full_name="Diego Pardo", password_hash="x",
                                  role=UserRole.ADMIN, status=UserStatus.APROBADO))
    service = AccountApprovalService(users, approvals, queue, clock=lambda: NOW)
    return service, users, approvals, queue, admin


async def researcher(users, email="ana@u.co", status=UserStatus.PENDIENTE_APROBACION, role=UserRole.INVESTIGADOR):
    return await users.save(User(email=email, full_name="Ana Rojas", password_hash="x", role=role, status=status))


@pytest.mark.asyncio
async def test_aprobar_activa_la_cuenta_registra_y_encola_el_correo(env):
    service, users, approvals, queue, admin = env
    user = await researcher(users)
    await service.approve(admin.id, user.id)
    assert (await users.find_by_id(user.id)).status == UserStatus.APROBADO
    assert approvals.decisions == [(user.id, admin.id, Decision.APROBADA, None, NOW)]
    assert queue.jobs == [1]


@pytest.mark.asyncio
async def test_rechazar_exige_motivo_y_lo_registra(env):
    service, users, approvals, queue, admin = env
    user = await researcher(users)
    for reason in ["", "   ", "x" * 301]:
        with pytest.raises(RejectionReasonRequiredError) as err:
            await service.reject(admin.id, user.id, reason)
        assert err.value.message == MSG_REASON_REQUIRED
    await service.reject(admin.id, user.id, "  No pertenece a un grupo vinculado.  ")
    assert (await users.find_by_id(user.id)).status == UserStatus.RECHAZADO
    assert approvals.decisions[-1][2:4] == (Decision.RECHAZADA, "No pertenece a un grupo vinculado.")
    assert queue.jobs == [1]


@pytest.mark.asyncio
async def test_sin_correo_no_se_envia_nada(env):
    service, users, _, queue, admin = env
    user = await researcher(users, email=None)
    await service.approve(admin.id, user.id)
    assert queue.jobs == []


@pytest.mark.asyncio
@pytest.mark.parametrize("status,role", [
    (UserStatus.APROBADO, UserRole.INVESTIGADOR),
    (UserStatus.RECHAZADO, UserRole.INVESTIGADOR),
    (UserStatus.APROBADO, UserRole.AGRICULTOR),
    (UserStatus.PENDIENTE_APROBACION, UserRole.SUPERVISOR),
])
async def test_cuenta_ya_atendida_o_que_no_es_de_investigador(env, status, role):
    service, users, approvals, _, admin = env
    user = await researcher(users, status=status, role=role)
    with pytest.raises(AccountAlreadyHandledError) as err:
        await service.approve(admin.id, user.id)
    assert err.value.message == MSG_ALREADY_HANDLED
    with pytest.raises(AccountAlreadyHandledError):
        await service.reject(admin.id, uuid4(), "motivo")
    assert approvals.decisions == []


@pytest.mark.asyncio
async def test_el_rol_de_administrador_se_consulta_en_la_base(env):
    service, users, _, _, admin = env
    user = await researcher(users)
    admin.deactivate()
    with pytest.raises(NotAnAdministratorError):
        await service.approve(admin.id, user.id)
    with pytest.raises(NotAnAdministratorError):
        await service.approve(uuid4(), user.id)


@pytest.mark.asyncio
async def test_listado_de_10_por_pagina(env):
    service, _, approvals, _, _ = env
    await service.list_pending(0, PendingSort.NOMBRE, True)
    assert approvals.listed == (1, 10, PendingSort.NOMBRE, True)
    assert PendingPage([], 1, 10, 21).pages == 3
    assert PendingPage([], 1, 10, 0).pages == 1
