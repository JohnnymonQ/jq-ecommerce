import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.users.models import User


async def find_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await db.scalar(
        select(User).where(User.id == user_id, User.deleted_at.is_(None))
    )


async def find_for_login(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(
        select(User)
        .where(User.email == email, User.deleted_at.is_(None))
        .with_for_update()
    )


async def email_exists(db: AsyncSession, email: str) -> bool:
    return await db.scalar(select(User.id).where(User.email == email)) is not None


async def list_not_deleted(
    db: AsyncSession, limit: int, offset: int
) -> Sequence[User]:
    result = await db.scalars(
        select(User)
        .where(User.deleted_at.is_(None))
        .order_by(User.created_at, User.id)
        .limit(limit)
        .offset(offset)
    )
    return result.all()


async def save(db: AsyncSession, user: User) -> User:
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user
