"""HU_NTP_07 a HU_NTP_14: el gateway envía fincas y cultivos al diagnostico-service y solo deja pasar al supervisor."""
import pytest
from fastapi.testclient import TestClient

from tests.test_gateway_middleware import client, make_token, set_jwt_env  # noqa: F401


@pytest.mark.parametrize("method,path,message", [
    ("POST", "/api/v1/fincas", "No posee permisos para registrar fincas."),
    ("GET", "/api/v1/fincas", "No posee permisos para consultar esta información."),
    ("GET", "/api/v1/fincas/abc/cultivos", "No posee permisos para consultar esta información."),
    ("PUT", "/api/v1/fincas/abc", "No posee permisos para administrar esta finca."),
    ("DELETE", "/api/v1/fincas/abc", "No posee permisos para administrar esta finca."),
    ("POST", "/api/v1/cultivos", "No posee permisos para administrar esta finca."),
    ("DELETE", "/api/v1/cultivos/abc", "No posee permisos para administrar esta finca."),
])
@pytest.mark.parametrize("role", ["AGRICULTOR", "INVESTIGADOR", "ADMIN"])
def test_otros_roles_reciben_el_texto_del_backlog(client: TestClient, method, path, message, role) -> None:  # noqa: F811
    response = client.request(method, path, headers={"Authorization": f"Bearer {make_token(role=role)}"}, json={})
    assert response.status_code == 403
    assert response.json() == {"error": "forbidden", "message": message}


def test_el_supervisor_pasa_y_va_al_diagnostico(client: TestClient) -> None:  # noqa: F811
    from app.main import DIAGNOSTICO_SERVICE_URL, _get_target_url

    for path in ("/api/v1/fincas", "/api/v1/fincas/x/cultivos", "/api/v1/cultivos/x", "/api/v1/catalogos"):
        assert _get_target_url(path) == DIAGNOSTICO_SERVICE_URL
    assert _get_target_url("/api/v1/fincasx") != DIAGNOSTICO_SERVICE_URL
    response = client.get("/api/v1/fincas", headers={"Authorization": f"Bearer {make_token(role='SUPERVISOR')}"})
    assert response.status_code != 403


def test_sin_token_no_entra(client: TestClient) -> None:  # noqa: F811
    assert client.get("/api/v1/fincas").status_code == 401
    assert client.get("/api/v1/catalogos").status_code == 401
