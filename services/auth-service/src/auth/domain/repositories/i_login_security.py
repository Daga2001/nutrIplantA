"""
Puertos del inicio de sesión (HU_NTP_02): bloqueo, registro de seguridad,
segundo paso, envío de códigos, app de códigos y confirmación de la transacción.
"""
from abc import ABC, abstractmethod
from datetime import datetime
from uuid import UUID

from auth.domain.models.login import (
    LoginAttemptState,
    LoginChallenge,
    LoginClient,
    LoginOutcome,
    SecondStepMethod,
)
from auth.domain.models.user import User


class ILoginAttemptRepository(ABC):
    """Intentos fallidos y bloqueo guardados en PostgreSQL (T4, ADR-11)."""

    @abstractmethod
    async def get(self, key: str) -> LoginAttemptState: ...

    @abstractmethod
    async def register_failure(
        self, key: str, now: datetime, threshold: int, lock_until: datetime
    ) -> LoginAttemptState:
        """Sumar un fallo de forma atómica; al llegar al umbral, bloquear y reiniciar la cuenta."""

    @abstractmethod
    async def reset(self, key: str) -> None: ...


class ILoginEventRepository(ABC):
    """Registro de seguridad: fecha y hora de cada inicio de sesión e intento fallido (T7)."""

    @abstractmethod
    async def add(
        self, user_id: UUID | None, client: LoginClient, outcome: LoginOutcome, at: datetime
    ) -> None: ...


class ILoginChallengeRepository(ABC):
    @abstractmethod
    async def save(self, challenge: LoginChallenge) -> None: ...

    @abstractmethod
    async def get(self, challenge_id: UUID) -> LoginChallenge | None: ...


class IVerificationCodeSender(ABC):
    """Pide al servicio de notificaciones enviar un código por correo o SMS (ADR-10, ADR-12)."""

    @abstractmethod
    async def send(self, user: User, method: SecondStepMethod, code: str, minutes: int, purpose: str) -> None:
        """Lanza CodeDeliveryError si el envío no fue aceptado."""


class ITotpService(ABC):
    """App de códigos (TOTP, 30 s). La clave se guarda cifrada."""

    @abstractmethod
    def verify(self, secret_encrypted: str, code: str, at: datetime, last_step: int | None) -> int | None:
        """Devuelve el intervalo aceptado, o None si el código no sirve o ya se usó."""

    @abstractmethod
    def new_secret(self) -> tuple[str, str]:
        """Devuelve (clave en claro para mostrarla una vez, clave cifrada para guardar)."""

    @abstractmethod
    def provisioning_uri(self, secret: str, account_name: str) -> str: ...

    @abstractmethod
    def reveal(self, secret_encrypted: str) -> str | None:
        """Clave en claro de una clave cifrada, o None si no se puede descifrar."""


class ITransaction(ABC):
    """Confirma lo hecho antes de responder con error, para que el conteo de intentos no se pierda."""

    @abstractmethod
    async def commit(self) -> None: ...
