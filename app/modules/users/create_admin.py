import asyncio
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal, engine
from app.modules.users import service
from app.modules.users.models import User
from app.modules.users.schemas import UserCreate
from app.shared.types import UserRole


async def create_admin(
    db: AsyncSession, email: str, first_name: str, last_name: str, password: str
) -> User:
    data = UserCreate(
        email=email,
        first_name=first_name,
        last_name=last_name,
        password=password,
    )
    return await service.create_user(
        db, data, role=UserRole.ADMIN, is_email_verified=True
    )


async def run(email: str, first_name: str, last_name: str, password: str) -> None:
    async with AsyncSessionLocal() as db:
        await create_admin(db, email, first_name, last_name, password)
    await engine.dispose()


def main() -> None:
    email = input("Email: ")
    first_name = input("First name: ")
    last_name = input("Last name: ")
    password = getpass("Password: ")
    try:
        asyncio.run(run(email, first_name, last_name, password))
    except service.EmailAlreadyRegistered:
        raise SystemExit("Email already registered")
    except ValidationError as error:
        details = [f"{item['loc'][0]}: {item['msg']}" for item in error.errors()]
        raise SystemExit("\n".join(details))
    print("Admin created")


if __name__ == "__main__":
    main()
