"""
Implementación del IUserRepository sobre PostgreSQL con SQLAlchemy 2.0
async. Convierte entre modelo de dominio (User) y modelo SQLAlchemy
(UserModel).
"""
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from auth.domain.exceptions import EmailAlreadyRegisteredError, UsernameAlreadyRegisteredError
from auth.domain.models.user import User, UserRole, UserStatus
from auth.domain.repositories.i_user_repository import IUserRepository
from auth.infrastructure.persistence.user_model import UserModel


class PostgresUserRepository(IUserRepository):
    """Persistencia de usuarios sobre PostgreSQL."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, user: User) -> User:
        """Insertar o actualizar un usuario en la BD."""
        # Buscar si ya existe
        existing = await self._session.get(UserModel, user.id)

        if existing is None:
            # Nuevo usuario
            db_user = self._to_db_model(user)
            self._session.add(db_user)
        else:
            # Actualizar existente
            existing.email = user.email
            existing.full_name = user.full_name
            existing.password_hash = user.password_hash
            existing.role = user.role.value if user.role else None
            existing.status = user.status.value
            existing.updated_at = user.updated_at
            existing.username = user.username
            existing.policy_accepted_at = user.policy_accepted_at
            existing.policy_version = user.policy_version
            existing.phone = user.phone
            existing.phone_verified_at = user.phone_verified_at
            existing.two_factor_enabled = user.two_factor_enabled
            existing.totp_secret_encrypted = user.totp_secret_encrypted
            existing.totp_confirmed_at = user.totp_confirmed_at
            existing.totp_last_step = user.totp_last_step
            existing.totp_pending_secret_encrypted = user.totp_pending_secret_encrypted
            existing.is_superadmin = user.is_superadmin

        try:
            await self._session.flush()
        except IntegrityError as exc:
            # Concurrent requests are decided by the database unique indexes, not preflight reads.
            constraint = (getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
                          or getattr(getattr(exc.orig, "__cause__", None), "constraint_name", None))
            if constraint == "ix_users_username_lower":
                raise UsernameAlreadyRegisteredError() from exc
            if constraint in ("ix_users_email_lower", "uq_users_email"):
                raise EmailAlreadyRegisteredError(user.email or "") from exc
            raise
        return user

    async def username_exists(self, username: str) -> bool:
        stmt = select(func.count()).select_from(UserModel).where(
            func.lower(UserModel.username) == username.lower()
        )
        result = await self._session.execute(stmt)
        return result.scalar_one() > 0

    async def eligible_administrator_ids(self) -> list[UUID]:
        result = await self._session.execute(select(UserModel.id).where(
            UserModel.role == UserRole.ADMIN.value,
            UserModel.status == UserStatus.APROBADO.value,
            UserModel.email.is_not(None), func.length(func.trim(UserModel.email)) > 0,
        ).order_by(UserModel.id))
        return list(result.scalars().all())

    async def find_by_email(self, email: str) -> User | None:
        """Buscar por email (case-insensitive)."""
        stmt = select(UserModel).where(
            func.lower(UserModel.email) == email.lower()
        )
        result = await self._session.execute(stmt)
        db_user = result.scalar_one_or_none()
        return self._to_domain(db_user) if db_user else None

    async def find_by_username(self, username: str) -> User | None:
        """Buscar por nombre de usuario (sin distinguir mayúsculas)."""
        stmt = select(UserModel).where(func.lower(UserModel.username) == username.lower())
        result = await self._session.execute(stmt)
        db_user = result.scalar_one_or_none()
        return self._to_domain(db_user) if db_user else None

    async def find_by_id(self, user_id: UUID) -> User | None:
        """Buscar por UUID."""
        db_user = await self._session.get(UserModel, user_id)
        return self._to_domain(db_user) if db_user else None

    async def find_by_id_for_update(self, user_id: UUID) -> User | None:
        """Bloquea la fila: dos pedidos a la vez esperan su turno y ven lo que guardó el primero."""
        stmt = (
            select(UserModel).where(UserModel.id == user_id)
            .with_for_update().execution_options(populate_existing=True)
        )
        db_user = (await self._session.execute(stmt)).scalar_one_or_none()
        return self._to_domain(db_user) if db_user else None

    async def email_exists(self, email: str) -> bool:
        """Verificar existencia de email."""
        stmt = select(func.count()).select_from(UserModel).where(
            func.lower(UserModel.email) == email.lower()
        )
        result = await self._session.execute(stmt)
        return result.scalar_one() > 0

    @staticmethod
    def _to_domain(db_user: UserModel) -> User:
        """Convertir modelo SQLAlchemy a entidad de dominio."""
        return User(
            id=db_user.id,
            username=db_user.username,
            policy_accepted_at=db_user.policy_accepted_at,
            policy_version=db_user.policy_version,
            phone=db_user.phone,
            phone_verified_at=db_user.phone_verified_at,
            two_factor_enabled=db_user.two_factor_enabled,
            totp_secret_encrypted=db_user.totp_secret_encrypted,
            totp_confirmed_at=db_user.totp_confirmed_at,
            totp_last_step=db_user.totp_last_step,
            totp_pending_secret_encrypted=db_user.totp_pending_secret_encrypted,
            is_superadmin=db_user.is_superadmin,
            email=db_user.email,
            full_name=db_user.full_name,
            password_hash=db_user.password_hash,
            role=UserRole(db_user.role) if db_user.role else None,
            status=UserStatus(db_user.status),
            created_at=db_user.created_at,
            updated_at=db_user.updated_at,
        )

    @staticmethod
    def _to_db_model(user: User) -> UserModel:
        """Convertir entidad de dominio a modelo SQLAlchemy."""
        return UserModel(
            id=user.id,
            username=user.username,
            policy_accepted_at=user.policy_accepted_at,
            policy_version=user.policy_version,
            phone=user.phone,
            phone_verified_at=user.phone_verified_at,
            two_factor_enabled=user.two_factor_enabled,
            totp_secret_encrypted=user.totp_secret_encrypted,
            totp_confirmed_at=user.totp_confirmed_at,
            totp_last_step=user.totp_last_step,
            totp_pending_secret_encrypted=user.totp_pending_secret_encrypted,
            is_superadmin=user.is_superadmin,
            email=user.email,
            full_name=user.full_name,
            password_hash=user.password_hash,
            role=user.role.value if user.role else None,
            status=user.status.value,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )

    async def find_by_status(self, status: UserStatus) -> list[User]:
        """Buscar usuarios por estado."""
        from sqlalchemy import select as sa_select
        stmt = sa_select(UserModel).where(UserModel.status == status.value)
        result = await self._session.execute(stmt)
        return [self._to_domain(row) for row in result.scalars().all()]

    async def find_all(self) -> list[User]:
        """Listar todos los usuarios."""
        from sqlalchemy import select as sa_select
        stmt = sa_select(UserModel)
        result = await self._session.execute(stmt)
        return [self._to_domain(row) for row in result.scalars().all()]

