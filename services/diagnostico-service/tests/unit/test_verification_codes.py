"""Envío de códigos por la conexión privada (ADR-12): token interno, buzón de desarrollo y Novu."""
import json

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from diagnostico.api.routes.internal_notification_routes import router
from diagnostico.config import Settings
from diagnostico.domain.providers.i_verification_code_provider import VerificationCodeMessage
from diagnostico.domain.providers.notification_failures import (
    PermanentNotificationError,
    TransientNotificationError,
)
from diagnostico.infrastructure.notifications.code_providers import (
    NovuVerificationCodeProvider,
)
from diagnostico.main import configure_code_provider

TOKEN = "i" * 40
BODY = {
    "purpose": "login", "channel": "email", "recipient_id": "u-1", "recipient_name": "Carlos",
    "email": "carlos@correo.com", "phone": None, "code": "482913", "expires_minutes": 5,
}


def make_app(provider_name: str | None = "outbox", app_env: str = "test") -> FastAPI:
    app = FastAPI()
    app.include_router(router)
    settings = Settings(jwt_secret_key="j" * 40, internal_api_token=TOKEN, notification_provider=provider_name,
                        app_env=app_env, novu_api_key="key", novu_verification_code_email_workflow_id="codigo-correo")
    configure_code_provider(app, settings)
    return app


def test_sin_token_interno_no_envia():
    client = TestClient(make_app())
    assert client.post("/internal/v1/notifications/verification-codes", json=BODY).status_code == 401
    bad = client.post("/internal/v1/notifications/verification-codes", json=BODY, headers={"X-Internal-Token": "x" * 40})
    assert bad.status_code == 401


def test_buzon_de_desarrollo_guarda_el_codigo_para_las_pruebas_robot():
    client = TestClient(make_app())
    headers = {"X-Internal-Token": TOKEN}
    assert client.post("/internal/v1/notifications/verification-codes", json=BODY, headers=headers).status_code == 202
    outbox = client.get("/internal/v1/dev/outbox", params={"recipient_id": "u-1"}, headers=headers).json()
    assert outbox[-1]["code"] == "482913" and outbox[-1]["channel"] == "email"
    assert client.get("/internal/v1/dev/outbox", params={"recipient_id": "otro"}, headers=headers).json() == []


def test_el_buzon_de_desarrollo_no_se_permite_en_produccion():
    with pytest.raises(RuntimeError):
        make_app("outbox", "production")


def test_sin_proveedor_responde_503_y_sin_buzon_404():
    client = TestClient(make_app(None))
    headers = {"X-Internal-Token": TOKEN}
    assert client.post("/internal/v1/notifications/verification-codes", json=BODY, headers=headers).status_code == 503
    assert client.get("/internal/v1/dev/outbox", headers=headers).status_code == 404


@pytest.mark.parametrize("change", [{"code": "12345"}, {"channel": "sms", "phone": "3001234567"}, {"email": None}])
def test_validaciones(change):
    client = TestClient(make_app())
    response = client.post("/internal/v1/notifications/verification-codes", json={**BODY, **change},
                           headers={"X-Internal-Token": TOKEN})
    assert response.status_code == 422


def test_con_novu_configurado_usa_novu():
    app = make_app("novu")
    assert isinstance(app.state.code_provider, NovuVerificationCodeProvider)
    assert app.state.dev_outbox is None


def message(**change) -> VerificationCodeMessage:
    return VerificationCodeMessage(**{**BODY, **change})


def novu(handler, sms: str | None = "codigo-sms") -> NovuVerificationCodeProvider:
    return NovuVerificationCodeProvider(api_key="key", email_workflow_id="codigo-correo", sms_workflow_id=sms,
                                        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))


@pytest.mark.asyncio
async def test_novu_recibe_el_flujo_el_destino_y_el_codigo():
    seen = {}

    def handler(request):
        seen.update(json.loads(request.content))
        seen["auth"] = request.headers["Authorization"]
        return httpx.Response(201)

    await novu(handler).send_verification_code(message(channel="sms", email=None, phone="+573001234567"))
    assert seen["name"] == "codigo-sms"
    assert seen["to"] == {"subscriberId": "u-1", "phone": "+573001234567"}
    assert seen["payload"] == {"code": "482913", "name": "Carlos", "minutes": 5, "purpose": "login"}
    assert seen["auth"] == "ApiKey key"


@pytest.mark.asyncio
@pytest.mark.parametrize("status,error", [(500, TransientNotificationError), (429, TransientNotificationError),
                                          (400, PermanentNotificationError)])
async def test_novu_clasifica_las_fallas(status, error):
    with pytest.raises(error):
        await novu(lambda r: httpx.Response(status)).send_verification_code(message())


@pytest.mark.asyncio
async def test_novu_sin_flujo_de_sms_o_sin_destino():
    with pytest.raises(PermanentNotificationError):
        await novu(lambda r: httpx.Response(201), sms=None).send_verification_code(
            message(channel="sms", phone="+573001234567"))
    with pytest.raises(PermanentNotificationError):
        await novu(lambda r: httpx.Response(201)).send_verification_code(message(email=None))
    with pytest.raises(TransientNotificationError):
        def down(request):
            raise httpx.ConnectError("down")
        await novu(down).send_verification_code(message())


def test_novu_valida_configuracion():
    with pytest.raises(ValueError):
        NovuVerificationCodeProvider(api_key="", email_workflow_id="x", sms_workflow_id=None)
    with pytest.raises(ValueError):
        NovuVerificationCodeProvider(api_key="k", email_workflow_id="x", sms_workflow_id=None, base_url="https://evil")
