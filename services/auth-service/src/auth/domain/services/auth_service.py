"""
Servicio de aplicación: AuthService.

Orquesta la lógica de registro y login. Recibe sus dependencias
por constructor (Dependency Injection). NO conoce SQLAlchemy ni FastAPI.
"""
import logging
from contextlib import AbstractAsyncContextManager, nullcontext
from datetime import UTC, datetime

from auth.domain.exceptions import (
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
    UserDeactivatedError,
    UsernameAlreadyRegisteredError,
    UserNotApprovedError,
)
from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.repositories.i_password_hasher import IPasswordHasher
from auth.domain.repositories.i_registration_notification_queue import (
    IRegistrationNotificationQueue,
)
from auth.domain.repositories.i_user_repository import IUserRepository


class AuthService:
    """Caso de uso: registro y autenticación de usuarios."""

    def __init__(
        self,
        user_repository: IUserRepository,
        password_hasher: IPasswordHasher,
        *,
        registration_queue: IRegistrationNotificationQueue | None = None,
        registration_transaction: AbstractAsyncContextManager[None] | None = None,
    ) -> None:
        self._user_repo = user_repository
        self._hasher = password_hasher
        self._registration_queue = registration_queue
        self._registration_transaction = registration_transaction or nullcontext()

    async def check_username_availability(self, username: str) -> bool:
        """Advisory read only; the final unique index remains authoritative."""
        return not await self._user_repo.username_exists(username.lower())

    async def register(
        self, email: str | None, full_name: str, plain_password: str, *,
        username: str, role: UserRole, policy_accepted: bool,
    ) -> User:
        async with self._registration_transaction:
            user = await self._register_user(email, full_name, plain_password,
                username=username, role=role, policy_accepted=policy_accepted)
            if role == UserRole.INVESTIGADOR and self._registration_queue is not None:
                recipients = await self._user_repo.eligible_administrator_ids()
                if not recipients:
                    logging.getLogger(__name__).warning('researcher_registration_no_eligible_administrators')
                for administrator_id in recipients:
                    await self._registration_queue.enqueue(user.id, administrator_id)
        return user

    async def _register_user(
        self,
        email: str | None,
        full_name: str,
        plain_password: str,
        *,
        username: str,
        role: UserRole,
        policy_accepted: bool,
    ) -> User:
        """
        Registrar un usuario nuevo.

        Reglas:
        - El email no debe existir previamente.
        - La contraseña se hashea con Argon2id antes de persistir.
        - Agricultor y Supervisor quedan aprobados con el rol seleccionado.
        - Investigador conserva su rol y queda pendiente de aprobación.
        - No se inventan consentimiento o usuario para cuentas heredadas.

        Raises:
            EmailAlreadyRegisteredError: si el email ya está registrado.

        Returns:
            User: el usuario creado.
        """
        if not policy_accepted:
            raise ValueError("Debe aceptar la política de tratamiento de datos personales para registrarse.")
        if role not in (UserRole.AGRICULTOR, UserRole.SUPERVISOR, UserRole.INVESTIGADOR):
            raise ValueError("Rol de registro inválido")
        normalized_email = email.strip().lower() if email else None

        if await self._user_repo.username_exists(username):
            raise UsernameAlreadyRegisteredError()

        # Validar que el email no exista
        if normalized_email and await self._user_repo.email_exists(normalized_email):
            raise EmailAlreadyRegisteredError(normalized_email)

        # Hashear la contraseña
        password_hash = self._hasher.hash(plain_password)

        # Crear el usuario en estado inicial
        user = User(
            email=normalized_email,
            full_name=full_name.strip(),
            password_hash=password_hash,
            username=username,
            role=role,
            status=(UserStatus.PENDIENTE_APROBACION if role == UserRole.INVESTIGADOR else UserStatus.APROBADO),
            policy_accepted_at=datetime.now(UTC),
            policy_version="1.0",
        )

        # Persistir
        return await self._user_repo.save(user)

    async def authenticate(
        self,
        email: str,
        plain_password: str,
    ) -> User:
        """
        Autenticar un usuario por email y contraseña.

        Reglas:
        - Si el usuario no existe, lanzar InvalidCredentialsError
          (mismo mensaje que contraseña incorrecta para evitar
          enumeración de cuentas).
        - Si la contraseña no coincide, mismo error.
        - Si el estado es PENDIENTE_APROBACION, lanzar UserNotApprovedError.
        - Si el estado es DESACTIVADO o RECHAZADO, lanzar UserDeactivatedError.

        Raises:
            InvalidCredentialsError, UserNotApprovedError, UserDeactivatedError

        Returns:
            User autenticado y autorizado para iniciar sesión.
        """
        normalized_email = email.strip().lower()
        user = await self._user_repo.find_by_email(normalized_email)

        # No existe → error genérico (anti-enumeración)
        if user is None:
            raise InvalidCredentialsError()

        # Contraseña incorrecta → mismo error genérico
        if not self._hasher.verify(plain_password, user.password_hash):
            raise InvalidCredentialsError()

        # Verificar estado de la cuenta
        if user.status == UserStatus.PENDIENTE_APROBACION:
            raise UserNotApprovedError()
        if user.status in (UserStatus.DESACTIVADO, UserStatus.RECHAZADO):
            raise UserDeactivatedError()

        return user
