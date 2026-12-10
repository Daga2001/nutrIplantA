"""
HU_NTP_02 de punta a punta por HTTP contra PostgreSQL real (migración 0004).

Cubre los mensajes exactos del backlog, la cookie de la web (T3), los tokens de
la app, el bloqueo guardado en la base (T4), el registro de seguridad (T7), la
pista de plataforma (A4), el segundo paso (A2) y la tolerancia de 30 s.
"""
import os
import re
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pyotp
import pytest
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from auth.domain.models.user import User, UserRole, UserStatus
from auth.infrastructure.persistence.postgres_user_repository import PostgresUserRepository
from auth.infrastructure.security.argon2_password_hasher import Argon2PasswordHasher
from auth.infrastructure.security.totp_service import FernetTotpService

pytestmark = pytest.mark.skipif(
    not os.getenv("REGISTRATION_TEST_DATABASE_URL"), reason="Requires a dedicated migrated PostgreSQL test database"
)

PASSWORD = "Uva-Isabella7"
TOTP_KEY = Fernet.generate_key().decode()
SENT: list[dict[str, object]] = []
CREATED: list[UUID] = []


class CapturingSender:
    def __init__(self, *_: object, **__: object) -> None:
        pass

    async def send(self, user, method, code, minutes, purpose) -> None:  # type: ignore[no-untyped-def]
        SENT.append({"user_id": user.id, "method": method.value, "code": code, "minutes": minutes})


@pytest.fixture
async def client(monkeypatch) -> AsyncIterator[AsyncClient]:
    monkeypatch.setenv("JWT_SECRET_KEY", "j" * 64)
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", TOTP_KEY)
    import auth.api.dependencies as deps
    from auth.container import Container
    from auth.main import app

    monkeypatch.setattr(deps, "HttpVerificationCodeSender", CapturingSender)
    app.state.container = Container()
    SENT.clear()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://testserver") as http:
        yield http
    await app.state.container.engine().dispose()
    # Se borran las cuentas creadas: otras pruebas cuentan los administradores de la base.
    engine = create_async_engine(os.environ["REGISTRATION_TEST_DATABASE_URL"])
    try:
        async with engine.begin() as conn:
            for user_id in CREATED:
                await conn.execute(text("DELETE FROM auth.login_attempts WHERE key = :k"), {"k": f"user:{user_id}"})
                await conn.execute(text("DELETE FROM auth.users WHERE id = :u"), {"u": user_id})
    finally:
        await engine.dispose()
        CREATED.clear()


async def create_user(role: UserRole, *, email: str | None = None, status: UserStatus = UserStatus.APROBADO,
                      **extra: object) -> User:
    engine = create_async_engine(os.environ["REGISTRATION_TEST_DATABASE_URL"])
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            user = User(email=email, full_name="Carlos Ramírez", password_hash=Argon2PasswordHasher().hash(PASSWORD),
                        username=f"u{uuid4().hex[:12]}", role=role, status=status)
            for key, value in extra.items():
                setattr(user, key, value)
            await PostgresUserRepository(session).save(user)
            await session.commit()
            CREATED.append(user.id)
            return user
    finally:
        await engine.dispose()


async def scalar(sql: str, **params: object) -> object:
    engine = create_async_engine(os.environ["REGISTRATION_TEST_DATABASE_URL"])
    try:
        async with engine.connect() as conn:
            return (await conn.execute(text(sql), params)).scalar()
    finally:
        await engine.dispose()


def max_age(cookie: str) -> int:
    return int(re.search(r"max-age=(\d+)", cookie).group(1))  # type: ignore[union-attr]


def login_body(identifier: str, client: str, password: str = PASSWORD, remember: bool = False) -> dict[str, object]:
    return {"identifier": identifier, "password": password, "client": client, "remember": remember}


@pytest.mark.asyncio
async def test_web_entra_y_recibe_cookie_httponly_secure_strict(client):
    user = await create_user(UserRole.INVESTIGADOR, email=f"{uuid4().hex[:8]}@univalle.edu.co")
    response = await client.post("/api/v1/auth/login", json=login_body(user.email.upper(), "web", remember=True))
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "authenticated"
    assert body["message"] == "Inicio de sesión realizado correctamente."
    assert body["refresh_token"] is None
    assert body["user"]["role"] == "INVESTIGADOR"
    cookie = response.headers["set-cookie"].lower()
    for attribute in ("httponly", "secure", "samesite=strict", "path=/api/v1/auth;"):
        assert attribute in cookie
    assert 30 * 86400 - 60 < max_age(cookie) <= 30 * 86400
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-trace-id"]
    assert await scalar(
        "SELECT count(*) FROM auth.login_events WHERE user_id = :u AND outcome = 'success' AND client = 'web'",
        u=user.id,
    ) == 1

    # La cookie llega a /refresh: rota y entrega otro access token.
    refreshed = await client.post("/api/v1/auth/refresh")
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]
    assert "refresh_token=" in refreshed.headers["set-cookie"]

    # Y a /logout: la revoca y la borra.
    logout = await client.post("/api/v1/auth/logout")
    assert logout.json()["message"] == "La sesión ha finalizado correctamente."
    assert 'refresh_token=""' in logout.headers["set-cookie"] or "max-age=0" in logout.headers["set-cookie"].lower()
    client.cookies.clear()
    assert (await client.post("/api/v1/auth/refresh")).status_code == 401


