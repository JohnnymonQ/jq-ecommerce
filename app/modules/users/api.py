import uuid
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import CurrentUser
from app.modules.users import repository
from app.shared.types import UserRole


@dataclass(frozen=True)
class UserSummary:
    id: uuid.UUID
    email: str
    first_name: str
    last_name: str
    phone: str | None
    role: UserRole
    is_active: bool
    is_email_verified: bool


async def get_user(db: AsyncSession, user_id: uuid.UUID) -> UserSummary | None:
    user = await repository.find_by_id(db, user_id)
    if user is None:
        return None
    return UserSummary(
        id=user.id,
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        phone=user.phone,
        role=user.role,
        is_active=user.is_active,
        is_email_verified=user.is_email_verified,
    )


async def load_current_user(
    db: AsyncSession, user_id: uuid.UUID
) -> CurrentUser | None:
    user = await repository.find_by_id(db, user_id)
    if user is None:
        return None
    return CurrentUser(id=user.id, role=user.role, is_active=user.is_active)
