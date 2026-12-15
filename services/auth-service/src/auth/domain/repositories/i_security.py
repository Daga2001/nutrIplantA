"""Puertos de la seguridad de Mi perfil."""
from abc import ABC, abstractmethod
from uuid import UUID

from auth.domain.models.security import PhoneCheck
from auth.domain.models.user import User


class IPhoneCheckRepository(ABC):
    @abstractmethod
    async def latest(self, user_id: UUID) -> PhoneCheck | None: ...

    @abstractmethod
    async def save(self, check: PhoneCheck) -> None: ...


class IPhoneCodeSender(ABC):
    @abstractmethod
    async def send_phone_check(self, user: User, phone: str, code: str, minutes: int) -> None:
        """Envía por SMS el código para comprobar un celular que todavía no está verificado."""
