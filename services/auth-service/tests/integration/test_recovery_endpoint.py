"""HU_NTP_03 por HTTP contra PostgreSQL real (migración 0007): enlace, vencimiento, un solo uso y sesiones."""
import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from auth.domain.models.refresh_token import RefreshToken
from auth.domain.models.user import User, UserRole, UserStatus
from auth.infrastructure.persistence.postgres_refresh_token_repository import (
    PostgresRefreshTokenRepository,
)
from auth.infrastructure.persistence.postgres_user_repository import PostgresUserRepository
from auth.infrastructure.security.argon2_password_hasher import Argon2PasswordHasher

pytestmark = pytest.mark.skipif(
    not os.getenv("REGISTRATION_TEST_DATABASE_URL"), reason="Requires a dedicated migrated PostgreSQL test database"
)

SENT: list[tuple[UUID, str, int]] = []
CREATED: list[UUID] = []
TASK = "diagnostico.notifications.password_changed"
ENVIADO = "Si el correo electrónico se encuentra registrado, recibirá un enlace para restablecer su contraseña."
VENCIDO = "El enlace de recuperación no es válido o ya expiró. Solicite uno nuevo."


class CapturingSender:
    def __init__(self, *_: object, **__: object) -> None:
        pass

    async def send_reset_link(self, user, link, minutes) -> None:  # type: ignore[no-untyped-def]
        SENT.append((user.id, link, minutes))


def engine():  # type: ignore[no-untyped-def]
    return create_async_engine(os.environ["REGISTRATION_TEST_DATABASE_URL"])


@pytest.fixture
async def client(monkeypatch) -> AsyncIterator[AsyncClient]:
    monkeypatch.setenv("JWT_SECRET_KEY", "s" * 64)
    monkeypatch.setenv("PUBLIC_WEB_URL", "https://nutriplanta.test/")
    import auth.api.routes.recovery_routes as routes
    from auth.container import Container
    from auth.main import app

    monkeypatch.setattr(routes, "HttpVerificationCodeSender", CapturingSender)
    app.state.container = Container()
    SENT.clear()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://testserver") as http:
        yield http
    await app.state.container.engine().dispose()
    db = engine()
    try:
        async with db.begin() as conn:
            for user_id in CREATED:
                await conn.execute(text("SET LOCAL search_path = procrastinate, pg_catalog"))
                await conn.execute(text("DELETE FROM procrastinate.procrastinate_jobs "
                                        "WHERE task_name = :t AND args->>'user_id' = :u"),
                                   {"t": TASK, "u": str(user_id)})
                await conn.execute(text("DELETE FROM auth.users WHERE id = :u"), {"u": user_id})
    finally:
        await db.dispose()
        CREATED.clear()


async def persona(role: UserRole, email: str | None) -> User:
    db = engine()
    try:
        async with async_sessionmaker(db, expire_on_commit=False)() as session:
            user = User(email=email, full_name="Carlos Ramírez", password_hash=Argon2PasswordHasher().hash("Vieja-Clave1"),
                        username=f"r{uuid4().hex[:12]}", role=role, status=UserStatus.APROBADO)
            await PostgresUserRepository(session).save(user)
            for _ in range(2):
                await PostgresRefreshTokenRepository(session).save(
                    RefreshToken(user_id=user.id, expires_at=datetime.now(UTC) + timedelta(days=7)))
            await session.commit()
    finally:
        await db.dispose()
    CREATED.append(user.id)
    return user


def token(link: str) -> str:
    assert link.startswith("https://nutriplanta.test/restablecer-contrasena#token=")
    return link.split("#token=", 1)[1]


