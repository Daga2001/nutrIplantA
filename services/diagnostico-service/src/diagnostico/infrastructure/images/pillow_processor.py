"""
Tratamiento de las fotos del banco de imágenes (HU_NTP_32, numerales 2.6, 3, 4.8 y 4.11).

- Revisa el tipo real del archivo (no solo la extensión).
- Quita la ubicación GPS de los metadatos sin recomprimir la imagen: se cambian
  solo los bloques de metadatos y los píxeles quedan iguales, byte por byte.
- Hace una miniatura aparte para la tabla; el original no se toca.
"""
import io
import struct
import zlib

import piexif
from PIL import Image, ImageOps, UnidentifiedImageError

from diagnostico.domain.exceptions.dataset import EXTENSIONES, FORMATO, INVALIDO, DatoInvalidoError
from diagnostico.domain.models.muestra import FotoProcesada
from diagnostico.domain.repositories.i_dataset import IImageProcessor

# Fotos de celular de hasta ~100 megapíxeles; más que eso se trata como archivo no válido.
Image.MAX_IMAGE_PIXELS = 120_000_000
MINIATURA = (480, 480)
_PNG_FIRMA = b"\x89PNG\r\n\x1a\n"
_GPS_TEXTO = (b"GPS", b"gps")


def _sin_gps_exif(exif: bytes) -> bytes | None:
    """Recibe un bloque EXIF («Exif\\0\\0» + TIFF) y lo devuelve sin GPS (o None si no se pudo leer)."""
    try:
        datos = piexif.load(exif)
    except Exception:  # noqa: BLE001 - EXIF dañado: se quita completo
        return None
    datos["GPS"] = {}
    datos["0th"].pop(piexif.ImageIFD.GPSTag, None)
    datos.pop("thumbnail", None)
    datos["1st"] = {}
    try:
        return bytes(piexif.dump(datos))
    except Exception:  # noqa: BLE001
        return None


def _jpeg_sin_gps(contenido: bytes) -> bytes:
    """Reescribe los segmentos APP1 (EXIF y XMP) de un JPEG; el resto del archivo queda igual."""
    if contenido[:2] != b"\xff\xd8":
        raise DatoInvalidoError(INVALIDO)
    salida = bytearray(b"\xff\xd8")
    pos = 2
    while pos + 4 <= len(contenido):
        if contenido[pos] != 0xFF:
            raise DatoInvalidoError(INVALIDO)
        marcador = contenido[pos + 1]
        if marcador == 0xDA:  # inicio de la imagen comprimida: se copia todo tal cual
            salida += contenido[pos:]
            return bytes(salida)
        largo = struct.unpack(">H", contenido[pos + 2 : pos + 4])[0]
        segmento = contenido[pos : pos + 2 + largo]
        if len(segmento) < 2 + largo:
            raise DatoInvalidoError(INVALIDO)
        cuerpo = segmento[4:]
        if marcador == 0xE1 and cuerpo.startswith(b"Exif\x00\x00"):
            limpio = _sin_gps_exif(cuerpo)
            if limpio is not None and len(limpio) + 2 <= 0xFFFF:
                salida += b"\xff\xe1" + struct.pack(">H", len(limpio) + 2) + limpio
        elif marcador == 0xE1 and any(t in cuerpo for t in _GPS_TEXTO) and b"adobe" in cuerpo.lower():
            pass  # XMP con ubicación: se quita completo
        else:
            salida += segmento
        pos += 2 + largo
    raise DatoInvalidoError(INVALIDO)


def _chunk(tipo: bytes, datos: bytes) -> bytes:
    return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)


def _png_sin_gps(contenido: bytes) -> bytes:
    """Reescribe los bloques de metadatos de un PNG; los de la imagen (IDAT) quedan iguales."""
    if not contenido.startswith(_PNG_FIRMA):
        raise DatoInvalidoError(INVALIDO)
    salida = bytearray(_PNG_FIRMA)
    pos = len(_PNG_FIRMA)
    while pos + 8 <= len(contenido):
        largo = struct.unpack(">I", contenido[pos : pos + 4])[0]
        tipo = contenido[pos + 4 : pos + 8]
        fin = pos + 12 + largo
        if fin > len(contenido):
            raise DatoInvalidoError(INVALIDO)
        datos = contenido[pos + 8 : pos + 8 + largo]
        if tipo == b"eXIf":
            limpio = _sin_gps_exif(b"Exif\x00\x00" + datos)
            if limpio is not None:
                salida += _chunk(b"eXIf", limpio[6:])
        elif tipo in (b"tEXt", b"zTXt", b"iTXt") and (
            datos.lower().startswith((b"xml:com.adobe.xmp", b"raw profile type exif", b"raw profile type xmp"))
        ):
            pass  # XMP o EXIF en texto: pueden traer la ubicación, se quitan
        else:
            salida += contenido[pos:fin]
        pos = fin
        if tipo == b"IEND":
            return bytes(salida)
    raise DatoInvalidoError(INVALIDO)


class PillowImageProcessor(IImageProcessor):
    def procesar(self, nombre: str, contenido: bytes) -> FotoProcesada:
        if not nombre.lower().endswith(EXTENSIONES):
            raise DatoInvalidoError(FORMATO)
        if not contenido:
            raise DatoInvalidoError(INVALIDO)
        try:
            with Image.open(io.BytesIO(contenido)) as prueba:
                formato = prueba.format
                prueba.verify()
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError) as exc:
            raise DatoInvalidoError(INVALIDO) from exc
        if formato not in ("JPEG", "PNG"):
            raise DatoInvalidoError(FORMATO)

        limpio = _jpeg_sin_gps(contenido) if formato == "JPEG" else _png_sin_gps(contenido)
        try:
            with Image.open(io.BytesIO(limpio)) as imagen:
                imagen.load()  # un archivo cortado o dañado falla aquí
                ancho, alto = imagen.size
                vista = ImageOps.exif_transpose(imagen).convert("RGB")
                vista.thumbnail(MINIATURA)
                miniatura = io.BytesIO()
                vista.save(miniatura, "JPEG", quality=82, optimize=True)
        except (Image.DecompressionBombError, OSError, SyntaxError, ValueError) as exc:
            raise DatoInvalidoError(INVALIDO) from exc

        es_jpeg = formato == "JPEG"
        return FotoProcesada(
            contenido=limpio,
            tipo="image/jpeg" if es_jpeg else "image/png",
            extension="jpg" if es_jpeg else "png",
            ancho=ancho,
            alto=alto,
            miniatura=miniatura.getvalue(),
        )
