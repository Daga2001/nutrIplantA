"""Pruebas unitarias de HU_NTP_02: criterios del backlog, A1–A4 y técnicos T4 y T7."""
from datetime import UTC, datetime, timedelta

import pyotp
import pytest
from cryptography.fernet import Fernet

from auth.domain.exceptions.login_exceptions import (
    MSG_EMAIL_FORMAT,
    MSG_FIELDS_MISSING,
    MSG_INVALID,
    MSG_LOCKED,
    MSG_PENDING,
    MSG_PENDING_NO_EMAIL,
    MSG_UNAVAILABLE,
    AccountPendingError,
    AccountUnavailableError,
    ChallengeExpiredError,
    CodeDeliveryError,
    InvalidLoginError,
    LoginEmailFormatError,
    LoginFieldsMissingError,
    LoginLockedError,
    ResendTooSoonError,
    SecondStepMethodUnavailableError,
    VerificationAttemptsExceededError,
    VerificationCodeExpiredError,
    VerificationCodeInvalidError,
)
from auth.domain.models.login import (
    IssuedSession,
    LoginClient,
    LoginOutcome,
    SecondStepMethod,
    SecondStepRequired,
    mask_email,
    mask_phone,
)
from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.repositories.i_login_security import IVerificationCodeSender
from auth.domain.services.login_service import LoginService
from auth.domain.services.session_service import SessionService
from auth.domain.services.token_service import TokenService
from auth.infrastructure.persistence.in_memory_login_security import (
    InMemoryLoginAttemptRepository,
    InMemoryLoginChallengeRepository,
    InMemoryLoginEventRepository,
    NoopTransaction,
)
from auth.infrastructure.persistence.in_memory_refresh_token_repository import (
    InMemoryRefreshTokenRepository,
)
from auth.infrastructure.persistence.in_memory_user_repository import InMemoryUserRepository
from auth.infrastructure.security.totp_service import FernetTotpService

PASSWORD = "Uva-Isabella7"


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 10, 14, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now += timedelta(**kwargs)


class FakeSender(IVerificationCodeSender):
    def __init__(self) -> None:
        self.sent: list[tuple[User, SecondStepMethod, str, int, str]] = []
        self.fail = False

    async def send(self, user: User, method: SecondStepMethod, code: str, minutes: int, purpose: str) -> None:
        if self.fail:
            raise CodeDeliveryError()
        self.sent.append((user, method, code, minutes, purpose))


class Env:
    def __init__(self, fake_hasher) -> None:
        self.clock = Clock()
        self.users = InMemoryUserRepository()
        self.attempts = InMemoryLoginAttemptRepository()
        self.events = InMemoryLoginEventRepository()
        self.challenges = InMemoryLoginChallengeRepository()
        self.refresh = InMemoryRefreshTokenRepository()
        self.sender = FakeSender()
        self.tx = NoopTransaction()
        self.hasher = fake_hasher
        self.totp = FernetTotpService(Fernet.generate_key().decode())
        self.sessions = SessionService(TokenService("k" * 64), self.refresh, self.users, clock=self.clock)
        self.service = LoginService(
            users=self.users, hasher=fake_hasher, attempts=self.attempts, events=self.events,
            challenges=self.challenges, sessions=self.sessions, code_sender=self.sender,
            totp=self.totp, transaction=self.tx, clock=self.clock,
        )

    async def user(self, username: str, role: UserRole, *, email: str | None = None,
                   status: UserStatus = UserStatus.APROBADO, **extra: object) -> User:
        user = User(email=email, full_name="Carlos Ramírez", password_hash=self.hasher.hash(PASSWORD),
                    username=username, role=role, status=status)
        for key, value in extra.items():
            setattr(user, key, value)
        return await self.users.save(user)

    def outcomes(self) -> list[LoginOutcome]:
        return [event[2] for event in self.events.events]


@pytest.fixture
def env(fake_hasher) -> Env:
    return Env(fake_hasher)


# --- Numerales 2 y 3: campos, credenciales y estado ---------------------------------

@pytest.mark.asyncio
@pytest.mark.parametrize("identifier,password", [("", PASSWORD), ("carlos", ""), ("   ", "")])
async def test_campos_vacios_muestran_el_mensaje_del_backlog(env, identifier, password):
    with pytest.raises(LoginFieldsMissingError) as err:
        await env.service.login(identifier, password, LoginClient.APP, False)
    assert err.value.message == MSG_FIELDS_MISSING
    assert env.attempts.states == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("identifier", ["carlos@", "@correo.com", "carlos@correo", "carlos @correo.com"])