async def test_mismo_mensaje_exista_o_no_la_cuenta(client):
    carlos = await persona(UserRole.AGRICULTOR, f"carlos.{uuid4().hex[:8]}@correo.com")
    sin_correo = await persona(UserRole.AGRICULTOR, None)
    respuestas = [
        await client.post("/api/v1/auth/recuperar", json={"identificador": carlos.email.upper()}),
        await client.post("/api/v1/auth/recuperar", json={"identificador": "nadie.aqui@correo.com"}),
        await client.post("/api/v1/auth/recuperar", json={"identificador": sin_correo.username}),
    ]
    assert {r.status_code for r in respuestas} == {202}
    assert {r.json()["message"] for r in respuestas} == {ENVIADO}
    assert [(u, m) for u, _, m in SENT] == [(carlos.id, 30)]
    vacio = await client.post("/api/v1/auth/recuperar", json={"identificador": ""})
    assert vacio.status_code == 422 and vacio.json()["message"] == "Debe ingresar un correo electrónico."
    malo = await client.post("/api/v1/auth/recuperar", json={"identificador": "carlos@correo"})
    assert malo.json()["fields"] == {"identificador": "El correo electrónico no tiene un formato válido."}


async def test_restablecer_una_sola_vez_y_cerrar_sesiones(client):
    ana = await persona(UserRole.INVESTIGADOR, f"ana.{uuid4().hex[:8]}@universidad.edu.co")
    await client.post("/api/v1/auth/recuperar", json={"identificador": ana.username})
    [(_, link, _)] = SENT
    abierto = await client.post("/api/v1/auth/recuperar/enlace", json={"token": token(link)})
    assert abierto.json() == {"cuenta": ana.email, "plataforma": "web", "message": None}

    debil = await client.post("/api/v1/auth/recuperar/restablecer",
                              json={"token": token(link), "password": "abc", "confirmacion": "abd"})
    assert debil.status_code == 422
    assert debil.json()["fields"] == {"password": "La contraseña no cumple los requisitos mínimos de seguridad.",
                                      "confirmacion": "Las contraseñas no coinciden."}
    listo = await client.post("/api/v1/auth/recuperar/restablecer",
                              json={"token": token(link), "password": "Uva-Isabella7", "confirmacion": "Uva-Isabella7"})
    assert listo.status_code == 200
    assert listo.json()["message"] == "Su contraseña fue restablecida. Ya puede iniciar sesión."

    otra_vez = await client.post("/api/v1/auth/recuperar/enlace", json={"token": token(link)})
    assert otra_vez.status_code == 410 and otra_vez.json()["message"] == VENCIDO

    db = engine()
    try:
        async with db.connect() as conn:
            vivos = (await conn.execute(text(
                "SELECT count(*) FROM auth.refresh_tokens WHERE user_id = :u AND revoked_at IS NULL"),
                {"u": ana.id})).scalar_one()
            clave = (await conn.execute(text("SELECT password_hash FROM auth.users WHERE id = :u"),
                                        {"u": ana.id})).scalar_one()
            en_claro = (await conn.execute(text(
                "SELECT count(*) FROM auth.password_resets WHERE token_hash = :t"), {"t": token(link)})).scalar_one()
            avisos = (await conn.execute(text(
                "SELECT count(*) FROM procrastinate.procrastinate_jobs WHERE task_name = :t "
                "AND args->>'user_id' = :u AND queue_name = 'notifications'"),
                {"t": TASK, "u": str(ana.id)})).scalar_one()
    finally:
        await db.dispose()
    assert vivos == 0 and en_claro == 0 and avisos == 1
    assert Argon2PasswordHasher().verify("Uva-Isabella7", clave)


async def test_enlace_vencido(client):
    carlos = await persona(UserRole.SUPERVISOR, f"sup.{uuid4().hex[:8]}@correo.com")
    await client.post("/api/v1/auth/recuperar", json={"identificador": carlos.email})
    [(_, link, _)] = SENT
    db = engine()
    try:
        async with db.begin() as conn:
            await conn.execute(text(
                "UPDATE auth.password_resets SET created_at = created_at - interval '31 minutes', "
                "expires_at = expires_at - interval '31 minutes' WHERE user_id = :u"), {"u": carlos.id})
    finally:
        await db.dispose()
    vencido = await client.post("/api/v1/auth/recuperar/restablecer",
                                json={"token": token(link), "password": "Uva-Isabella7", "confirmacion": "Uva-Isabella7"})
    assert vencido.status_code == 410 and vencido.json()["message"] == VENCIDO
    raro = await client.post("/api/v1/auth/recuperar/enlace", json={"token": 5})
    assert raro.status_code == 422
    assert raro.json()["message"] == "No fue posible procesar la solicitud de recuperación. Intente nuevamente."
