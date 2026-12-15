"""Fotos de prueba hechas en memoria: JPEG y PNG con ubicación GPS en los metadatos."""
import io

import piexif
from PIL import Image

GPS = {
    piexif.GPSIFD.GPSLatitudeRef: b"N",
    piexif.GPSIFD.GPSLatitude: ((4, 1), (32, 1), (0, 1)),
    piexif.GPSIFD.GPSLongitudeRef: b"W",
    piexif.GPSIFD.GPSLongitude: ((76, 1), (5, 1), (0, 1)),
}


def _imagen(ancho: int = 900, alto: int = 600) -> Image.Image:
    img = Image.new("RGB", (ancho, alto), (31, 122, 74))
    for x in range(0, ancho, 9):
        for y in range(0, alto, 40):
            img.putpixel((x, y), (242, 207, 99))
    return img


def exif_con_gps() -> bytes:
    return bytes(piexif.dump({"0th": {piexif.ImageIFD.Make: b"Moto"}, "Exif": {}, "GPS": GPS, "1st": {}, "thumbnail": None}))


def jpeg_con_gps(ancho: int = 900, alto: int = 600) -> bytes:
    salida = io.BytesIO()
    _imagen(ancho, alto).save(salida, "JPEG", quality=90, exif=exif_con_gps())
    return salida.getvalue()


def png_con_gps() -> bytes:
    salida = io.BytesIO()
    _imagen(640, 480).save(salida, "PNG", exif=exif_con_gps())
    return salida.getvalue()


def gif() -> bytes:
    salida = io.BytesIO()
    _imagen(40, 40).save(salida, "GIF")
    return salida.getvalue()
