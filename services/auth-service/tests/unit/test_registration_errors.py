import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from auth.api.dependencies import get_auth_service
from auth.api.exception_handler import register_exception_handlers
from auth.api.routes.auth_routes import router
from auth.domain.services.auth_service import AuthService


@pytest.mark.asyncio
async def test_field_errors_are_exact_and_do_not_echo_password(in_memory_repo, fake_hasher):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_auth_service] = lambda: AuthService(in_memory_repo, fake_hasher)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post('/api/v1/auth/register', json={
            'username':'carlos', 'full_name':'Carlos', 'password':'weak_secret',
            'confirm_password':'weak_secret', 'policy_accepted':False, 'role':'AGRICULTOR',
        })
    assert response.status_code == 422
    assert response.json()['fields']['password'] == 'La contraseña no cumple los requisitos mínimos de seguridad.'
    assert response.json()['fields']['policy_accepted'] == 'Debe aceptar la política de tratamiento de datos personales para registrarse.'
    assert 'weak_secret' not in response.text


@pytest.mark.asyncio
async def test_non_string_name_returns_validation_not_server_error(in_memory_repo, fake_hasher):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    app.dependency_overrides[get_auth_service] = lambda: AuthService(in_memory_repo, fake_hasher)
    async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test") as client:
        response = await client.post('/api/v1/auth/register', json={
            'username':'carlos', 'full_name':42, 'password':'Abcdef1!',
            'confirm_password':'Abcdef1!', 'policy_accepted':True, 'role':'AGRICULTOR',
        })
    assert response.status_code == 422
