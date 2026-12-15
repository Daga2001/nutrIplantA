"""HU_NTP_03: recuperar la contraseña es público y tiene límite de peticiones (T4)."""
import pytest
from httpx import ASGITransport, AsyncClient

import app.main as gateway
from app.registration_rate_limit import RegistrationRateLimiter

MESSAGE = "No fue posible procesar la solicitud de recuperación. Intente nuevamente."


def test_las_rutas_de_recuperacion_son_publicas_y_van_a_auth():
    for path in ("/api/v1/auth/recuperar", "/api/v1/auth/recuperar/enlace", "/api/v1/auth/recuperar/restablecer"):
        assert gateway._is_public(path)
        assert gateway._get_target_url(path) == gateway.AUTH_SERVICE_URL
    assert not gateway._is_public("/api/v1/auth/recuperarx")


@pytest.mark.asyncio
@pytest.mark.parametrize("path,attr", [
    ("/api/v1/auth/recuperar", "recovery_limiter"),
    ("/api/v1/auth/recuperar/restablecer", "recovery_link_limiter"),
])
async def test_limite_por_ip(monkeypatch, path, attr):
    monkeypatch.setattr(gateway, attr, RegistrationRateLimiter(limit=2, window=900))
    async with AsyncClient(transport=ASGITransport(app=gateway.app), base_url="http://test") as client:
        responses = [await client.post(path, json={}) for _ in range(3)]
    assert responses[-1].status_code == 429
    assert responses[-1].json() == {"error": "rate_limited", "message": MESSAGE}
    assert int(responses[-1].headers["Retry-After"]) > 0