@pytest.mark.asyncio
async def test_app_recibe_los_dos_tokens_en_el_cuerpo(client):
    user = await create_user(UserRole.AGRICULTOR)
    response = await client.post("/api/v1/auth/login", json=login_body(user.username, "app"))
    body = response.json()
    assert response.status_code == 200
    assert body["refresh_token"] and "set-cookie" not in response.headers
    first = body["refresh_token"]

    rotated = await client.post("/api/v1/auth/refresh", json={"refresh_token": first})
    assert rotated.status_code == 200
    second = rotated.json()["refresh_token"]
    assert second != first
    # Tolerancia de 30 s: la respuesta se perdió y la app reintenta con el mismo token.
    retry = await client.post("/api/v1/auth/refresh", json={"refresh_token": first})
    assert retry.json()["refresh_token"] == second

    assert (await client.post("/api/v1/auth/logout", json={"refresh_token": second})).status_code == 200
    assert (await client.post("/api/v1/auth/refresh", json={"refresh_token": second})).status_code == 401


@pytest.mark.asyncio
async def test_mensajes_del_backlog(client):
    empty = await client.post("/api/v1/auth/login", json={"identifier": "", "password": "", "client": "app"})
    assert (empty.status_code, empty.json()["message"]) == (422, "Debe ingresar el correo electrónico y la contraseña.")
    bad_email = await client.post("/api/v1/auth/login", json=login_body("carlos@correo", "app"))
    assert bad_email.json()["message"] == "El correo electrónico no tiene un formato válido."
    wrong = await client.post("/api/v1/auth/login", json=login_body(f"nadie{uuid4().hex[:6]}", "app"))
    assert wrong.status_code == 401
    assert wrong.json()["message"] == "Usuario o contraseña incorrectos."
    assert wrong.json()["hint"] == "Si usted es investigador o administrador, entre desde la página web."
    malformed = await client.post("/api/v1/auth/login", json={"identifier": "x", "password": "y", "client": "tv"})
    assert malformed.json()["message"] == "No fue posible iniciar sesión. Intente nuevamente."


@pytest.mark.asyncio
async def test_plataforma_equivocada_da_el_mismo_mensaje_con_pista(client):
    farmer = await create_user(UserRole.AGRICULTOR)
    response = await client.post("/api/v1/auth/login", json=login_body(farmer.username, "web"))
    assert response.status_code == 401
    assert response.json()["hint"] == "Si usted es agricultor o supervisor, entre desde la app del celular."


@pytest.mark.asyncio
async def test_bloqueo_de_15_minutos_guardado_en_postgres(client):
    user = await create_user(UserRole.SUPERVISOR, email=f"{uuid4().hex[:8]}@correo.com")
    for identifier in [user.username, user.email, user.username, user.email]:
        response = await client.post("/api/v1/auth/login", json=login_body(identifier, "app", password="Mala-clave1"))
        assert response.status_code == 401
    locked = await client.post("/api/v1/auth/login", json=login_body(user.username, "app", password="Mala-clave1"))
    assert locked.status_code == 429
    assert locked.json()["message"] == "Demasiados intentos fallidos. Intente de nuevo en 15 minutos."
    retry_at = datetime.fromisoformat(locked.json()["retry_at"])
    assert 14 * 60 < (retry_at - datetime.now(UTC)).total_seconds() <= 15 * 60
    assert 0 < int(locked.headers["retry-after"]) <= 900
    still = await client.post("/api/v1/auth/login", json=login_body(user.username, "app"))
    assert still.status_code == 429
    assert await scalar(
        "SELECT count(*) FROM auth.login_events WHERE user_id = :u AND outcome = 'invalid_credentials'", u=user.id
    ) == 5
    assert await scalar("SELECT locked_until IS NOT NULL FROM auth.login_attempts WHERE key = :k", k=f"user:{user.id}")


@pytest.mark.asyncio
async def test_pendiente_y_rechazada(client):
    pending = await create_user(UserRole.INVESTIGADOR, status=UserStatus.PENDIENTE_APROBACION)
    response = await client.post("/api/v1/auth/login", json=login_body(pending.username, "web"))
    assert response.status_code == 403
    assert response.json()["error"] == "account_pending"
    assert response.json()["note"].startswith("Usted no registró un correo")
    rejected = await create_user(UserRole.INVESTIGADOR, status=UserStatus.RECHAZADO)
    response = await client.post("/api/v1/auth/login", json=login_body(rejected.username, "web"))
    assert response.json()["message"] == "La cuenta no se encuentra disponible."