async def test_correo_con_formato_no_valido(env, identifier):
    with pytest.raises(LoginEmailFormatError) as err:
        await env.service.login(identifier, PASSWORD, LoginClient.APP, False)
    assert err.value.message == MSG_EMAIL_FORMAT


@pytest.mark.asyncio
async def test_entra_con_nombre_de_usuario_sin_importar_mayusculas(env):
    user = await env.user("carlos.ramirez", UserRole.AGRICULTOR)
    result = await env.service.login("Carlos.Ramirez", PASSWORD, LoginClient.APP, False)
    assert isinstance(result, IssuedSession)
    assert result.user.id == user.id and result.user.role == UserRole.AGRICULTOR
    assert env.outcomes() == [LoginOutcome.SUCCESS]


@pytest.mark.asyncio
async def test_entra_con_correo_sin_importar_mayusculas(env):
    await env.user("ana.rojas", UserRole.INVESTIGADOR, email="ana.rojas@univalle.edu.co")
    result = await env.service.login("  Ana.Rojas@Univalle.edu.co ", PASSWORD, LoginClient.WEB, True)
    assert isinstance(result, IssuedSession)
    assert result.remember is True


@pytest.mark.asyncio
async def test_contrasena_incorrecta_y_usuario_inexistente_dan_el_mismo_mensaje(env):
    await env.user("carlos", UserRole.AGRICULTOR)
    with pytest.raises(InvalidLoginError) as wrong:
        await env.service.login("carlos", "Otra-clave99", LoginClient.APP, False)
    with pytest.raises(InvalidLoginError) as missing:
        await env.service.login("nadie.existe", PASSWORD, LoginClient.APP, False)
    assert wrong.value.message == missing.value.message == MSG_INVALID
    assert wrong.value.hint == missing.value.hint
    # Los fallos quedan confirmados aunque la respuesta sea un error.
    assert env.tx.commits == 2


@pytest.mark.asyncio
async def test_cuenta_pendiente_con_correo(env):
    await env.user("ana", UserRole.INVESTIGADOR, email="ana@u.co", status=UserStatus.PENDIENTE_APROBACION)
    with pytest.raises(AccountPendingError) as err:
        await env.service.login("ana", PASSWORD, LoginClient.WEB, False)
    assert err.value.message == MSG_PENDING
    assert err.value.note is None


@pytest.mark.asyncio
async def test_cuenta_pendiente_sin_correo_usa_el_texto_de_w01b(env):
    await env.user("ana", UserRole.INVESTIGADOR, status=UserStatus.PENDIENTE_APROBACION)
    with pytest.raises(AccountPendingError) as err:
        await env.service.login("ana", PASSWORD, LoginClient.WEB, False)
    assert err.value.message == MSG_PENDING_NO_EMAIL
    assert err.value.note and "no registró un correo" in err.value.note


@pytest.mark.asyncio
async def test_cuenta_pendiente_con_contrasena_incorrecta_no_revela_el_estado(env):
    await env.user("ana", UserRole.INVESTIGADOR, status=UserStatus.PENDIENTE_APROBACION)
    with pytest.raises(InvalidLoginError):
        await env.service.login("ana", "Otra-clave99", LoginClient.WEB, False)


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [UserStatus.RECHAZADO, UserStatus.DESACTIVADO])
async def test_cuenta_rechazada_o_inactiva(env, status):
    await env.user("ana", UserRole.INVESTIGADOR, status=status)
    with pytest.raises(AccountUnavailableError) as err:
        await env.service.login("ana", PASSWORD, LoginClient.WEB, False)
    assert err.value.message == MSG_UNAVAILABLE
    assert env.outcomes() == [LoginOutcome.UNAVAILABLE]


# --- A4: plataforma que no corresponde ----------------------------------------------

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "role,client,hint_word",
    [
        (UserRole.AGRICULTOR, LoginClient.WEB, "app del celular"),
        (UserRole.SUPERVISOR, LoginClient.WEB, "app del celular"),
        (UserRole.INVESTIGADOR, LoginClient.APP, "página web"),
        (UserRole.ADMIN, LoginClient.APP, "página web"),
    ],
)
async def test_plataforma_equivocada_se_trata_como_cuenta_inexistente(env, role, client, hint_word):
    await env.user("persona", role, email="persona@u.co")
    with pytest.raises(InvalidLoginError) as err:
        await env.service.login("persona", PASSWORD, client, False)
    assert err.value.message == MSG_INVALID
    assert hint_word in err.value.hint
    # No se asocia al usuario ni cuenta contra su bloqueo real.
    assert env.events.events[-1][0] is None
    assert not any(key.startswith("user:") for key in env.attempts.states)


