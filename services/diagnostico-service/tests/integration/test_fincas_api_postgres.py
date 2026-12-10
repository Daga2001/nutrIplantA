"""HU_NTP_07 a HU_NTP_14 de punta a punta: endpoints, PostgreSQL migrado y textos del backlog."""
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import psycopg
import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.skipif(
    not os.getenv("NOTIFICATION_TEST_CONNINFO"), reason="Dedicated migrated PostgreSQL required"
)

SECRET = "x" * 48


def token(role: str, user=None) -> dict[str, str]:
    now = datetime.now(UTC)
    claims = {"sub": str(user or uuid4()), "role": role, "iat": now, "exp": now + timedelta(minutes=5)}
    return {"Authorization": "Bearer " + jwt.encode(claims, SECRET, algorithm="HS256")}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("JWT_SECRET_KEY", SECRET)
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path))
    monkeypatch.setenv("APP_ENV", "test")
    from diagnostico.config import get_settings
    from diagnostico.main import app

    get_settings.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


@pytest.fixture
def limpiar():
    creadas: list[str] = []
    yield creadas
    with psycopg.connect(os.environ["NOTIFICATION_TEST_CONNINFO"], autocommit=True) as conn:
        for finca_id in creadas:
            conn.execute("DELETE FROM diagnostico.diagnosticos WHERE cultivo_id IN "
                         "(SELECT id FROM diagnostico.cultivos WHERE finca_id = %s)", (finca_id,))
            conn.execute("DELETE FROM diagnostico.cultivos WHERE finca_id = %s", (finca_id,))
            conn.execute("DELETE FROM diagnostico.fincas WHERE id = %s", (finca_id,))


def catalogo(client, headers) -> dict[str, dict[str, int]]:
    data = client.get("/api/v1/catalogos", headers=headers).json()
    return {lista: {o["nombre"]: o["id"] for o in data[lista]} for lista in data}


def test_flujo_completo_del_supervisor(client, limpiar):
    sup = token("SUPERVISOR")
    sufijo = uuid4().hex[:6]
    nombre = f"La Unión {sufijo}"

    vacio = client.get("/api/v1/fincas", headers=sup).json()
    assert vacio == {"items": [], "message": "No existen fincas registradas bajo su responsabilidad."}

    creada = client.post("/api/v1/fincas", headers=sup, json={"nombre": f"  {nombre} ", "ubicacion": "Toro, Valle"})
    assert creada.status_code == 201, creada.text
    finca = creada.json()["finca"]
    limpiar.append(finca["id"])
    assert creada.json()["message"] == "La finca fue registrada correctamente."
    assert (finca["nombre"], finca["cultivos"], finca["agricultores"]) == (nombre, 0, 0)

    # Único en todo el sistema: otro supervisor tampoco puede usarlo, sin importar mayúsculas.
    repetida = client.post("/api/v1/fincas", headers=token("SUPERVISOR"),
                           json={"nombre": nombre.upper(), "ubicacion": "Otra"})
    assert repetida.status_code == 409
    assert repetida.json() == {"error": "DuplicadoError", "message": "Ya existe una finca registrada con ese nombre.",
                               "field": "nombre"}

    listas = catalogo(client, sup)
    assert list(listas["etapas"])[:2] == ["Reposo o poda", "Brotación"]
    assert "No lo sé" in listas["suelos"]
    cuerpo = {
        "finca_id": finca["id"], "lote": "3", "surco_inicial": 10, "surco_final": 14,
        "nombre_cultivo_id": listas["cultivos"]["Uva Isabella"], "variedad_id": listas["variedades"]["Isabella"],
        "suelo_id": listas["suelos"]["Franco arcilloso"], "etapa_id": listas["etapas"]["Floración"],
        "edad_meses": 36,
    }
    cultivo = client.post("/api/v1/cultivos", headers=sup, json=cuerpo)
    assert cultivo.status_code == 201, cultivo.text
    cultivo_id = cultivo.json()["cultivo"]["id"]
    assert cultivo.json()["cultivo"]["suelo"] == "Franco arcilloso"

    cruce = client.post("/api/v1/cultivos", headers=sup, json={**cuerpo, "lote": " 3", "surco_inicial": 14,
                                                                "surco_final": 18})
    assert (cruce.status_code, cruce.json()["message"]) == (409, "Esos surcos ya los tiene otro cultivo del mismo lote.")
    otro = client.post("/api/v1/cultivos", headers=sup, json={**cuerpo, "lote": "10", "surco_inicial": None,
                                                               "surco_final": None})
    assert otro.status_code == 201

    lista = client.get(f"/api/v1/fincas/{finca['id']}/cultivos", headers=sup).json()["items"]
    assert [c["lote"] for c in lista] == ["3", "10"]  # lote por lote, como números

    no_borra = client.delete(f"/api/v1/fincas/{finca['id']}", headers=sup)
    assert (no_borra.status_code, no_borra.json()["message"]) == (
        409, "La finca posee cultivos asociados y no puede eliminarse.")

    editado = client.put(f"/api/v1/cultivos/{cultivo_id}", headers=sup, json={**cuerpo, "edad_meses": 37})
    assert editado.json()["message"] == "La información del cultivo fue actualizada correctamente."

    with psycopg.connect(os.environ["NOTIFICATION_TEST_CONNINFO"], autocommit=True) as conn:
        conn.execute(
            "INSERT INTO diagnostico.diagnosticos (id, cultivo_id, user_id, foto_url, estado_general, "
            "confianza_global, created_at) VALUES (%s, %s, %s, 'x.jpg', 'SANO', 0.9, now())",
            (uuid4(), cultivo_id, uuid4()),
        )
    con_diag = client.delete(f"/api/v1/cultivos/{cultivo_id}", headers=sup)
    assert (con_diag.status_code, con_diag.json()["message"]) == (
        409, "El cultivo posee diagnósticos asociados y no puede eliminarse.")

    actualizada = client.put(f"/api/v1/fincas/{finca['id']}", headers=sup,
                             json={"nombre": nombre, "ubicacion": "Vereda El Placer", "descripcion": "Vid"})
    assert actualizada.json()["finca"]["cultivos"] == 2

    mias = client.get("/api/v1/fincas", headers=sup).json()["items"]
    assert [(f["nombre"], f["cultivos"]) for f in mias] == [(nombre, 2)]


