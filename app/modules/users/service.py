import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from fastapi.concurrency import run_in_threadpool
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.events import bus
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidError,
    NotFoundError,
    UnauthorizedError,
)
from app.core.security import (
    CurrentUser,
    create_access_token,
    hash_password,
    require_admin,
    verify_password,
)
from app.modules.users import repository
from app.modules.users.events import UserRegistered
from app.modules.users.models import User
from app.modules.users.schemas import UserCreate, UserUpdate, validate_document
from app.shared.types import Pagination, UserRole

ADMIN_ONLY_FIELDS = {"role", "is_active", "is_email_verified"}
CREDENTIAL_FIELDS = {"email", "password"}
DUMMY_HASH = hash_password("dummy-password")


class EmailAlreadyRegistered(ConflictError):
    detail = "Email already registered"


async def ensure_email_is_free(db: AsyncSession, email: str) -> None:
    if await repository.email_exists(db, email):
        raise EmailAlreadyRegistered


async def save(db: AsyncSession, user: User) -> User:
    try:
        return await repository.save(db, user)
    except IntegrityError as error:
        await db.rollback()
        raise EmailAlreadyRegistered from error


async def get_user(db: AsyncSession, actor: CurrentUser, user_id: uuid.UUID) -> User:
    if user_id != actor.id:
        require_admin(actor)
    user = await repository.find_by_id(db, user_id)
    if user is None:
        raise NotFoundError("User not found")
    return user


async def list_users(db: AsyncSession, pagination: Pagination) -> Sequence[User]:
    return await repository.list_not_deleted(db, pagination.limit, pagination.offset)


async def create_user(
    db: AsyncSession,
    data: UserCreate,
    role: UserRole = UserRole.CUSTOMER,
    is_email_verified: bool = False,
) -> User:
    await ensure_email_is_free(db, data.email)
    user = User(
        **data.model_dump(exclude={"password"}),
        hashed_password=await run_in_threadpool(hash_password, data.password),
        role=role,
        is_email_verified=is_email_verified,
    )
    return await save(db, user)


async def register_user(db: AsyncSession, data: UserCreate) -> User:
    user = await create_user(db, data)
    await bus.publish(UserRegistered(user_id=user.id, email=user.email))
    return user


async def update_user(
    db: AsyncSession, actor: CurrentUser, user_id: uuid.UUID, data: UserUpdate
) -> User:
    user = await get_user(db, actor, user_id)
    changes = data.model_dump(exclude_unset=True, exclude={"current_password"})
    if ADMIN_ONLY_FIELDS & changes.keys():
        require_admin(actor)
    if user.id == actor.id and CREDENTIAL_FIELDS & changes.keys():
        await confirm_password(user, data.current_password)
    try:
        validate_document(
            changes.get("document_type", user.document_type),
            changes.get("document_number", user.document_number),
        )
    except ValueError as error:
        raise InvalidError(str(error)) from error
    if "email" in changes and changes["email"] != user.email:
        await ensure_email_is_free(db, changes["email"])
        changes.setdefault("is_email_verified", False)
    if "password" in changes:
        changes["hashed_password"] = await run_in_threadpool(
            hash_password, changes.pop("password")
        )
    for name, value in changes.items():
        setattr(user, name, value)
    return await save(db, user)


async def confirm_password(user: User, password: str | None) -> None:
    confirmed = password is not None and await run_in_threadpool(
        verify_password, password, user.hashed_password
    )
    if not confirmed:
        raise ForbiddenError("Current password is incorrect")


async def delete_user(
    db: AsyncSession, actor: CurrentUser, user_id: uuid.UUID
) -> None:
    user = await get_user(db, actor, user_id)
    user.soft_delete()
    await repository.save(db, user)


async def authenticate(db: AsyncSession, email: str, password: str) -> str:
    user = await repository.find_for_login(db, email.strip().lower())
    matches = await run_in_threadpool(
        verify_password, password, user.hashed_password if user else DUMMY_HASH
    )
    failure = UnauthorizedError("Incorrect email or password")
    if user is None or not user.is_active:
        raise failure
    now = datetime.now(UTC)
    if user.locked_until is not None:
        if user.locked_until > now:
            raise failure
        user.locked_until = None
        user.failed_login_attempts = 0
    if matches:
        user.failed_login_attempts = 0
        user.last_login_at = now
    else:
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.max_failed_login_attempts:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
    await repository.save(db, user)
    if not matches:
        raise failure
    return create_access_token(str(user.id))
