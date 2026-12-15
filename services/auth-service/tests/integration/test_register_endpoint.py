"""ASGI contract tests with an in-memory repository; NOT PostgreSQL integration."""
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from auth.api.dependencies import get_auth_service
from auth.api.exception_handler import register_exception_handlers
from auth.api.routes.auth_routes import router
from auth.domain.exceptions import AuthDomainError
from auth.domain.services.auth_service import AuthService
from auth.infrastructure.persistence.in_memory_user_repository import InMemoryUserRepository

PAYLOAD = {"username": "ana.rojas", "full_name": "Ana Rojas", "password": "Investiga2026!", "confirm_password": "Investiga2026!", "role": "INVESTIGADOR", "policy_accepted": True, "email": None}


@pytest.fixture
async def client(fake_hasher):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    repo = InMemoryUserRepository()
    app.dependency_overrides[get_auth_service] = lambda: AuthService(repo, fake_hasher)
    async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test") as client:
        yield client, app


@pytest.mark.asyncio
@pytest.mark.parametrize("role,expected", [("AGRICULTOR", "APROBADO"), ("SUPERVISOR", "APROBADO"), ("INVESTIGADOR", "PENDIENTE_APROBACION")])
async def test_register_role(client, role, expected):
    response = await client[0].post('/api/v1/auth/register', json=PAYLOAD | {"role": role})
    assert response.status_code == 201
    assert response.json()['role'] == role
    assert response.json()['status'] == expected
    assert response.json()['email'] is None


@pytest.mark.asyncio
async def test_duplicate_email_and_username(client):
    await client[0].post('/api/v1/auth/register', json=PAYLOAD | {"email":"ana@example.com"})
    response = await client[0].post('/api/v1/auth/register', json=PAYLOAD | {"username":"other", "email":"ANA@example.com"})
    assert response.status_code == 409
    assert response.json()['fields']['email'] == 'Ya existe una cuenta registrada con este correo electrónico.'
    response = await client[0].post('/api/v1/auth/register', json=PAYLOAD | {"username":"ANA.ROJAS"})
    assert response.status_code == 409
    assert response.json()['error'] == 'username_already_registered'


@pytest.mark.asyncio
@pytest.mark.parametrize("changes", [{"email":"bad"}, {"password":"weak"}, {"policy_accepted":False}, {"role":"ADMIN"}, {"username":"josé"}])
async def test_invalid_input(client, changes):
    response = await client[0].post('/api/v1/auth/register', json=PAYLOAD | changes)
    assert response.status_code == 422
    assert response.json()['fields']


@pytest.mark.asyncio
async def test_missing_required_and_health(client):
    response = await client[0].post('/api/v1/auth/register', json={})
    assert response.status_code == 422
    assert response.json()['message'] == 'Todos los campos obligatorios deben ser diligenciados.'
    assert (await client[0].get('/api/v1/auth/health')).status_code == 200


@pytest.mark.asyncio
@pytest.mark.parametrize("failure,expected", [(RuntimeError('secret database parameters'), 500), (AuthDomainError('domain failure'), 400)])
async def test_failure_response(client, fake_hasher, failure, expected):
    class BrokenRepo(InMemoryUserRepository):
        async def save(self, user):
            raise failure
    client[1].dependency_overrides[get_auth_service] = lambda: AuthService(BrokenRepo(), fake_hasher)
    response = await client[0].post('/api/v1/auth/register', json=PAYLOAD)
    assert response.status_code == expected
    if expected == 500:
        assert response.json()['message'] == 'No fue posible completar el registro. Intente nuevamente.'
        assert 'secret' not in response.text