def test_permisos_y_validaciones(client, limpiar):
    sup, otro = token("SUPERVISOR"), token("SUPERVISOR")
    creada = client.post("/api/v1/fincas", headers=sup, json={"nombre": f"El Recreo {uuid4().hex[:6]}",
                                                              "ubicacion": "La Unión"})
    finca_id = creada.json()["finca"]["id"]
    limpiar.append(finca_id)

    assert client.post("/api/v1/fincas", headers=token("AGRICULTOR"), json={"nombre": "abc", "ubicacion": "x"}
                       ).json()["message"] == "No posee permisos para registrar fincas."
    ajena = client.get(f"/api/v1/fincas/{finca_id}", headers=otro)
    assert (ajena.status_code, ajena.json()["message"]) == (403, "No posee permisos para administrar esta finca.")
    no_existe = client.delete(f"/api/v1/fincas/{uuid4()}", headers=sup)
    assert (no_existe.status_code, no_existe.json()["message"]) == (404, "La finca seleccionada no existe.")

    faltan = client.post("/api/v1/fincas", headers=sup, json={"nombre": "", "ubicacion": ""})
    assert (faltan.status_code, faltan.json()["message"]) == (422, "Debe diligenciar todos los campos obligatorios.")
    mal_tipo = client.post("/api/v1/cultivos", headers=sup, json={"finca_id": "no-es-uuid"})
    assert mal_tipo.json()["message"] == "Debe diligenciar todos los campos obligatorios."
    sin_token = client.get("/api/v1/fincas")
    assert sin_token.status_code in (401, 422)

    borrada = client.delete(f"/api/v1/fincas/{finca_id}", headers=sup)
    assert borrada.json() == {"message": "La finca fue eliminada correctamente."}
    with psycopg.connect(os.environ["NOTIFICATION_TEST_CONNINFO"]) as conn:
        quedan = conn.execute("SELECT count(*) FROM diagnostico.finca_miembros WHERE finca_id = %s",
                              (finca_id,)).fetchone()
    assert quedan == (0,)
