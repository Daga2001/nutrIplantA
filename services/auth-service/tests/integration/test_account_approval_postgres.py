"""HU_NTP_42 por HTTP contra PostgreSQL real: listado, aprobar, rechazar, concurrencia y registro."""
import asyncio
import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from auth.domain.models.user import User, UserRole, UserStatus
from auth.infrastructure.persistence.postgres_user_repository import PostgresUserRepository

pytestmark = pytest.mark.skipif(
    not os.getenv("REGISTRATION_TEST_DATABASE_URL"), reason="Requires a dedicated migrated PostgreSQL test database"
)
CREATED: list[UUID] = []


def url() -> str:
    return os.environ["REGISTRATION_TEST_DATABASE_URL"]


async def run(sql: str, **params: object) -> list[tuple]:
    engine = create_async_engine(url())
    try:
        async with engine.begin() as conn:
            result = await conn.execute(text(sql), params)
            return list(result.fetchall()) if result.returns_rows else []
    finally:
        await engine.dispose()


async def make(role: UserRole, status: UserStatus, *, email: str | None = None, name: str = "Ana Rojas",
               created_at: datetime | None = None) -> User:
    engine = create_async_engine(url())
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            user = User(email=email, full_name=name, password_hash="x", username=f"u{uuid4().hex[:12]}",
                        role=role, status=status)
            if created_at:
                user.created_at = created_at
            await PostgresUserRepository(session).save(user)
            await session.commit()
            CREATED.append(user.id)
            return user
    finally:
        await engine.dispose()


@pytest.fixture
async def setup(monkeypatch) -> AsyncIterator[tuple[AsyncClient, User]]:
    monkeypatch.setenv("JWT_SECRET_KEY", "j" * 64)
    from auth.api.dependencies import require_admin
    from auth.container import Container
    from auth.main import app

    # Otras pruebas cuentan las cuentas pendientes: se parte de una base sin pendientes de investigador.
    await run("UPDATE auth.users SET status = 'RECHAZADO' WHERE role = 'INVESTIGADOR' AND status = 'PENDIENTE_APROBACION'")
    admin = await make(UserRole.ADMIN, UserStatus.APROBADO, name="Diego Pardo")
    app.dependency_overrides[require_admin] = lambda: {"sub": str(admin.id), "role": "ADMIN"}
    app.state.container = Container()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://testserver") as http:
        yield http, admin
    app.dependency_overrides.clear()
    await app.state.container.engine().dispose()
    ids = [str(i) for i in CREATED]
    engine = create_async_engine(url())
    try:
        async with engine.begin() as conn:
            # Los disparadores de Procrastinate usan nombres sin esquema.
            await conn.execute(text("SET LOCAL search_path = procrastinate, pg_catalog"))
            await conn.execute(text(
                "DELETE FROM procrastinate.procrastinate_jobs WHERE task_name = 'diagnostico.notifications.account_decision'"
            ))
    finally:
        await engine.dispose()
    await run("ALTER TABLE auth.account_decisions DISABLE TRIGGER account_decisions_append_only")
    await run("DELETE FROM auth.account_decisions WHERE user_id = ANY(CAST(:ids AS uuid[])) OR administrator_id = ANY(CAST(:ids AS uuid[]))", ids=ids)
    await run("ALTER TABLE auth.account_decisions ENABLE TRIGGER account_decisions_append_only")
    await run("DELETE FROM auth.users WHERE id = ANY(CAST(:ids AS uuid[]))", ids=ids)
    CREATED.clear()


@pytest.mark.asyncio
async def test_listado_vacio_y_ordenado_de_10_en_10(setup):
    client, _ = setup
    empty = (await client.get("/api/v1/admin/accounts/pending")).json()
    assert empty["total"] == 0 and empty["message"] == "No existen cuentas pendientes de aprobación."
    base = datetime(2026, 10, 1, tzinfo=UTC)
    for i in range(12):
        await make(UserRole.INVESTIGADOR, UserStatus.PENDIENTE_APROBACION, name=f"Persona {chr(76 - i)}",
                   email=None if i == 3 else f"p{i}.{uuid4().hex[:6]}@u.co", created_at=base + timedelta(hours=i))
    await make(UserRole.AGRICULTOR, UserStatus.APROBADO)
    await make(UserRole.INVESTIGADOR, UserStatus.APROBADO)

    first = (await client.get("/api/v1/admin/accounts/pending")).json()
    assert (first["total"], first["pages"], len(first["items"]), first["message"]) == (12, 2, 10, None)
    dates = [item["registered_at"] for item in first["items"]]
    assert dates == sorted(dates)
    assert first["items"][3]["email"] is None and first["items"][3]["username"]
    second = (await client.get("/api/v1/admin/accounts/pending", params={"page": 2})).json()
    assert len(second["items"]) == 2
    by_name = (await client.get("/api/v1/admin/accounts/pending", params={"sort": "nombre"})).json()
    names = [item["full_name"] for item in by_name["items"]]
    assert names == sorted(names)
    desc = (await client.get("/api/v1/admin/accounts/pending", params={"sort": "registrada", "direction": "desc"})).json()
    assert desc["items"][0]["registered_at"] > desc["items"][-1]["registered_at"]
    bad = await client.get("/api/v1/admin/accounts/pending", params={"sort": "password_hash"})
    assert bad.status_code == 422


