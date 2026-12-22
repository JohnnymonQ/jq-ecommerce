import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.database import SessionDep
from app.core.security import CurrentUserDep, require_admin
from app.modules.users import service
from app.modules.users.models import User
from app.modules.users.schemas import Token, UserCreate, UserPublic, UserUpdate
from app.shared.types import Pagination

router = APIRouter()


@router.post("/auth/login", tags=["auth"])
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()], db: SessionDep
) -> Token:
    token = await service.authenticate(db, form.username, form.password)
    return Token(access_token=token)


@router.post(
    "/users",
    tags=["users"],
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
)
async def register_user(data: UserCreate, db: SessionDep) -> User:
    return await service.register_user(db, data)


@router.get(
    "/users",
    tags=["users"],
    response_model=list[UserPublic],
    dependencies=[Depends(require_admin)],
)
async def list_users(
    db: SessionDep, pagination: Annotated[Pagination, Query()]
) -> Sequence[User]:
    return await service.list_users(db, pagination)


@router.get("/users/me", tags=["users"], response_model=UserPublic)
async def read_current_user(current_user: CurrentUserDep, db: SessionDep) -> User:
    return await service.get_user(db, current_user, current_user.id)


@router.get("/users/{user_id}", tags=["users"], response_model=UserPublic)
async def read_user(
    user_id: uuid.UUID, current_user: CurrentUserDep, db: SessionDep
) -> User:
    return await service.get_user(db, current_user, user_id)


@router.patch("/users/{user_id}", tags=["users"], response_model=UserPublic)
async def update_user(
    user_id: uuid.UUID,
    data: UserUpdate,
    current_user: CurrentUserDep,
    db: SessionDep,
) -> User:
    return await service.update_user(db, current_user, user_id, data)


@router.delete(
    "/users/{user_id}", tags=["users"], status_code=status.HTTP_204_NO_CONTENT
)
async def delete_user(
    user_id: uuid.UUID, current_user: CurrentUserDep, db: SessionDep
) -> None:
    await service.delete_user(db, current_user, user_id)
