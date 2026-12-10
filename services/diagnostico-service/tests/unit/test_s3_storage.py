"""Adaptador de Garage por API S3, probado con un S3 simulado (moto). En CI se prueba además contra Garage real."""
import os

import boto3
import pytest
from moto import mock_aws

from diagnostico.domain.exceptions.dataset import FALLA, AlmacenamientoError
from diagnostico.infrastructure.storage.object_storage import S3ObjectStorage


@pytest.fixture
def s3():
    os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
    os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        boto3.client("s3", region_name="us-east-1").create_bucket(Bucket="dataset")
        yield S3ObjectStorage("https://s3.amazonaws.com", "us-east-1", "GK", "secreto", "dataset")


async def test_guarda_lee_y_borra(s3):
    await s3.guardar("muestras/1/haz.jpg", b"foto", "image/jpeg")
    assert await s3.leer("muestras/1/haz.jpg") == b"foto"
    await s3.borrar("muestras/1/haz.jpg")
    with pytest.raises(AlmacenamientoError) as exc:
        await s3.leer("muestras/1/haz.jpg")
    assert exc.value.message == FALLA


@pytest.mark.skipif(not os.getenv("GARAGE_TEST_ENDPOINT"), reason="Garage real solo en CI")
async def test_contra_garage_real():
    garage = S3ObjectStorage(
        os.environ["GARAGE_TEST_ENDPOINT"], "garage", os.environ["GARAGE_TEST_ACCESS_KEY"],
        os.environ["GARAGE_TEST_SECRET_KEY"], os.environ.get("GARAGE_TEST_BUCKET", "dataset"),
    )
    contenido = os.urandom(3 * 1024 * 1024)
    await garage.guardar("prueba/foto.jpg", contenido, "image/jpeg")
    assert await garage.leer("prueba/foto.jpg") == contenido
    await garage.borrar("prueba/foto.jpg")
    with pytest.raises(AlmacenamientoError):
        await garage.leer("prueba/foto.jpg")
