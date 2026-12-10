"""HU_NTP_03: correo con el enlace (C-01 / C-W01) y «Su contraseña fue cambiada» (C-02 / C-W02)."""
import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from diagnostico.api.routes.internal_notification_routes import router
from diagnostico.config import Settings
from diagnostico.domain.providers.i_password_emails import (
    PasswordChangedNotice,
    PasswordResetLinkMessage,
)
from diagnostico.domain.providers.i_registration_notification_data import NotificationUser
from diagnostico.domain.providers.notification_failures import (
    PermanentNotificationError,
    TransientNotificationError,
)
from diagnostico.domain.services.password_changed_notification_service import (
    PasswordChangedNotificationService,
)
from diagnostico.infrastructure.notifications.code_providers import NovuVerificationCodeProvider
from diagnostico.infrastructure.notifications.novu_password_changed import (
    NovuPasswordChangedProvider,
    fecha_y_hora,
)
from diagnostico.infrastructure.notifications.worker import PASSWORD_CHANGED_TASK, create_worker
from diagnostico.main import configure_code_provider

TOKEN = "i" * 40
LINK = {"recipient_id": "u-1", "recipient_name": "Ana", "email": "ana@universidad.edu.co",
        "link": "https://nutriplanta.test/restablecer-contrasena#token=abc", "expires_minutes": 30}


def make_app(provider: str | None = "outbox") -> FastAPI:
    app = FastAPI()
    app.include_router(router)
    configure_code_provider(app, Settings(
        jwt_secret_key="j" * 40, internal_api_token=TOKEN, notification_provider=provider, app_env="test",
        novu_api_key="key", novu_verification_code_email_workflow_id="codigo-correo",
    ))
    return app


def test_enlace_por_la_conexion_privada_y_buzon_de_desarrollo():
    client = TestClient(make_app())
    path = "/internal/v1/notifications/password-reset-links"
    assert client.post(path, json=LINK).status_code == 401
    headers = {"X-Internal-Token": TOKEN}
    assert client.post(path, json={**LINK, "link": "javascript:alert(1)"}, headers=headers).status_code == 422
    assert client.post(path, json=LINK, headers=headers).status_code == 202
    [guardado] = client.get("/internal/v1/dev/outbox", params={"recipient_id": "u-1"}, headers=headers).json()
    assert guardado["purpose"] == "password_reset" and guardado["link"] == LINK["link"]
    # Con Novu pero sin el flujo del enlace configurado: rechazado (502), sin guardar nada.
    novu = TestClient(make_app("novu"))
    assert novu.post(path, json=LINK, headers=headers).status_code == 502
    assert TestClient(make_app(None)).post(path, json=LINK, headers=headers).status_code == 503


async def test_novu_recibe_el_enlace_y_clasifica_fallas():
    seen: list[dict[str, object]] = []
    status = {"code": 201}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(status["code"])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = NovuVerificationCodeProvider(api_key="k", email_workflow_id="codigo", sms_workflow_id=None,
                                                reset_link_workflow_id="restablecer", client=client)
        await provider.send_password_reset_link(PasswordResetLinkMessage(**LINK))
        assert seen[0]["name"] == "restablecer"
        assert seen[0]["to"] == {"subscriberId": "u-1", "email": "ana@universidad.edu.co"}
        assert seen[0]["payload"] == {"name": "Ana", "link": LINK["link"], "minutes": 30}
        status["code"] = 503
        with pytest.raises(TransientNotificationError):
            await provider.send_password_reset_link(PasswordResetLinkMessage(**LINK))
        status["code"] = 400
        with pytest.raises(PermanentNotificationError):
            await provider.send_password_reset_link(PasswordResetLinkMessage(**LINK))


def test_fecha_como_en_el_prototipo():
    assert fecha_y_hora(datetime(2026, 10, 26, 14, 47, tzinfo=UTC)) == "26 oct. 2026 a las 9:47 a. m."
    assert fecha_y_hora(datetime(2026, 12, 10, 17, 5, tzinfo=UTC)) == "10 dic. 2026 a las 12:05 p. m."


class Data:
    def __init__(self, user: NotificationUser | None) -> None:
        self.user = user

    async def read_user(self, identifier):  # type: ignore[no-untyped-def]
        return self.user


class Provider:
    def __init__(self) -> None:
        self.sent: list[PasswordChangedNotice] = []

    async def password_changed(self, notice: PasswordChangedNotice) -> None:
        self.sent.append(notice)


async def test_aviso_de_contrasena_cambiada_solo_con_correo():
    when = datetime(2026, 12, 10, 14, 0, tzinfo=UTC)
    user = NotificationUser(id=uuid4(), full_name="Carlos Ramírez", email="carlos@correo.com", role="AGRICULTOR",
                            status="APROBADO", created_at=when)
    provider = Provider()
    await PasswordChangedNotificationService(Data(user), provider).deliver(user.id, when)
    assert provider.sent == [PasswordChangedNotice(user.id, "Carlos", "carlos@correo.com", when)]
    sin_correo = NotificationUser(**{**user.__dict__, "email": None})
    await PasswordChangedNotificationService(Data(sin_correo), provider).deliver(user.id, when)
    await PasswordChangedNotificationService(Data(None), provider).deliver(user.id, when)
    await PasswordChangedNotificationService(Data(user), None).deliver(user.id, when)
    assert len(provider.sent) == 1


async def test_novu_aviso_idempotente_y_fallas():
    seen: list[httpx.Request] = []
    status = {"code": 201}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status["code"])

    notice = PasswordChangedNotice(uuid4(), "Ana", "ana@u.edu.co", datetime(2026, 10, 26, 14, 47, tzinfo=UTC))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = NovuPasswordChangedProvider(client, api_key="k", workflow_id="cambiada",
                                               recover_url="https://nutriplanta.test/recuperar")
        await provider.password_changed(notice)
        body = json.loads(seen[0].content)
        assert body["payload"] == {"name": "Ana", "changedAt": "26 oct. 2026 a las 9:47 a. m.",
                                   "recoverUrl": "https://nutriplanta.test/recuperar"}
        assert seen[0].headers["Idempotency-Key"].startswith(f"pc:v1:{notice.user_id}:")
        for code, error in ((429, TransientNotificationError), (500, TransientNotificationError),
                            (400, PermanentNotificationError)):
            status["code"] = code
            with pytest.raises(error):
                await provider.password_changed(notice)
    with pytest.raises(ValueError):
        NovuPasswordChangedProvider(httpx.AsyncClient(), api_key="", workflow_id="x", recover_url="u")


def test_el_worker_registra_la_tarea():
    app = create_worker(conninfo="postgresql://x@localhost/x", data=Data(None), provider=Provider())  # type: ignore[arg-type]
    assert PASSWORD_CHANGED_TASK in app.tasks
