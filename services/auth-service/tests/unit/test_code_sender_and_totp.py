"""Envío de códigos por la conexión privada (ADR-12) y app de códigos cifrada."""
import json
from datetime import UTC, datetime, timedelta

import httpx
import pyotp
import pytest
from cryptography.fernet import Fernet

from auth.domain.exceptions.login_exceptions import CodeDeliveryError
from auth.domain.models.login import SecondStepMethod
from auth.domain.models.user import User, UserRole, UserStatus
from auth.infrastructure.notifications.http_code_sender import PATH, HttpVerificationCodeSender
from auth.infrastructure.security.totp_service import FernetTotpService

TOKEN = "t" * 40


def user(**extra) -> User:
    u = User(email="carlos@correo.com", full_name="Carlos Ramírez", password_hash="x", username="carlos",
             role=UserRole.AGRICULTOR, status=UserStatus.APROBADO)
    for key, value in extra.items():
        setattr(u, key, value)
    return u


def sender(handler) -> HttpVerificationCodeSender:
    return HttpVerificationCodeSender("http://diagnostico:8000/", TOKEN,
                                      httpx.AsyncClient(transport=httpx.MockTransport(handler)))


@pytest.mark.asyncio
async def test_envia_por_correo_con_token_interno_y_sin_datos_de_mas():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["token"] = request.headers["X-Internal-Token"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(202)

    await sender(handler).send(user(phone="+573001234567"), SecondStepMethod.EMAIL, "482913", 5, "login")
    assert seen["url"] == "http://diagnostico:8000" + PATH
    assert seen["token"] == TOKEN
    assert seen["body"] == {
        "purpose": "login", "channel": "email", "recipient_id": seen["body"]["recipient_id"],
        "recipient_name": "Carlos", "email": "carlos@correo.com", "phone": None,
        "code": "482913", "expires_minutes": 5,
    }


@pytest.mark.asyncio
async def test_sms_solo_con_celular_verificado():
    calls = []

    def handler(request):
        calls.append(json.loads(request.content))
        return httpx.Response(202)

    with pytest.raises(CodeDeliveryError):
        await sender(handler).send(user(phone="+573001234567"), SecondStepMethod.SMS, "1", 5, "login")
    verified = user(phone="+573001234567", phone_verified_at=datetime.now(UTC))
    await sender(handler).send(verified, SecondStepMethod.SMS, "482913", 5, "login")
    assert calls[-1]["phone"] == "+573001234567" and calls[-1]["email"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize("handler", [
    lambda request: httpx.Response(500),
    lambda request: (_ for _ in ()).throw(httpx.ConnectError("down")),
])
async def test_fallas_del_servicio_de_notificaciones(handler):
    with pytest.raises(CodeDeliveryError):
        await sender(handler).send(user(), SecondStepMethod.EMAIL, "482913", 5, "login")


@pytest.mark.asyncio
async def test_sin_configuracion_o_sin_correo_no_envia():
    with pytest.raises(CodeDeliveryError):
        await HttpVerificationCodeSender(None, None).send(user(), SecondStepMethod.EMAIL, "1", 5, "login")
    with pytest.raises(CodeDeliveryError):
        await sender(lambda r: httpx.Response(202)).send(user(email=None), SecondStepMethod.EMAIL, "1", 5, "login")


def test_totp_acepta_el_intervalo_actual_y_el_anterior_una_sola_vez():
    service = FernetTotpService(Fernet.generate_key().decode())
    secret, encrypted = service.new_secret()
    assert secret not in encrypted
    now = datetime(2026, 12, 10, 14, 0, 15, tzinfo=UTC)
    totp = pyotp.TOTP(secret)
    current = service.verify(encrypted, totp.at(now), now, None)
    assert current is not None
    assert service.verify(encrypted, totp.at(now), now, current) is None
    previous = totp.at(now - timedelta(seconds=30))
    assert service.verify(encrypted, previous, now, None) == current - 1
    assert service.verify(encrypted, totp.at(now - timedelta(seconds=90)), now, None) is None
    assert service.verify("no-es-fernet", totp.at(now), now, None) is None
    assert "issuer=NutrI-PlantA" in service.provisioning_uri(secret, "carlos")
