"""
Repositorio de objetos del banco de imágenes.

- S3ObjectStorage: Garage por su API S3 (ADR-07). Garage no publica puertos
  (DAS 4.6): solo el diagnostico-service llega a él por la red interna.
- LocalObjectStorage: carpeta local, solo para desarrollo y pruebas sin Garage.
- InMemoryObjectStorage: para pruebas unitarias.
"""
import asyncio
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from diagnostico.domain.exceptions.dataset import FALLA, AlmacenamientoError
from diagnostico.domain.repositories.i_dataset import IObjectStorage


class S3ObjectStorage(IObjectStorage):
    def __init__(self, endpoint: str, region: str, access_key: str, secret_key: str, bucket: str) -> None:
        self._bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name=region,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                retries={"max_attempts": 3, "mode": "standard"},
                connect_timeout=5,
                read_timeout=60,
                # Garage no usa las sumas de verificación nuevas de los SDK de 2025.
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    async def guardar(self, clave: str, contenido: bytes, tipo: str) -> None:
        try:
            await asyncio.to_thread(
                self._client.put_object, Bucket=self._bucket, Key=clave, Body=contenido, ContentType=tipo
            )
        except (BotoCoreError, ClientError) as exc:
            raise AlmacenamientoError(FALLA) from exc

    async def leer(self, clave: str) -> bytes:
        try:
            respuesta = await asyncio.to_thread(self._client.get_object, Bucket=self._bucket, Key=clave)
            return await asyncio.to_thread(respuesta["Body"].read)
        except (BotoCoreError, ClientError) as exc:
            raise AlmacenamientoError(FALLA) from exc

    async def borrar(self, clave: str) -> None:
        try:
            await asyncio.to_thread(self._client.delete_object, Bucket=self._bucket, Key=clave)
        except (BotoCoreError, ClientError) as exc:
            raise AlmacenamientoError(FALLA) from exc


class LocalObjectStorage(IObjectStorage):
    def __init__(self, carpeta: str) -> None:
        self._raiz = Path(carpeta).resolve()
        self._raiz.mkdir(parents=True, exist_ok=True)

    def _ruta(self, clave: str) -> Path:
        ruta = (self._raiz / clave).resolve()
        if self._raiz not in ruta.parents:
            raise AlmacenamientoError(FALLA)
        return ruta

    async def guardar(self, clave: str, contenido: bytes, tipo: str) -> None:
        ruta = self._ruta(clave)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        await asyncio.to_thread(ruta.write_bytes, contenido)

    async def leer(self, clave: str) -> bytes:
        try:
            return await asyncio.to_thread(self._ruta(clave).read_bytes)
        except OSError as exc:
            raise AlmacenamientoError(FALLA) from exc

    async def borrar(self, clave: str) -> None:
        self._ruta(clave).unlink(missing_ok=True)


class InMemoryObjectStorage(IObjectStorage):
    def __init__(self) -> None:
        self.objetos: dict[str, tuple[bytes, str]] = {}
        self.falla_en: int | None = None  # para probar el «todo o nada»
        self.escrituras = 0

    async def guardar(self, clave: str, contenido: bytes, tipo: str) -> None:
        self.escrituras += 1
        if self.falla_en is not None and self.escrituras >= self.falla_en:
            raise AlmacenamientoError(FALLA)
        self.objetos[clave] = (contenido, tipo)

    async def leer(self, clave: str) -> bytes:
        if clave not in self.objetos:
            raise AlmacenamientoError(FALLA)
        return self.objetos[clave][0]

    async def borrar(self, clave: str) -> None:
        self.objetos.pop(clave, None)