# --- Numeral 4.5, A1 y A3: bloqueo de 15 minutos ------------------------------------

@pytest.mark.asyncio
async def test_cinco_fallos_seguidos_bloquean_15_minutos_con_usuario_o_correo(env):
    await env.user("carlos", UserRole.AGRICULTOR, email="carlos@correo.com")
    for identifier in ["carlos", "carlos@correo.com", "CARLOS", "carlos", ]:
        with pytest.raises(InvalidLoginError):
            await env.service.login(identifier, "mala-clave-1", LoginClient.APP, False)
    with pytest.raises(LoginLockedError) as fifth:
        await env.service.login("carlos@correo.com", "mala-clave-1", LoginClient.APP, False)
    assert fifth.value.message == MSG_LOCKED
    assert fifth.value.retry_at == env.clock.now + timedelta(minutes=15)

    # Con la contraseña correcta sigue bloqueado durante los 15 minutos.
    env.clock.advance(minutes=14, seconds=59)
    with pytest.raises(LoginLockedError):
        await env.service.login("carlos", PASSWORD, LoginClient.APP, False)
    env.clock.advance(seconds=1)
    assert isinstance(await env.service.login("carlos", PASSWORD, LoginClient.APP, False), IssuedSession)
    assert env.outcomes().count(LoginOutcome.LOCKED) == 1


@pytest.mark.asyncio
async def test_un_acierto_reinicia_la_cuenta_de_fallos_seguidos(env):
    await env.user("carlos", UserRole.AGRICULTOR)
    for _ in range(4):
        with pytest.raises(InvalidLoginError):
            await env.service.login("carlos", "mala-clave-1", LoginClient.APP, False)
    await env.service.login("carlos", PASSWORD, LoginClient.APP, False)
    for _ in range(4):
        with pytest.raises(InvalidLoginError):
            await env.service.login("carlos", "mala-clave-1", LoginClient.APP, False)


@pytest.mark.asyncio
async def test_el_bloqueo_es_igual_para_cuentas_que_no_existen(env):
    for _ in range(4):
        with pytest.raises(InvalidLoginError):
            await env.service.login("no.existe", "mala-clave-1", LoginClient.APP, False)
    with pytest.raises(LoginLockedError) as err:
        await env.service.login("No.Existe", "mala-clave-1", LoginClient.APP, False)
    assert err.value.message == MSG_LOCKED
    # El identificador escrito no se guarda en claro.
    assert all("no.existe" not in key for key in env.attempts.states)


@pytest.mark.asyncio
async def test_contrasena_de_mas_de_64_caracteres_no_entra(env):
    await env.user("carlos", UserRole.AGRICULTOR)
    with pytest.raises(InvalidLoginError):
        await env.service.login("carlos", PASSWORD + "x" * 64, LoginClient.APP, False)


# --- A2: segundo paso ---------------------------------------------------------------

@pytest.mark.asyncio
async def test_administrador_siempre_pasa_por_el_segundo_paso(env):
    await env.user("diego", UserRole.ADMIN, email="diego.admin@univalle.edu.co")
    result = await env.service.login("diego", PASSWORD, LoginClient.WEB, True)
    assert isinstance(result, SecondStepRequired)
    assert [o.method for o in result.options] == [SecondStepMethod.EMAIL]
    assert result.options[0].destination == "die•••@univalle.edu.co"
    assert env.refresh._tokens == {}


@pytest.mark.asyncio
async def test_segundo_paso_por_correo_de_punta_a_punta(env):
    user = await env.user("diego", UserRole.ADMIN, email="diego@u.co")
    challenge = await env.service.login("diego", PASSWORD, LoginClient.WEB, True)
    assert isinstance(challenge, SecondStepRequired)
    option = await env.service.send_code(challenge.challenge_id, SecondStepMethod.EMAIL)
    assert option.destination == "die•••@u.co"
    sent_user, method, code, minutes, purpose = env.sender.sent[-1]
    assert (sent_user.id, method, minutes, purpose) == (user.id, SecondStepMethod.EMAIL, 5, "login")
    assert len(code) == 6 and code.isdigit()
    # El código no queda en claro.
    assert env.challenges.items[challenge.challenge_id].code_hash != code

    session, client = await env.service.verify(challenge.challenge_id, SecondStepMethod.EMAIL, code)
    assert client == LoginClient.WEB
    # Los administradores siempre tienen 7 días, aunque marquen «Recordarme».
    assert session.remember is False
    assert session.refresh_expires_at - env.clock.now <= timedelta(days=7, seconds=1)
    # Un solo uso.
    with pytest.raises(ChallengeExpiredError):
        await env.service.verify(challenge.challenge_id, SecondStepMethod.EMAIL, code)


