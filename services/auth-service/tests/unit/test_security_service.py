"""HU_NTP_05, parte de seguridad de Mi perfil: celular por SMS, dos pasos y app de códigos."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pyotp
import pytest
from cryptography.fernet import Fernet

from auth.domain.exceptions.login_exceptions import CodeDeliveryError
from auth.domain.exceptions.security_exceptions import (
    MSG_ADMIN_ALWAYS,
    MSG_CODE_ATTEMPTS,
    MSG_CODE_DELIVERY,
    MSG_CODE_EXPIRED,
    MSG_CODE_INVALID,
    MSG_NO_METHOD,
    MSG_PHONE_FORMAT,
    MSG_TOTP_NOT_STARTED,
    SecurityDeliveryError,
    SecurityError,
    SecurityForbiddenError,
    SecurityWaitError,
)
from auth.domain.models.security import TotpSetup, normalize_phone
from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.repositories.i_security import IPhoneCodeSender
from auth.domain.services.security_service import SecurityService
from auth.infrastructure.persistence.in_memory_login_security import NoopTransaction
from auth.infrastructure.persistence.in_memory_user_repository import InMemoryUserRepository
from auth.infrastructure.persistence.phone_check_repository import InMemoryPhoneCheckRepository
from auth.infrastructure.security.argon2_password_hasher import Argon2PasswordHasher
from auth.infrastructure.security.totp_service import FernetTotpService


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 10, 14, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


class Sender(IPhoneCodeSender):
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []
        self.fail = False

    async def send_phone_check(self, user: User, phone: str, code: str, minutes: int) -> None:
        if self.fail:
            raise CodeDeliveryError()
        assert minutes == 5
        self.sent.append((phone, code))


def persona(role=UserRole.AGRICULTOR, email=None) -> User:
    return User(email=email, full_name="Carlos Ramírez", password_hash="x", role=role,
                status=UserStatus.APROBADO, username=f"u{uuid4().hex[:6]}")


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def env(clock):
    users = InMemoryUserRepository()
    sender = Sender()
    totp = FernetTotpService(Fernet.generate_key().decode())
    service = SecurityService(users, InMemoryPhoneCheckRepository(), Argon2PasswordHasher(), sender, totp,
                              NoopTransaction(), clock)
    return users, sender, service


def test_normaliza_celulares_colombianos():
    assert normalize_phone("300 123 4567") == "+573001234567"
    assert normalize_phone("+57 310-555-0192") == "+573105550192"
    assert [normalize_phone(x) for x in ("123", "2001234567", "30012345678", "")] == [None] * 4
    assert TotpSetup("JBSWY3DPEHPK3PXP", "otpauth://x").grouped == "JBSW Y3DP EHPK 3PXP"


async def test_comprueba_el_celular_con_el_codigo_y_lo_ofrece_para_dos_pasos(env, clock):
    users, sender, service = env
    user = await users.save(persona())
    resumen = await service.summary(user.id)
    assert (resumen.two_factor_enabled, resumen.has_method) == (False, False)
    with pytest.raises(SecurityError) as exc:
        await service.set_two_factor(user.id, True)
    assert exc.value.message == MSG_NO_METHOD

    assert await service.send_phone_code(user.id, "300 123 4567") == ("4567", 30)
    with pytest.raises(SecurityWaitError):
        await service.send_phone_code(user.id, "300 123 4567")
    [(telefono, codigo)] = sender.sent
    assert telefono == "+573001234567"
    resumen = await service.verify_phone(user.id, "3001234567", codigo)
    assert resumen.phone_last4 == "4567"
    with pytest.raises(SecurityError) as usado:
        await service.verify_phone(user.id, "3001234567", codigo)
    assert usado.value.message == MSG_CODE_INVALID  # un solo uso
    assert (await service.set_two_factor(user.id, True)).two_factor_enabled
    assert (await users.find_by_id(user.id)).requires_second_step()
    assert not (await service.set_two_factor(user.id, False)).two_factor_enabled


@pytest.mark.parametrize("celular", ["123", "", "2001234567"])
async def test_celular_mal_escrito(env, celular):
    users, _, service = env
    user = await users.save(persona())
    with pytest.raises(SecurityError) as exc:
        await service.send_phone_code(user.id, celular)
    assert (exc.value.message, exc.value.field) == (MSG_PHONE_FORMAT, "celular")


async def test_codigo_vencido_otro_celular_y_tres_intentos(env, clock):
    users, sender, service = env
    user = await users.save(persona())
    await service.send_phone_code(user.id, "3001234567")
    _, codigo = sender.sent[-1]
    with pytest.raises(SecurityError) as otro:
        await service.verify_phone(user.id, "3109998877", codigo)
    assert otro.value.message == MSG_CODE_INVALID
    for esperado in (MSG_CODE_INVALID, MSG_CODE_INVALID, MSG_CODE_ATTEMPTS):
        with pytest.raises(SecurityError) as exc:
            await service.verify_phone(user.id, "3001234567", "000000" if codigo != "000000" else "111111")
        assert exc.value.message == esperado
    with pytest.raises(SecurityError) as bloqueado:
        await service.verify_phone(user.id, "3001234567", codigo)
    assert bloqueado.value.message == MSG_CODE_ATTEMPTS

    clock.now += timedelta(seconds=31)
    await service.send_phone_code(user.id, "3001234567")
    _, nuevo = sender.sent[-1]
    clock.now += timedelta(minutes=5)
    with pytest.raises(SecurityError) as vencido:
        await service.verify_phone(user.id, "3001234567", nuevo)
    assert vencido.value.message == MSG_CODE_EXPIRED


async def test_si_el_sms_no_sale_lo_dice(env):
    users, sender, service = env
    user = await users.save(persona())
    sender.fail = True
    with pytest.raises(SecurityDeliveryError) as exc:
        await service.send_phone_code(user.id, "3001234567")
    assert exc.value.message == MSG_CODE_DELIVERY


async def test_administrador_siempre_activa(env):
    users, _, service = env
    admin = await users.save(persona(UserRole.ADMIN, "diego@universidad.edu.co"))
    resumen = await service.summary(admin.id)
    assert (resumen.two_factor_enabled, resumen.always_on) == (True, True)
    with pytest.raises(SecurityForbiddenError) as exc:
        await service.set_two_factor(admin.id, False)
    assert exc.value.message == MSG_ADMIN_ALWAYS
    assert (await service.set_two_factor(admin.id, True)).always_on


async def test_con_correo_ya_puede_activar_dos_pasos(env):
    users, _, service = env
    user = await users.save(persona(UserRole.INVESTIGADOR, "ana@universidad.edu.co"))
    assert (await service.set_two_factor(user.id, True)).two_factor_enabled


async def test_app_de_codigos_se_activa_con_un_codigo_correcto(env, clock):
    users, _, service = env
    user = await users.save(persona())
    with pytest.raises(SecurityError) as sin_empezar:
        await service.activate_totp(user.id, "123456")
    assert sin_empezar.value.message == MSG_TOTP_NOT_STARTED
    setup = await service.start_totp(user.id)
    assert setup.uri.startswith("otpauth://totp/") and "NutrI-PlantA" in setup.uri.replace("%20", " ")
    guardado = await users.find_by_id(user.id)
    assert guardado.totp_pending_secret_encrypted and setup.secret not in guardado.totp_pending_secret_encrypted
    # Si la pantalla la pide otra vez antes de activarla, recibe la misma clave.
    assert (await service.start_totp(user.id)).secret == setup.secret
    with pytest.raises(SecurityError) as malo:
        await service.activate_totp(user.id, "12345x")
    assert malo.value.message == MSG_CODE_INVALID
    codigo = pyotp.TOTP(setup.secret).at(clock.now)
    resumen = await service.activate_totp(user.id, codigo)
    assert resumen.totp_configured and resumen.has_method
    activo = await users.find_by_id(user.id)
    assert activo.has_totp and activo.totp_pending_secret_encrypted is None and activo.totp_last_step is not None
    # Configurarla de nuevo (celular nuevo) da una clave nueva.
    assert (await service.start_totp(user.id)).secret != setup.secret


async def test_cuentas_que_no_pueden_entrar_no_cambian_nada(env):
    users, _, service = env
    pendiente = persona()
    pendiente.status = UserStatus.PENDIENTE_APROBACION
    await users.save(pendiente)
    with pytest.raises(SecurityForbiddenError):
        await service.summary(pendiente.id)
    with pytest.raises(SecurityForbiddenError):
        await service.summary(uuid4())
