"""HU_NTP_32: el gateway envía el banco de imágenes al diagnostico-service, solo para investigadores,
pasa las fotos en streaming y sirve los enlaces temporales sin token."""
import httpx
import pytest
from fastapi.testclient import TestClient

from tests.test_gateway_middleware import client, make_token, set_jwt_env  # noqa: F401


def test_solo_investigadores(client: TestClient) -> None:  # noqa: F811
    for role in ("SUPERVISOR", "AGRICULTOR", "ADMIN"):
        response = client.get("/api/v1/dataset/fincas", headers={"Authorization": f"Bearer {make_token(role=role)}"})
        assert response.status_code == 403
    assert client.get("/api/v1/dataset/fincas").status_code == 401


def test_rutas_al_diagnostico_y_enlaces_sin_token(client: TestClient) -> None:  # noqa: F811
    from app.main import DIAGNOSTICO_SERVICE_URL, _get_target_url, _is_public

    assert _get_target_url("/api/v1/dataset/muestras") == DIAGNOSTICO_SERVICE_URL
    assert _is_public("/api/v1/dataset/archivos/abc/haz/original")
    assert not _is_public("/api/v1/dataset/muestras")


def test_rechaza_cargas_demasiado_grandes(client: TestClient) -> None:  # noqa: F811
    headers = {
        "Authorization": f"Bearer {make_token(role='INVESTIGADOR')}",
        "Content-Type": "multipart/form-data; boundary=x",
        "Content-Length": str(200 * 1024 * 1024),
    }
    response = client.post("/api/v1/dataset/muestras", headers=headers, content=b"--x--")
    assert response.status_code == 413
    assert response.json()["message"] == "El archivo supera el tamaño permitido."


@pytest.mark.asyncio
async def test_pasa_el_formulario_en_streaming_y_devuelve_la_foto(monkeypatch) -> None:
    import app.main as gateway

    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.startswith("/api/v1/dataset/archivos/"):
            return httpx.Response(200, content=b"\xff\xd8foto", headers={"content-type": "image/jpeg"})
        seen["body"] = request.read()
        seen["role"] = request.headers.get("x-user-role")
        return httpx.Response(201, json={"message": "Imágenes cargadas correctamente."})

    monkeypatch.setattr(gateway, "http_client", httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    transport = httpx.ASGITransport(app=gateway.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://gw") as gw:
        files = {"haz": ("haz.jpg", b"\xff\xd8" + b"a" * 300_000, "image/jpeg")}
        response = await gw.post(
            "/api/v1/dataset/muestras",
            headers={"Authorization": f"Bearer {make_token(role='INVESTIGADOR')}"},
            data={"surco": "3"},
            files=files,
        )
        assert response.status_code == 201
        assert b'name="surco"' in seen["body"] and len(seen["body"]) > 300_000  # type: ignore[arg-type]
        assert seen["role"] == "INVESTIGADOR"
        foto = await gw.get("/api/v1/dataset/archivos/a/haz/original?vence=1&firma=x")
        assert (foto.status_code, foto.content, foto.headers["content-type"]) == (200, b"\xff\xd8foto", "image/jpeg")