@pytest.mark.asyncio
async def test_codigo_vence_a_los_5_minutos(env):
    await env.user("diego", UserRole.ADMIN, email="diego@u.co")
    challenge = await env.service.login("diego", PASSWORD, LoginClient.WEB, False)
    await env.service.send_code(challenge.challenge_id, SecondStepMethod.EMAIL)
    code = env.sender.sent[-1][2]
    env.clock.advance(minutes=5)
    with pytest.raises(VerificationCodeExpiredError):
        await env.service.verify(challenge.challenge_id, SecondStepMethod.EMAIL, code)


@pytest.mark.asyncio
async def test_tres_intentos_por_codigo(env):
    await env.user("diego", UserRole.ADMIN, email="diego@u.co")
    challenge = await env.service.login("diego", PASSWORD, LoginClient.WEB, False)
    await env.service.send_code(challenge.challenge_id, SecondStepMethod.EMAIL)
    code = env.sender.sent[-1][2]
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(2):
        with pytest.raises(VerificationCodeInvalidError):
            await env.service.verify(challenge.challenge_id, SecondStepMethod.EMAIL, wrong)
    with pytest.raises(VerificationAttemptsExceededError):
        await env.service.verify(challenge.challenge_id, SecondStepMethod.EMAIL, wrong)
    with pytest.raises(VerificationAttemptsExceededError):
        await env.service.verify(challenge.challenge_id, SecondStepMethod.EMAIL, code)
    # Con un código nuevo vuelve a tener 3 intentos.
    env.clock.advance(seconds=31)
    await env.service.send_code(challenge.challenge_id, SecondStepMethod.EMAIL)
    session, _ = await env.service.verify(challenge.challenge_id, SecondStepMethod.EMAIL, env.sender.sent[-1][2])
    assert session.access_token


@pytest.mark.asyncio
async def test_reenviar_codigo_espera_30_segundos_y_el_anterior_deja_de_servir(env):
    await env.user("diego", UserRole.ADMIN, email="diego@u.co")
    challenge = await env.service.login("diego", PASSWORD, LoginClient.WEB, False)
    await env.service.send_code(challenge.challenge_id, SecondStepMethod.EMAIL)
    first = env.sender.sent[-1][2]
    env.clock.advance(seconds=10)
    with pytest.raises(ResendTooSoonError) as err:
        await env.service.send_code(challenge.challenge_id, SecondStepMethod.EMAIL)
    assert err.value.retry_after == 21
    env.clock.advance(seconds=20)
    await env.service.send_code(challenge.challenge_id, SecondStepMethod.EMAIL)
    second = env.sender.sent[-1][2]
    if first != second:
        with pytest.raises(VerificationCodeInvalidError):
            await env.service.verify(challenge.challenge_id, SecondStepMethod.EMAIL, first)
    await env.service.verify(challenge.challenge_id, SecondStepMethod.EMAIL, second)


@pytest.mark.asyncio
async def test_maximo_cinco_envios_por_intento(env):
    await env.user("diego", UserRole.ADMIN, email="diego@u.co")
    challenge = await env.service.login("diego", PASSWORD, LoginClient.WEB, False)
    for _ in range(5):
        await env.service.send_code(challenge.challenge_id, SecondStepMethod.EMAIL)
        env.clock.advance(seconds=31)
    with pytest.raises(ChallengeExpiredError):
        await env.service.send_code(challenge.challenge_id, SecondStepMethod.EMAIL)


@pytest.mark.asyncio
async def test_si_falla_el_envio_responde_error(env):
    await env.user("diego", UserRole.ADMIN, email="diego@u.co")
    challenge = await env.service.login("diego", PASSWORD, LoginClient.WEB, False)
    env.sender.fail = True
    with pytest.raises(CodeDeliveryError):
        await env.service.send_code(challenge.challenge_id, SecondStepMethod.EMAIL)


