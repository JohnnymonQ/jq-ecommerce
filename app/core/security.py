import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import SessionDep
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.shared.types import UserRole

password_hash = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")
optional_oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="auth/login", auto_error=False
)


@dataclass(frozen=True)
class CurrentUser:
    id: uuid.UUID
    role: UserRole
    is_active: bool


UserLoader = Callable[[AsyncSession, uuid.UUID], Awaitable[CurrentUser | None]]

_user_loader: UserLoader | None = None


def register_user_loader(loader: UserLoader | None) -> UserLoader | None:
    global _user_loader
    previous, _user_loader = _user_loader, loader
    return previous


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)


def create_access_token(subject: str, expires_delta: timedelta | None = None) -> str:
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    issued_at = datetime.now(UTC)
    claims = {"sub": subject, "iat": issued_at, "exp": issued_at + expires_delta}
    return jwt.encode(
        claims,
        settings.secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> str:
    claims = jwt.decode(
        token,
        settings.secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "sub"]},
    )
    return claims["sub"]


async def get_current_user(
    db: SessionDep, token: Annotated[str, Depends(oauth2_scheme)]
) -> CurrentUser:
    try:
        user_id = uuid.UUID(decode_access_token(token))
    except (jwt.InvalidTokenError, ValueError) as error:
        raise UnauthorizedError from error
    if _user_loader is None:
        raise RuntimeError("No user loader registered")
    user = await _user_loader(db, user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError
    return user


CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]


async def get_optional_user(
    db: SessionDep, token: Annotated[str | None, Depends(optional_oauth2_scheme)]
) -> CurrentUser | None:
    if token is None:
        return None
    return await get_current_user(db, token)


OptionalUserDep = Annotated[CurrentUser | None, Depends(get_optional_user)]


def require_admin(current_user: CurrentUserDep) -> None:
    if current_user.role is not UserRole.ADMIN:
        raise ForbiddenError


def require_staff(current_user: CurrentUserDep) -> None:
    if current_user.role not in {UserRole.ADMIN, UserRole.STAFF}:
        raise ForbiddenError
