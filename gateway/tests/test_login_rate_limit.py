"""HU_NTP_02 T4: límite de peticiones en /login, el segundo paso y /refresh; cierre de sesión público."""
import pytest
from httpx import ASGITransport, AsyncClient

import app.main as gateway
from app.registration_rate_limit import RegistrationRateLimiter


@pytest.mark.asyncio
@pytest.mark.parametrize("path,attr", [
    ("/api/v1/auth/login", "login_limiter"),
    ("/api/v1/auth/login/second-step/verify", "login_limiter"),
    ("/api/v1/auth/refresh", "refresh_limiter"),
])
async def test_login_y_refresh_tienen_limite_por_ip(monkeypatch, path, attr):
    monkeypatch.setattr(gateway, attr, RegistrationRateLimiter(limit=3, window=60))
    async with AsyncClient(transport=ASGITransport(app=gateway.app), base_url="http://test") as client:
        responses = [await client.post(path, json={}, headers={"X-Forwarded-For": str(i)}) for i in range(4)]
    assert responses[-1].status_code == 429
    assert responses[-1].json()["message"] == "No fue posible iniciar sesión. Intente nuevamente."
    assert int(responses[-1].headers["Retry-After"]) > 0


def test_logout_y_segundo_paso_son_publicos():
    assert gateway._is_public("/api/v1/auth/logout")
    assert gateway._is_public("/api/v1/auth/login/second-step/code")
    assert not gateway._is_public("/api/v1/auth/me")


@pytest.mark.asyncio
async def test_el_proxy_conserva_todas_las_cookies(monkeypatch):
    import httpx

    def upstream(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": "ok"}, headers=[
            ("set-cookie", "refresh_token=; Max-Age=0; Path=/api/v1/auth"),
            ("set-cookie", "refresh_token=; Max-Age=0; Path=/api/v1/auth/refresh"),
        ])

    monkeypatch.setattr(gateway, "http_client", httpx.AsyncClient(transport=httpx.MockTransport(upstream)))
    async with AsyncClient(transport=ASGITransport(app=gateway.app), base_url="http://test") as client:
        response = await client.post("/api/v1/auth/logout")
    assert response.headers.get_list("set-cookie") == [
        "refresh_token=; Max-Age=0; Path=/api/v1/auth",
        "refresh_token=; Max-Age=0; Path=/api/v1/auth/refresh",
    ]
