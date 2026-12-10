"""HU_NTP_05 (seguridad de Mi perfil) por HTTP contra PostgreSQL real (migración 0006)."""
import os
from collections.abc import AsyncIterator
from uuid import UUID, uuid4

import pyotp
import pytest
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.services.token_service import TokenService
from auth.infrastructure.persistence.postgres_user_repository import PostgresUserRepository

pytestmark = pytest.mark.skipif(
    not os.getenv("REGISTRATION_TEST_DATABASE_URL"), reason="Requires a dedicated migrated PostgreSQL test database"
)

SECRET = "s" * 64
SENT: list[tuple[str, str]] = []
CREATED: list[UUID] = []


class CapturingSender:
    def __init__(self, *_: object, **__: object) -> None:
        pass

    async def send_phone_check(self, user, phone, code, minutes) -> None:  # type: ignore[no-untyped-def]
        SENT.append((phone, code))


@pytest.fixture
async def client(monkeypatch) -> AsyncIterator[AsyncClient]:
    monkeypatch.setenv("JWT_SECRET_KEY", SECRET)
    monkeypatch.setenv("TOTP_ENCRYPTION_KEY", Fernet.generate_key().decode())
    import auth.api.routes.security_routes as routes
    from auth.container import Container
    from auth.main import app

    monkeypatch.setattr(routes, "HttpVerificationCodeSender", CapturingSender)
    app.state.container = Container()
    SENT.clear()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://testserver") as http:
        yield http
    await app.state.container.engine().dispose()
    engine = create_async_engine(os.environ["REGISTRATION_TEST_DATABASE_URL"])
    try:
        async with engine.begin() as conn:
            for user_id in CREATED:
                await conn.execute(text("DELETE FROM auth.users WHERE id = :u"), {"u": user_id})
    finally:
        await engine.dispose()
        CREATED.clear()


async def user_with_token(role: UserRole, email: str | None = None) -> tuple[User, dict[str, str]]:
    engine = create_async_engine(os.environ["REGISTRATION_TEST_DATABASE_URL"])
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            user = User(email=email, full_name="Laura Méndez", password_hash="x", username=f"u{uuid4().hex[:12]}",
                        role=role, status=UserStatus.APROBADO)
            await PostgresUserRepository(session).save(user)
            await session.commit()
    finally:
        await engine.dispose()
    CREATED.append(user.id)
    token = TokenService(secret_key=SECRET).create_access_token(user)
    return user, {"Authorization": f"Bearer {token}"}


async def test_celular_dos_pasos_y_app_de_codigos(client):
    user, headers = await user_with_token(UserRole.SUPERVISOR)
    estado = (await client.get("/api/v1/auth/me/seguridad", headers=headers)).json()
    assert estado == {"dos_pasos": False, "siempre_activa": False, "correo": False, "celular": None,
                      "app_codigos": False, "message": None}
    sin_forma = await client.put("/api/v1/auth/me/seguridad/dos-pasos", headers=headers, json={"activo": True})
    assert sin_forma.status_code == 422 and sin_forma.json()["field"] == "dos_pasos"

    enviado = await client.post("/api/v1/auth/me/celular/codigo", headers=headers, json={"celular": "300 123 4567"})
    assert enviado.json() == {
        "message": "Listo. Le enviamos el código por mensaje de texto al celular terminado en 4567.", "reenviar_en": 30}
    espere = await client.post("/api/v1/auth/me/celular/codigo", headers=headers, json={"celular": "3001234567"})
    assert espere.status_code == 429 and espere.json()["retry_after"] > 0
    [(telefono, codigo)] = SENT
    assert telefono == "+573001234567"
    malo = await client.post("/api/v1/auth/me/celular/verificar", headers=headers,
                             json={"celular": "3001234567", "codigo": "000000" if codigo != "000000" else "111111"})
    assert malo.json()["message"] == "El código de verificación no es válido."
    bueno = await client.post("/api/v1/auth/me/celular/verificar", headers=headers,
                              json={"celular": "3001234567", "codigo": codigo})
    assert bueno.json()["celular"] == "4567"
    assert bueno.json()["message"] == "La información del perfil fue actualizada correctamente."
    activo = await client.put("/api/v1/auth/me/seguridad/dos-pasos", headers=headers, json={"activo": True})
    assert activo.json()["dos_pasos"] is True

    # La pantalla puede pedir la clave dos veces a la vez: las dos respuestas traen la misma.
    import asyncio

    primera, segunda = await asyncio.gather(
        client.post("/api/v1/auth/me/app-codigos", headers=headers),
        client.post("/api/v1/auth/me/app-codigos", headers=headers),
    )
    assert primera.json()["clave"] == segunda.json()["clave"]
    app_codigos = (await client.post("/api/v1/auth/me/app-codigos", headers=headers)).json()
    assert app_codigos["clave"] == primera.json()["clave"]
    assert app_codigos["qr"].startswith("data:image/png;base64,")
    clave = app_codigos["clave"].replace(" ", "")
    listo = await client.post("/api/v1/auth/me/app-codigos/activar", headers=headers,
                              json={"codigo": pyotp.TOTP(clave).now()})
    assert listo.json()["app_codigos"] is True

    engine = create_async_engine(os.environ["REGISTRATION_TEST_DATABASE_URL"])
    try:
        async with engine.connect() as conn:
            fila = (await conn.execute(text(
                "SELECT phone, phone_verified_at IS NOT NULL, two_factor_enabled, totp_secret_encrypted, "
                "totp_pending_secret_encrypted FROM auth.users WHERE id = :u"), {"u": user.id})).one()
    finally:
        await engine.dispose()
    assert fila[0:3] == ("+573001234567", True, True)
    assert clave not in fila[3] and fila[4] is None  # la clave queda cifrada


async def test_administrador_y_sin_token(client):
    _, headers = await user_with_token(UserRole.ADMIN, "diego@universidad.edu.co")
    estado = (await client.get("/api/v1/auth/me/seguridad", headers=headers)).json()
    assert (estado["dos_pasos"], estado["siempre_activa"], estado["correo"]) == (True, True, True)
    apagar = await client.put("/api/v1/auth/me/seguridad/dos-pasos", headers=headers, json={"activo": False})
    assert apagar.status_code == 403
    assert apagar.json()["message"].startswith("Para los administradores no se puede deshabilitar")
    assert (await client.get("/api/v1/auth/me/seguridad")).status_code in (401, 422)
    mal = await client.put("/api/v1/auth/me/seguridad/dos-pasos", headers=headers, json={"activo": "quizá"})
    assert mal.json()["message"] == "No fue posible actualizar la información del perfil. Intente nuevamente."
