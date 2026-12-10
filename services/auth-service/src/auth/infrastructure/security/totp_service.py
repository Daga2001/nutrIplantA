"""
App de códigos (TOTP, RFC 6238): 6 números que cambian cada 30 segundos.

La clave que vincula la app con la cuenta se guarda cifrada (Fernet, AES-128 y
HMAC) con TOTP_ENCRYPTION_KEY, como promete la política de datos.
"""
from datetime import datetime

import pyotp
from cryptography.fernet import Fernet, InvalidToken

from auth.domain.repositories.i_login_security import ITotpService

ISSUER = "NutrI-PlantA"


class FernetTotpService(ITotpService):
    def __init__(self, encryption_key: str) -> None:
        self._fernet = Fernet(encryption_key.encode())

    def verify(self, secret_encrypted: str, code: str, at: datetime, last_step: int | None) -> int | None:
        try:
            secret = self._fernet.decrypt(secret_encrypted.encode()).decode()
        except InvalidToken:
            return None
        totp = pyotp.TOTP(secret)
        current = int(at.timestamp()) // totp.interval
        # Se acepta el intervalo actual y el anterior, por si el reloj del celular va un poco atrasado.
        for step in (current, current - 1):
            if last_step is not None and step <= last_step:
                continue
            if pyotp.utils.strings_equal(totp.generate_otp(step), code):
                return step
        return None

    def new_secret(self) -> tuple[str, str]:
        secret = pyotp.random_base32()
        return secret, self._fernet.encrypt(secret.encode()).decode()

    def reveal(self, secret_encrypted: str) -> str | None:
        try:
            return self._fernet.decrypt(secret_encrypted.encode()).decode()
        except InvalidToken:
            return None

    def provisioning_uri(self, secret: str, account_name: str) -> str:
        return pyotp.TOTP(secret).provisioning_uri(name=account_name, issuer_name=ISSUER)
