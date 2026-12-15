"""Pruebas unitarias del SessionService: duración, rotación, tolerancia de 30 s y cierre."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from auth.domain.exceptions.token_exceptions import (
    InvalidRefreshTokenError,
    TokenReuseDetectedError,
)
from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.services.session_service import SessionService
from auth.domain.services.token_service import TokenService
from auth.infrastructure.persistence.in_memory_refresh_token_repository import (
    InMemoryRefreshTokenRepository,
)
from auth.infrastructure.persistence.in_memory_user_repository import InMemoryUserRepository


class Clock:
    def __init__(self) -> None:
        self.now = datetime.now(UTC)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def parts():
    users = InMemoryUserRepository()
    tokens = InMemoryRefreshTokenRepository()
    clock = Clock()
    service = SessionService(TokenService("s" * 64), tokens, users, clock=clock)
    return service, users, tokens, clock


async def make_user(users, role=UserRole.AGRICULTOR) -> User:
    return await users.save(User(email=None, full_name="Carlos", password_hash="x", username="carlos",
                                 role=role, status=UserStatus.APROBADO))


@pytest.mark.asyncio
@pytest.mark.parametrize("role,remember,days", [
    (UserRole.AGRICULTOR, False, 7),
    (UserRole.AGRICULTOR, True, 30),
    (UserRole.INVESTIGADOR, True, 30),
    (UserRole.ADMIN, True, 7),
])
async def test_duracion_segun_recordarme_y_rol(parts, role, remember, days):
    service, users, _, _ = parts
    session = await service.issue(await make_user(users, role), remember)
    left = session.refresh_expires_at - datetime.now(UTC)
    assert timedelta(days=days) - timedelta(minutes=1) < left <= timedelta(days=days)


@pytest.mark.asyncio
async def test_rotacion_obligatoria_conserva_recordarme(parts):
    service, users, tokens, _ = parts
    first = await service.issue(await make_user(users), True)
    second = await service.refresh(uuid_of(first.refresh_token))
    assert second.refresh_token != first.refresh_token
    assert second.remember is True
    assert (await tokens.find_by_jti(uuid_of(first.refresh_token))).is_revoked


@pytest.mark.asyncio
async def test_tolerancia_de_30_segundos_devuelve_el_mismo_token_hijo(parts):
    service, users, tokens, clock = parts
    first = await service.issue(await make_user(users), False)
    second = await service.refresh(uuid_of(first.refresh_token))
    clock.now = datetime.now(UTC) + timedelta(seconds=20)
    retry = await service.refresh(uuid_of(first.refresh_token))
    assert retry.refresh_token == second.refresh_token
    assert not (await tokens.find_by_jti(uuid_of(second.refresh_token))).is_revoked


@pytest.mark.asyncio
async def test_reuso_despues_de_30_segundos_cierra_todas_las_sesiones(parts):
    service, users, tokens, clock = parts
    user = await make_user(users)
    first = await service.issue(user, False)
    other_device = await service.issue(user, False)
    await service.refresh(uuid_of(first.refresh_token))
    clock.now = datetime.now(UTC) + timedelta(seconds=31)
    with pytest.raises(TokenReuseDetectedError):
        await service.refresh(uuid_of(first.refresh_token))
    assert (await tokens.find_by_jti(uuid_of(other_device.refresh_token))).is_revoked


@pytest.mark.asyncio
async def test_token_cerrado_con_logout_no_es_reuso(parts):
    service, users, _, _ = parts
    session = await service.issue(await make_user(users), False)
    await service.logout(uuid_of(session.refresh_token))
    await service.logout(uuid_of(session.refresh_token))
    with pytest.raises(InvalidRefreshTokenError):
        await service.refresh(uuid_of(session.refresh_token))


@pytest.mark.asyncio
async def test_token_desconocido(parts):
    service, *_ = parts
    with pytest.raises(InvalidRefreshTokenError):
        await service.refresh(uuid4())
    await service.logout(uuid4())


@pytest.mark.asyncio
async def test_cuenta_desactivada_no_renueva(parts):
    service, users, _, _ = parts
    user = await make_user(users)
    session = await service.issue(user, False)
    user.deactivate()
    with pytest.raises(InvalidRefreshTokenError):
        await service.refresh(uuid_of(session.refresh_token))


def uuid_of(value: str):
    from uuid import UUID

    return UUID(value)
