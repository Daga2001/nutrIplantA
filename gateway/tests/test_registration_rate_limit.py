"""Gateway registration protection is independent of user-controlled forwarding headers."""
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.mark.asyncio
async def test_register_is_rate_limited_before_proxy(monkeypatch):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        responses = [await client.post('/api/v1/auth/register', json={}, headers={'X-Forwarded-For':str(i)}) for i in range(30)]
    assert responses[-1].status_code == 429
    assert int(responses[-1].headers['Retry-After']) > 0
