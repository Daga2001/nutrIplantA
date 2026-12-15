"""Availability transport contract; in-memory ASGI is not database evidence."""
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from auth.api.dependencies import get_auth_service
from auth.api.exception_handler import register_exception_handlers
from auth.api.routes.auth_routes import router
from auth.domain.services.auth_service import AuthService
from auth.infrastructure.persistence.in_memory_user_repository import InMemoryUserRepository


@pytest.mark.asyncio
async def test_advisory_endpoint_validates_canonicalizes_and_never_exposes_user(fake_hasher):
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(router)
    repo = InMemoryUserRepository()
    repo.username_exists = AsyncMock(return_value=False)
    app.dependency_overrides[get_auth_service] = lambda: AuthService(repo, fake_hasher)
    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as client:
        response = await client.get('/api/v1/auth/usernames/availability', params={'username':'Ana.ROJAS'})
        assert response.status_code == 200
        assert response.json() == {'username':'ana.rojas','available':True}
        assert response.headers['cache-control'] == 'no-store'
        repo.username_exists.assert_awaited_once_with('ana.rojas')
        repo.username_exists.reset_mock()
        for candidate in ('abc','x'*21,'josé',' four','user name'):
            invalid = await client.get('/api/v1/auth/usernames/availability', params={'username':candidate})
            assert invalid.status_code == 422
            assert 'username' in invalid.json()['fields']
            assert invalid.headers['cache-control'] == 'no-store'
        repo.username_exists.assert_not_awaited()
        repo.username_exists.return_value = True
        taken = await client.get('/api/v1/auth/usernames/availability', params={'username':'ANA.ROJAS'})
        assert taken.json() == {'username':'ana.rojas','available':False}
