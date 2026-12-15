"""Public advisory reads have a separate trusted-peer budget and no shared cache."""
import pytest
from httpx import ASGITransport, AsyncClient
from app import main
from app.registration_rate_limit import RegistrationRateLimiter


@pytest.mark.asyncio
async def test_availability_public_separate_no_store_and_forwarded_ip_cannot_bypass(monkeypatch):
    monkeypatch.setattr(main, 'availability_limiter', RegistrationRateLimiter(limit=2), raising=False)
    monkeypatch.setattr(main, 'registration_limiter', RegistrationRateLimiter(limit=1))
    async with AsyncClient(transport=ASGITransport(app=main.app), base_url='http://test') as client:
        for forwarded in ('one','two'):
            response = await client.get('/api/v1/auth/usernames/availability?username=valid', headers={'X-Forwarded-For':forwarded})
            assert response.status_code == 503  # No running proxy: public route passed auth.
            assert response.headers['cache-control'] == 'no-store'
        limited = await client.get('/api/v1/auth/usernames/availability?username=valid', headers={'X-Forwarded-For':'three'})
        assert limited.status_code == 429
        assert limited.headers['retry-after']
        assert limited.headers['cache-control'] == 'no-store'
        assert (await client.post('/api/v1/auth/register', json={})).status_code == 503
        assert (await client.post('/api/v1/auth/register', json={})).status_code == 429
