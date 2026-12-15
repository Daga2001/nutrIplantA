"""
Enlaces temporales a las fotos del banco de imágenes (HU_NTP_32 T1).

Garage no publica puertos: el navegador pide la foto al diagnostico-service con
un enlace firmado que vence. La firma usa una llave derivada del secreto del
servicio, así que no se puede fabricar ni alargar.
"""
import hashlib
import hmac
import time
from uuid import UUID

from diagnostico.domain.models.muestra import Cara, Version


class FirmaEnlaces:
    def __init__(self, secreto: str, vigencia: int) -> None:
        self._llave = hashlib.sha256(f"{secreto}|enlaces-dataset".encode()).digest()
        self._vigencia = vigencia

    def _firma(self, muestra_id: UUID, cara: Cara, version: Version, vence: int) -> str:
        mensaje = f"{muestra_id}:{cara.value}:{version.value}:{vence}".encode()
        return hmac.new(self._llave, mensaje, hashlib.sha256).hexdigest()[:40]

    def enlace(self, muestra_id: UUID, cara: Cara, version: Version, ahora: float | None = None) -> str:
        vence = int((ahora or time.time()) + self._vigencia)
        firma = self._firma(muestra_id, cara, version, vence)
        return f"/api/v1/dataset/archivos/{muestra_id}/{cara.value}/{version.value}?vence={vence}&firma={firma}"

    def valido(self, muestra_id: UUID, cara: Cara, version: Version, vence: int, firma: str) -> bool:
        if vence < time.time():
            return False
        return hmac.compare_digest(self._firma(muestra_id, cara, version, vence), firma)
