"""HU_NTP_32 de punta a punta: formulario por partes, PostgreSQL migrado y fotos sin GPS."""
import io
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import piexif
import psycopg
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from tests.fotos import jpeg_con_gps, png_con_gps

pytestmark = pytest.mark.skipif(
    not os.getenv("NOTIFICATION_TEST_CONNINFO"), reason="Dedicated migrated PostgreSQL required"
)

SECRET = "y" * 48
CONN = os.getenv("NOTIFICATION_TEST_CONNINFO", "")


def token(role: str, user) -> dict[str, str]:
    now = datetime.now(UTC)
    claims = {"sub": str(user), "role": role, "iat": now, "exp": now + timedelta(minutes=5)}
    return {"Authorization": "Bearer " + jwt.encode(claims, SECRET, algorithm="HS256")}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("JWT_SECRET_KEY", SECRET)
    monkeypatch.setenv("STORAGE_BACKEND", "local")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(tmp_path / "garage"))
    monkeypatch.setenv("APP_ENV", "test")
    from diagnostico.config import get_settings
    from diagnostico.main import app

    get_settings.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


@pytest.fixture
def datos():
    """Una investigadora, una finca con un cultivo y otra finca sin cultivos (A5)."""
    inv, sup = uuid4(), uuid4()
    finca, vacia, cultivo = uuid4(), uuid4(), uuid4()
    sufijo = uuid4().hex[:6]
    now = datetime.now(UTC)
    with psycopg.connect(CONN, autocommit=True) as conn:
        conn.execute(
            "INSERT INTO auth.users (id,email,full_name,password_hash,role,status,created_at,updated_at) "
            "VALUES (%s,%s,'Ana Rojas Pérez','LOCAL-TEST','INVESTIGADOR','APROBADO',%s,%s)",
            (inv, f"ana.{sufijo}@example.test", now, now),
        )
        for fid, nombre in ((finca, f"Finca Dataset {sufijo}"), (vacia, f"Finca Vacia {sufijo}")):
            conn.execute(
                "INSERT INTO diagnostico.fincas (id,nombre,ubicacion,created_by,created_at,updated_at) "
                "VALUES (%s,%s,'Toro',%s,%s,%s)", (fid, nombre, sup, now, now))
        ids = {r[0]: r[1] for r in conn.execute("SELECT nombre, id FROM diagnostico.catalogo").fetchall()}
        conn.execute(
            "INSERT INTO diagnostico.cultivos (id,finca_id,lote,nombre_cultivo_id,variedad_id,suelo_id,etapa_id,"
            "edad_meses,created_by,created_at,updated_at) VALUES (%s,%s,'3',%s,%s,%s,%s,36,%s,%s,%s)",
            (cultivo, finca, ids["Uva Isabella"], ids["Isabella"], ids["Franco"], ids["Floración"], sup, now, now),
        )
    yield {"inv": inv, "sup": sup, "finca": finca, "vacia": vacia, "cultivo": cultivo}
    with psycopg.connect(CONN, autocommit=True) as conn:
        conn.execute("DELETE FROM diagnostico.muestras WHERE finca_id = %s", (finca,))
        conn.execute("DELETE FROM diagnostico.cultivos WHERE id = %s", (cultivo,))
        conn.execute("DELETE FROM diagnostico.fincas WHERE id IN (%s, %s)", (finca, vacia))
        conn.execute("DELETE FROM auth.users WHERE id = %s", (inv,))


def formulario(d, **cambios):
    campos = {"finca_id": str(d["finca"]), "cultivo_id": str(d["cultivo"]), "surco": "3", "planta": "8",
              "observaciones": "Hoja de la parte media de la planta."}
    campos.update(cambios)
    return {k: v for k, v in campos.items() if v is not None}


def fotos(haz=True, enves=True):
    archivos = {}
    if haz:
        archivos["haz"] = ("haz.jpg", jpeg_con_gps(1600, 1200), "image/jpeg")
    if enves:
        archivos["enves"] = ("envés.png", png_con_gps(), "image/png")
    return archivos