@pytest.mark.asyncio
async def test_aprobar_y_rechazar_con_registro_y_correo(setup):
    client, admin = setup
    ana = await make(UserRole.INVESTIGADOR, UserStatus.PENDIENTE_APROBACION, email=f"ana.{uuid4().hex[:6]}@u.co")
    oscar = await make(UserRole.INVESTIGADOR, UserStatus.PENDIENTE_APROBACION, email=None, name="Óscar Lemos")

    ok = await client.post(f"/api/v1/admin/accounts/{ana.id}/approve")
    assert (ok.status_code, ok.json()["message"]) == (200, "Cuenta aprobada correctamente.")
    again = await client.post(f"/api/v1/admin/accounts/{ana.id}/reject", json={"reason": "tarde"})
    assert (again.status_code, again.json()["message"]) == (409, "La cuenta ya fue atendida.")

    empty_reason = await client.post(f"/api/v1/admin/accounts/{oscar.id}/reject", json={"reason": "  "})
    assert (empty_reason.status_code, empty_reason.json()["message"]) == (422, "Debe indicar el motivo del rechazo.")
    rejected = await client.post(f"/api/v1/admin/accounts/{oscar.id}/reject",
                                 json={"reason": "No pertenece a un grupo de investigación vinculado al proyecto."})
    assert rejected.json()["message"] == "Cuenta rechazada correctamente."

    rows = await run("SELECT user_id, administrator_id, decision, reason FROM auth.account_decisions "
                     "WHERE user_id IN (:a, :o) ORDER BY id", a=ana.id, o=oscar.id)
    assert [(r[0], r[1], r[2]) for r in rows] == [(ana.id, admin.id, "APROBADA"), (oscar.id, admin.id, "RECHAZADA")]
    assert rows[1][3].startswith("No pertenece")
    states = dict(await run("SELECT id, status FROM auth.users WHERE id IN (:a, :o)", a=ana.id, o=oscar.id))
    assert states == {ana.id: "APROBADO", oscar.id: "RECHAZADO"}
    # Solo Ana tiene correo: un único trabajo encolado para el worker.
    jobs = await run("SELECT args FROM procrastinate.procrastinate_jobs "
                     "WHERE task_name = 'diagnostico.notifications.account_decision'")
    assert len(jobs) == 1 and set(jobs[0][0]) == {"decision_id"}

    with pytest.raises(Exception, match="solo inserción"):
        await run("UPDATE auth.account_decisions SET reason = 'otro' WHERE user_id = :o", o=oscar.id)
    with pytest.raises(Exception, match="solo inserción"):
        await run("DELETE FROM auth.account_decisions WHERE user_id = :o", o=oscar.id)


@pytest.mark.asyncio
async def test_dos_administradores_a_la_vez_solo_uno_gana(setup):
    client, _ = setup
    ana = await make(UserRole.INVESTIGADOR, UserStatus.PENDIENTE_APROBACION)
    results = await asyncio.gather(
        client.post(f"/api/v1/admin/accounts/{ana.id}/approve"),
        client.post(f"/api/v1/admin/accounts/{ana.id}/reject", json={"reason": "No corresponde."}),
    )
    assert sorted(r.status_code for r in results) == [200, 409]
    assert (await run("SELECT count(*) FROM auth.account_decisions WHERE user_id = :a", a=ana.id))[0][0] == 1


@pytest.mark.asyncio
async def test_administrador_desactivado_en_la_base_no_puede(setup):
    client, admin = setup
    ana = await make(UserRole.INVESTIGADOR, UserStatus.PENDIENTE_APROBACION)
    await run("UPDATE auth.users SET status = 'DESACTIVADO' WHERE id = :a", a=admin.id)
    response = await client.post(f"/api/v1/admin/accounts/{ana.id}/approve")
    assert response.status_code == 403
    assert response.json()["message"] == "No fue posible procesar la cuenta. Intente nuevamente."