@pytest.mark.asyncio
async def test_administrador_con_codigo_por_correo(client):
    admin = await create_user(UserRole.ADMIN, email=f"admin{uuid4().hex[:6]}@univalle.edu.co")
    first = await client.post("/api/v1/auth/login", json=login_body(admin.username, "web", remember=True))
    assert first.status_code == 200
    step = first.json()
    assert step["status"] == "second_step_required" and step["default_method"] == "email"
    assert step["methods"][0]["destination"].startswith(admin.email[:3] + "•••@")
    assert "set-cookie" not in first.headers

    sent = await client.post("/api/v1/auth/login/second-step/code",
                             json={"challenge_id": step["challenge_id"], "method": "email"})
    assert sent.status_code == 200
    assert sent.json()["resend_after"] == 30
    code = SENT[-1]["code"]
    assert SENT[-1]["minutes"] == 5
    assert await scalar("SELECT code_hash <> :c FROM auth.login_challenges WHERE id = :i",
                        c=code, i=UUID(step["challenge_id"]))

    too_soon = await client.post("/api/v1/auth/login/second-step/code",
                                 json={"challenge_id": step["challenge_id"], "method": "email"})
    assert too_soon.status_code == 429 and too_soon.json()["error"] == "resend_too_soon"

    wrong = await client.post("/api/v1/auth/login/second-step/verify",
                              json={"challenge_id": step["challenge_id"], "method": "email", "code": "12345"})
    assert wrong.json()["message"] == "El código de verificación no es válido."
    assert await scalar("SELECT failed_attempts FROM auth.login_challenges WHERE id = :i",
                        i=UUID(step["challenge_id"])) == 1

    ok = await client.post("/api/v1/auth/login/second-step/verify",
                           json={"challenge_id": step["challenge_id"], "method": "email", "code": code})
    assert ok.status_code == 200
    assert ok.json()["user"]["role"] == "ADMIN"
    # Administrador: 7 días aunque marque «Recordarme».
    assert 7 * 86400 - 60 < max_age(ok.headers["set-cookie"].lower()) <= 7 * 86400


@pytest.mark.asyncio
async def test_app_de_codigos(client):
    totp = FernetTotpService(TOTP_KEY)
    secret, encrypted = totp.new_secret()
    user = await create_user(UserRole.AGRICULTOR, two_factor_enabled=True, totp_secret_encrypted=encrypted,
                             totp_confirmed_at=datetime.now(UTC))
    step = (await client.post("/api/v1/auth/login", json=login_body(user.username, "app"))).json()
    assert step["methods"] == [{"method": "totp", "destination": None}]
    ok = await client.post("/api/v1/auth/login/second-step/verify", json={
        "challenge_id": step["challenge_id"], "method": "totp", "code": pyotp.TOTP(secret).now(),
    })
    assert ok.status_code == 200 and ok.json()["refresh_token"]


@pytest.mark.asyncio
async def test_segundo_paso_inexistente(client):
    response = await client.post("/api/v1/auth/login/second-step/code",
                                 json={"challenge_id": str(uuid4()), "method": "email"})
    assert response.status_code == 401
    assert response.json()["message"] == "No fue posible iniciar sesión. Intente nuevamente."


@pytest.mark.asyncio
async def test_hu04_sesiones_independientes(client):
    """HU_NTP_04 T3: cerrar la sesión en un navegador no cierra la de otro."""
    user = await create_user(UserRole.INVESTIGADOR)
    first_browser = await client.post("/api/v1/auth/login", json=login_body(user.username, "web"))
    assert first_browser.status_code == 200
    web_cookie = client.cookies.get("refresh_token")
    client.cookies.clear()
    second = await client.post("/api/v1/auth/login", json=login_body(user.username, "web"))
    assert second.status_code == 200
    assert (await client.post("/api/v1/auth/logout")).status_code == 200
    client.cookies.clear()
    client.cookies.set("refresh_token", web_cookie, path="/api/v1/auth")
    assert (await client.post("/api/v1/auth/refresh")).status_code == 200


@pytest.mark.asyncio
async def test_hu04_error_tecnico_al_cerrar_sesion(client, monkeypatch):
    from auth.domain.services.session_service import SessionService

    async def broken(self, jti):  # type: ignore[no-untyped-def]
        raise RuntimeError("db down")

    monkeypatch.setattr(SessionService, "logout", broken)
    from auth.main import app

    async with AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="https://testserver") as http:
        response = await http.post("/api/v1/auth/logout", json={"refresh_token": str(uuid4())})
    assert response.status_code == 500
    assert response.json()["message"] == "No fue posible cerrar la sesión. Intente nuevamente."
