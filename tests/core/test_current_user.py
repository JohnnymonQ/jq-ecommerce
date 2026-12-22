import uuid

import pytest
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.exceptions import register_exception_handlers
from app.core.security import (
    CurrentUser,
    CurrentUserDep,
    create_access_token,
    register_user_loader,
    require_admin,
)
from app.shared.types import UserRole

ADMIN = CurrentUser(id=uuid.uuid4(), role=UserRole.ADMIN, is_active=True)
CUSTOMER = CurrentUser(id=uuid.uuid4(), role=UserRole.CUSTOMER, is_active=True)
INACTIVE = CurrentUser(id=uuid.uuid4(), role=UserRole.ADMIN, is_active=False)
USERS = {user.id: user for user in (ADMIN, CUSTOMER, INACTIVE)}

app = FastAPI()
register_exception_handlers(app)


@app.get("/who")
async def who(current_user: CurrentUserDep):
    return {"id": str(current_user.id)}


@app.get("/admin", dependencies=[Depends(require_admin)])
async def admin():
    return {}


@pytest.fixture
async def client():
    async def load(db, user_id):
        return USERS.get(user_id)

    previous = register_user_loader(load)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as http_client:
        yield http_client
    register_user_loader(previous)


async def get(client, path, user_id):
    token = create_access_token(str(user_id))
    return await client.get(path, headers={"Authorization": f"Bearer {token}"})


async def test_current_user_comes_from_the_registered_loader(client):
    response = await get(client, "/who", CUSTOMER.id)

    assert response.json() == {"id": str(CUSTOMER.id)}


@pytest.mark.parametrize("user_id", [INACTIVE.id, uuid.uuid4()])
async def test_unknown_or_inactive_user_is_rejected(client, user_id):
    response = await get(client, "/who", user_id)

    assert response.status_code == 401


@pytest.mark.parametrize("user,status_code", [(ADMIN, 200), (CUSTOMER, 403)])
async def test_require_admin(client, user, status_code):
    response = await get(client, "/admin", user.id)

    assert response.status_code == status_code
