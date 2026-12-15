"""Herramienta de terminal para crear cuentas (primer administrador y pruebas robot)."""
import os
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from auth.tools.create_user import main

pytestmark = pytest.mark.skipif(
    not os.getenv("REGISTRATION_TEST_DATABASE_URL"), reason="Requires a dedicated migrated PostgreSQL test database"
)


async def fetch(username: str):
    engine = create_async_engine(os.environ["REGISTRATION_TEST_DATABASE_URL"])
    try:
        async with engine.connect() as conn:
            return (await conn.execute(text(
                "SELECT role, status, two_factor_enabled, phone_verified_at IS NOT NULL, password_hash "
                "FROM auth.users WHERE username = :u"), {"u": username})).one()
    finally:
        await engine.dispose()


async def delete(username: str) -> None:
    engine = create_async_engine(os.environ["REGISTRATION_TEST_DATABASE_URL"])
    try:
        async with engine.begin() as conn:
            await conn.execute(text("DELETE FROM auth.users WHERE username = :u"), {"u": username})
    finally:
        await engine.dispose()


@pytest.mark.asyncio
async def test_crea_la_cuenta_con_argon2(monkeypatch, capsys):
    monkeypatch.setenv("JWT_SECRET_KEY", "j" * 64)
    monkeypatch.setenv("NEW_USER_PASSWORD", "Prueba-2026!")
    username = f"t{uuid4().hex[:10]}"
    try:
        await __import__("asyncio").to_thread(main, [
            "--role", "SUPERVISOR", "--username", username, "--full-name", "Laura Méndez",
            "--two-factor", "--phone", "+573001234567", "--phone-verified",
        ])
        assert capsys.readouterr().out.strip()
        role, status, two_factor, phone_verified, password_hash = await fetch(username)
        assert (role, status, two_factor, phone_verified) == ("SUPERVISOR", "APROBADO", True, True)
        assert password_hash.startswith("$argon2id$")
        with pytest.raises(SystemExit, match="ya existe"):
            await __import__("asyncio").to_thread(main, [
                "--role", "SUPERVISOR", "--username", username, "--full-name", "Otra"])
    finally:
        await delete(username)


def test_exige_una_contrasena_valida(monkeypatch):
    monkeypatch.setenv("NEW_USER_PASSWORD", "corta")
    with pytest.raises(SystemExit, match="NEW_USER_PASSWORD"):
        main(["--role", "ADMIN", "--username", "nadie", "--full-name", "Nadie"])
