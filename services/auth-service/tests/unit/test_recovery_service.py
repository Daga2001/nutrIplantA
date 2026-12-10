"""HU_NTP_03: recuperar la contraseña con un enlace de 30 minutos y un solo uso."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from auth.domain.exceptions.recovery_exceptions import (
    MSG_EMAIL_FORMAT,
    MSG_IDENTIFIER_MISSING,
    MSG_LINK_INVALID,
    MSG_PASSWORD_MISMATCH,
    MSG_PASSWORD_RULES,
    RecoveryError,
    RecoveryLinkInvalidError,
)
from auth.domain.models.recovery import hash_token
from auth.domain.models.refresh_token import RefreshToken
from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.services.recovery_service import RecoveryService
from auth.infrastructure.notifications.password_changed_queue import InMemoryPasswordChangedQueue
from auth.infrastructure.persistence.in_memory_login_security import InMemoryLoginAttemptRepository
from auth.infrastructure.persistence.in_memory_refresh_token_repository import (
    InMemoryRefreshTokenRepository,
)
from auth.infrastructure.persistence.in_memory_user_repository import InMemoryUserRepository
from auth.infrastructure.persistence.password_reset_repository import (
    InMemoryPasswordResetRepository,
)
from auth.infrastructure.security.argon2_password_hasher import Argon2PasswordHasher

URL = "https://nutriplanta.test/restablecer-contrasena"


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 10, 14, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


def persona(role=UserRole.AGRICULTOR, email="carlos@correo.com", status=UserStatus.APROBADO) -> User:
    return User(email=email, full_name="Carlos Ramírez", password_hash="x", role=role, status=status,
                username=f"carlos.{uuid4().hex[:6]}")


@pytest.fixture
def env():
    class Env:
        clock = Clock()
        users = InMemoryUserRepository()
        resets = InMemoryPasswordResetRepository()
        refresh = InMemoryRefreshTokenRepository()
        attempts = InMemoryLoginAttemptRepository()
        queue = InMemoryPasswordChangedQueue()
        hasher = Argon2PasswordHasher()

    e = Env()
    e.service = RecoveryService(users=e.users, resets=e.resets, refresh_tokens=e.refresh, attempts=e.attempts,
                                hasher=e.hasher, changed_queue=e.queue, reset_url=URL, clock=e.clock)
    return e


def token_of(link: str) -> str:
    assert link.startswith(URL + "#token=")
    return link.split("#token=", 1)[1]


async def test_validacion_del_campo(env) -> None:
    with pytest.raises(RecoveryError) as vacio:
        await env.service.request("   ")
    assert vacio.value.message == MSG_IDENTIFIER_MISSING
    with pytest.raises(RecoveryError) as mal:
        await env.service.request("carlos@correo")
    assert mal.value.message == MSG_EMAIL_FORMAT
    assert mal.value.fields == {"identificador": MSG_EMAIL_FORMAT}


async def test_por_correo_o_por_usuario_y_sin_enlace_si_no_aplica(env) -> None:
    carlos = await env.users.save(persona())
    por_correo = await env.service.request("CARLOS@correo.com")
    assert por_correo is not None and por_correo.user.id == carlos.id and por_correo.minutes == 30
    env.clock.now += timedelta(minutes=2)
    por_usuario = await env.service.request(carlos.username)
    assert por_usuario is not None
    # Cuenta inexistente, sin correo, rechazada o desactivada: no se envía nada (mismo mensaje en la ruta).
    sin_correo = await env.users.save(persona(email=None))
    rechazada = await env.users.save(persona(email="r@correo.com", status=UserStatus.RECHAZADO))
    for identificador in ("nadie@correo.com", "no.existe", sin_correo.username, rechazada.username):
        assert await env.service.request(identificador) is None


async def test_un_enlace_por_minuto_y_solo_sirve_el_ultimo(env) -> None:
    carlos = await env.users.save(persona())
    primero = await env.service.request(carlos.username)
    assert await env.service.request(carlos.username) is None  # menos de 60 s
    env.clock.now += timedelta(seconds=61)
    segundo = await env.service.request(carlos.username)
    assert primero and segundo
    with pytest.raises(RecoveryLinkInvalidError):
        await env.service.check(token_of(primero.link))
    info = await env.service.check(token_of(segundo.link))
    assert info.account == "carlos@correo.com" and info.platform == "app"
    # Solo el hash queda guardado.
    assert all(r.token_hash != token_of(segundo.link) for r in env.resets.resets)
    assert env.resets.resets[-1].token_hash == hash_token(token_of(segundo.link))


async def test_enlace_vencido_a_los_30_minutos(env) -> None:
    ana = await env.users.save(persona(role=UserRole.INVESTIGADOR, email="ana@u.edu.co"))
    enviado = await env.service.request("ana@u.edu.co")
    assert enviado
    env.clock.now += timedelta(minutes=29, seconds=59)
    assert (await env.service.check(token_of(enviado.link))).platform == "web"
    env.clock.now += timedelta(seconds=1)
    with pytest.raises(RecoveryLinkInvalidError) as vencido:
        await env.service.check(token_of(enviado.link))
    assert vencido.value.message == MSG_LINK_INVALID and vencido.value.status == 410
    assert ana.password_hash == "x"


async def test_reglas_de_la_contrasena(env) -> None:
    carlos = await env.users.save(persona())
    enviado = await env.service.request(carlos.username)
    assert enviado
    token = token_of(enviado.link)
    with pytest.raises(RecoveryError) as debil:
        await env.service.reset(token, "corta", "otra")
    assert debil.value.fields == {"password": MSG_PASSWORD_RULES, "confirmacion": MSG_PASSWORD_MISMATCH}
    with pytest.raises(RecoveryError) as distinta:
        await env.service.reset(token, "Uva-Isabella7", "Uva-Isabella8")
    assert distinta.value.message == MSG_PASSWORD_MISMATCH
    # Un error de los campos no gasta el enlace.
    assert (await env.service.check(token)).account == "carlos@correo.com"


async def test_restablecer_cierra_sesiones_quita_bloqueo_y_avisa(env) -> None:
    carlos = await env.users.save(persona())
    for _ in range(2):
        await env.refresh.save(RefreshToken(user_id=carlos.id, expires_at=env.clock.now + timedelta(days=7)))
    await env.attempts.register_failure(f"user:{carlos.id}", env.clock.now, 5, env.clock.now + timedelta(minutes=15))
    enviado = await env.service.request(carlos.username)
    assert enviado
    info = await env.service.reset(token_of(enviado.link), "Uva-Isabella7", "Uva-Isabella7")
    assert info.platform == "app"
    guardado = await env.users.find_by_id(carlos.id)
    assert guardado and env.hasher.verify("Uva-Isabella7", guardado.password_hash)
    assert await env.refresh.find_active_by_user(carlos.id) == []
    assert (await env.attempts.get(f"user:{carlos.id}")).failed_count == 0
    assert env.queue.jobs == [(carlos.id, env.clock.now)]
    # El enlace sirve una sola vez.
    with pytest.raises(RecoveryLinkInvalidError):
        await env.service.reset(token_of(enviado.link), "Otra-Clave8", "Otra-Clave8")


async def test_tokens_raros(env) -> None:
    for token in ("", "x" * 129, "no-existe"):
        with pytest.raises(RecoveryLinkInvalidError):
            await env.service.check(token)
