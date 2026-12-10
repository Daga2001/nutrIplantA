"""
Crear una cuenta desde la terminal del servidor.

Sirve para crear el primer administrador, el superadministrador (DAS 2.1; no
hay registro público de administradores y la aplicación no lo puede modificar
ni eliminar) y para preparar cuentas de prueba en las pruebas robot.
La contraseña se lee de la variable NEW_USER_PASSWORD para que no quede en el
historial de la terminal.

Ejemplo:
    NEW_USER_PASSWORD='...' python -m auth.tools.create_user \\
        --role ADMIN --username diego.pardo --full-name "Diego Pardo" \\
        --email diego.pardo@correounivalle.edu.co --superadmin
"""
import argparse
import asyncio
import os
import sys
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import async_sessionmaker

from auth.config import Settings
from auth.domain.models.user import User, UserRole, UserStatus
from auth.infrastructure.persistence.database import create_engine
from auth.infrastructure.persistence.postgres_user_repository import PostgresUserRepository
from auth.infrastructure.security.argon2_password_hasher import Argon2PasswordHasher

USERNAME_HELP = "De 4 a 20 caracteres: letras sin tilde, números, punto y guion bajo."


def parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Crear una cuenta de NutrI-PlantA")
    parser.add_argument("--role", required=True, choices=[r.value for r in UserRole])
    parser.add_argument("--username", required=True, help=USERNAME_HELP)
    parser.add_argument("--full-name", required=True)
    parser.add_argument("--email")
    parser.add_argument("--status", default=UserStatus.APROBADO.value, choices=[s.value for s in UserStatus])
    parser.add_argument("--two-factor", action="store_true", help="Activar la verificación en dos pasos")
    parser.add_argument("--phone", help="Celular en formato internacional, por ejemplo +573001234567")
    parser.add_argument("--phone-verified", action="store_true")
    parser.add_argument("--superadmin", action="store_true",
                        help="Primer administrador (DAS 2.1): la aplicación no lo puede modificar ni eliminar")
    return parser.parse_args(argv)


async def create(args: argparse.Namespace, password: str) -> User:
    settings = Settings()  # type: ignore[call-arg]
    engine = create_engine(settings.database_url)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            repo = PostgresUserRepository(session)
            if await repo.username_exists(args.username):
                raise SystemExit("Ese nombre de usuario ya existe.")
            if args.email and await repo.email_exists(args.email.lower()):
                raise SystemExit("Ese correo ya está registrado.")
            now = datetime.now(UTC)
            user = User(
                email=args.email.lower() if args.email else None,
                full_name=args.full_name,
                password_hash=Argon2PasswordHasher().hash(password),
                username=args.username,
                role=UserRole(args.role),
                status=UserStatus(args.status),
                two_factor_enabled=args.two_factor,
                phone=args.phone,
                phone_verified_at=now if args.phone and args.phone_verified else None,
                is_superadmin=args.superadmin,
            )
            if args.superadmin and user.role != UserRole.ADMIN:
                raise SystemExit("El superadministrador debe tener rol ADMIN.")
            await repo.save(user)
            await session.commit()
            return user
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> None:
    args = parse(sys.argv[1:] if argv is None else argv)
    password = os.environ.get("NEW_USER_PASSWORD", "")
    if not 8 <= len(password) <= 64:
        raise SystemExit("Defina NEW_USER_PASSWORD con una contraseña de 8 a 64 caracteres.")
    user = asyncio.run(create(args, password))
    print(user.id)


if __name__ == "__main__":
    main()