@pytest.mark.asyncio
async def test_sms_solo_si_el_celular_esta_verificado(env):
    await env.user("carlos", UserRole.AGRICULTOR, two_factor_enabled=True, email="c@x.co", phone="+573001234567")
    challenge = await env.service.login("carlos", PASSWORD, LoginClient.APP, False)
    assert [o.method for o in challenge.options] == [SecondStepMethod.EMAIL]
    with pytest.raises(SecondStepMethodUnavailableError):
        await env.service.send_code(challenge.challenge_id, SecondStepMethod.SMS)

    user = await env.users.find_by_username("carlos")
    user.phone_verified_at = env.clock.now
    challenge = await env.service.login("carlos", PASSWORD, LoginClient.APP, False)
    assert [(o.method, o.destination) for o in challenge.options] == [
        (SecondStepMethod.EMAIL, "c•••@x.co"), (SecondStepMethod.SMS, "4567"),
    ]
    await env.service.send_code(challenge.challenge_id, SecondStepMethod.SMS)
    assert env.sender.sent[-1][1] == SecondStepMethod.SMS


@pytest.mark.asyncio
async def test_agricultor_sin_segundo_paso_activado_entra_directo(env):
    await env.user("carlos", UserRole.AGRICULTOR, email="c@x.co")
    assert isinstance(await env.service.login("carlos", PASSWORD, LoginClient.APP, False), IssuedSession)


@pytest.mark.asyncio
async def test_app_de_codigos_sin_correo_ni_celular(env):
    secret, encrypted = env.totp.new_secret()
    await env.user("carlos", UserRole.AGRICULTOR, two_factor_enabled=True,
                   totp_secret_encrypted=encrypted, totp_confirmed_at=env.clock.now)
    challenge = await env.service.login("carlos", PASSWORD, LoginClient.APP, True)
    assert [o.method for o in challenge.options] == [SecondStepMethod.TOTP]
    with pytest.raises(SecondStepMethodUnavailableError):
        await env.service.send_code(challenge.challenge_id, SecondStepMethod.TOTP)
    code = pyotp.TOTP(secret).at(env.clock.now)
    session, client = await env.service.verify(challenge.challenge_id, SecondStepMethod.TOTP, code)
    assert client == LoginClient.APP and session.remember is True
    assert session.refresh_expires_at - env.clock.now > timedelta(days=29)

    # El mismo código no sirve dos veces.
    again = await env.service.login("carlos", PASSWORD, LoginClient.APP, True)
    with pytest.raises(VerificationCodeInvalidError):
        await env.service.verify(again.challenge_id, SecondStepMethod.TOTP, code)


@pytest.mark.asyncio
async def test_app_de_codigos_tres_intentos(env):
    _, encrypted = env.totp.new_secret()
    await env.user("carlos", UserRole.AGRICULTOR, two_factor_enabled=True,
                   totp_secret_encrypted=encrypted, totp_confirmed_at=env.clock.now)
    challenge = await env.service.login("carlos", PASSWORD, LoginClient.APP, False)
    for _ in range(2):
        with pytest.raises(VerificationCodeInvalidError):
            await env.service.verify(challenge.challenge_id, SecondStepMethod.TOTP, "12a456")
    with pytest.raises(VerificationAttemptsExceededError):
        await env.service.verify(challenge.challenge_id, SecondStepMethod.TOTP, "000000")
    assert env.outcomes().count(LoginOutcome.SECOND_STEP_FAILED) == 3


@pytest.mark.asyncio
async def test_el_segundo_paso_vence_a_los_15_minutos(env):
    await env.user("diego", UserRole.ADMIN, email="diego@u.co")
    challenge = await env.service.login("diego", PASSWORD, LoginClient.WEB, False)
    env.clock.advance(minutes=15)
    with pytest.raises(ChallengeExpiredError):
        await env.service.send_code(challenge.challenge_id, SecondStepMethod.EMAIL)


@pytest.mark.asyncio
async def test_si_la_cuenta_se_desactiva_durante_el_segundo_paso_no_entra(env):
    user = await env.user("diego", UserRole.ADMIN, email="diego@u.co")
    challenge = await env.service.login("diego", PASSWORD, LoginClient.WEB, False)
    user.deactivate()
    with pytest.raises(ChallengeExpiredError):
        await env.service.send_code(challenge.challenge_id, SecondStepMethod.EMAIL)


@pytest.mark.asyncio
async def test_administrador_sin_ninguna_forma_configurada(env):
    await env.user("diego", UserRole.ADMIN)
    with pytest.raises(SecondStepMethodUnavailableError):
        await env.service.login("diego", PASSWORD, LoginClient.WEB, False)


def test_mascaras_como_en_el_prototipo():
    assert mask_email("carlos.ramirez@correo.com") == "car•••@correo.com"
    assert mask_phone("+57 300 123 4567") == "4567"