def test_carga_lista_y_sirve_las_fotos(client, datos):
    inv = token("INVESTIGADOR", datos["inv"])
    fincas = client.get("/api/v1/dataset/fincas", headers=inv).json()["items"]
    assert any(f["id"] == str(datos["finca"]) and f["tiene_mapa"] is False for f in fincas)
    cultivos = client.get(f"/api/v1/dataset/fincas/{datos['finca']}/cultivos", headers=inv).json()
    assert cultivos["items"][0]["nombre"] == "Uva Isabella · Lote 3"
    vacia = client.get(f"/api/v1/dataset/fincas/{datos['vacia']}/cultivos", headers=inv).json()
    assert vacia == {"items": [], "message": "La finca seleccionada no tiene cultivos registrados."}
    niveles = client.get("/api/v1/dataset/niveles", headers=inv).json()["items"]
    assert [n["nombre"] for n in niveles] == ["Baja", "Media", "Alta"]

    nivel = niveles[1]["id"]
    respuesta = client.post("/api/v1/dataset/muestras", headers=inv, data=formulario(datos, nivel_id=str(nivel)),
                            files=fotos())
    assert respuesta.status_code == 201, respuesta.text
    cuerpo = respuesta.json()
    assert cuerpo["message"] == "Imágenes cargadas correctamente."
    muestra = cuerpo["muestra"]
    assert muestra["codigo"].startswith("M-") and muestra["ubicacion"] == "S3 · P8"
    assert (muestra["haz"]["ancho"], muestra["haz"]["alto"]) == (1600, 1200)

    [fila] = [m for m in client.get("/api/v1/dataset/muestras", headers=inv).json()["items"]
              if m["id"] == muestra["id"]]
    assert (fila["finca"].startswith("Finca Dataset"), fila["cultivo"], fila["lote"], fila["incidencia"],
            fila["cargada_por"]) == (True, "Uva Isabella", "3", "Media", "A. Rojas")

    # La foto se sirve con el enlace temporal, sin token, sin GPS y en su tamaño original.
    original = client.get(fila["haz"]["original"])
    assert original.status_code == 200 and original.headers["content-type"] == "image/jpeg"
    assert piexif.load(original.content)["GPS"] == {}
    assert Image.open(io.BytesIO(original.content)).size == (1600, 1200)
    miniatura = client.get(fila["enves"]["miniatura"])
    assert miniatura.status_code == 200 and max(Image.open(io.BytesIO(miniatura.content)).size) <= 480
    alterado = fila["haz"]["original"].replace("/haz/", "/enves/")
    assert client.get(alterado).status_code == 403

    # Con fotos en el banco, el cultivo no se puede eliminar (la muestra no se pierde).
    sup = token("SUPERVISOR", datos["sup"])
    with psycopg.connect(CONN, autocommit=True) as conn:
        conn.execute("INSERT INTO diagnostico.finca_miembros (finca_id,user_id,rol,created_at) "
                     "VALUES (%s,%s,'SUPERVISOR',now())", (datos["finca"], datos["sup"]))
    borrar = client.delete(f"/api/v1/cultivos/{datos['cultivo']}", headers=sup)
    assert (borrar.status_code, borrar.json()["message"]) == (
        409, "El cultivo tiene fotos en el banco de imágenes y no puede eliminarse.")


def test_validaciones_y_permisos(client, datos):
    inv = token("INVESTIGADOR", datos["inv"])

    def cargar(campos, archivos):
        return client.post("/api/v1/dataset/muestras", headers=inv, data=campos, files=archivos)

    casos = [
        (formulario(datos, finca_id=None), fotos(), 422, "Debe seleccionar una finca."),
        (formulario(datos, finca_id=str(datos["vacia"])), fotos(), 422,
         "La finca seleccionada no tiene cultivos registrados."),
        (formulario(datos, planta="0"), fotos(), 422, "Debe indicar el surco y la planta."),
        (formulario(datos), fotos(enves=False), 422, "Debe diligenciar todos los campos obligatorios."),
        (formulario(datos, finca_id="no-es-uuid"), fotos(), 422, "Debe diligenciar todos los campos obligatorios."),
    ]
    for campos, archivos, status, mensaje in casos:
        respuesta = cargar(campos, archivos)
        assert (respuesta.status_code, respuesta.json()["message"]) == (status, mensaje)
    malo = cargar(formulario(datos), {**fotos(enves=False), "enves": ("envés.jpg", b"\xff\xd8roto", "image/jpeg")})
    assert malo.json()["message"] == "El archivo seleccionado no es válido."
    gif = cargar(formulario(datos), {**fotos(enves=False), "enves": ("envés.gif", b"GIF89a", "image/gif")})
    assert gif.json()["message"] == "Formato de archivo no permitido."
    with psycopg.connect(CONN) as conn:
        assert conn.execute("SELECT count(*) FROM diagnostico.muestras WHERE finca_id = %s",
                            (datos["finca"],)).fetchone() == (0,)

    sup = client.post("/api/v1/dataset/muestras", headers=token("SUPERVISOR", uuid4()), data=formulario(datos),
                      files=fotos())
    assert (sup.status_code, sup.json()["message"]) == (403, "No tiene permisos para acceder a esta sección")
