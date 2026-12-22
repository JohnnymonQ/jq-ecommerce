import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.security import create_access_token, decode_access_token
from app.modules.users.models import User
from tests.conftest import PASSWORD


async def login(client, email="ana@example.com", password=PASSWORD):
    return await client.post(
        "/auth/login", data={"username": email, "password": password}
    )


async def fetch(db, user):
    return await db.scalar(
        select(User)
        .where(User.id == user.id)
        .execution_options(populate_existing=True)
    )


async def test_login_returns_a_bearer_token(client, db, make_user):
    user = await make_user()

    response = await login(client, email="ANA@Example.com")

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert decode_access_token(response.json()["access_token"]) == str(user.id)
    assert (await fetch(db, user)).last_login_at is not None


@pytest.mark.parametrize(
    "email,password",
    [("ana@example.com", "wrong-password"), ("ghost@example.com", PASSWORD)],
)
async def test_login_rejects_bad_credentials(client, make_user, email, password):
    await make_user()

    response = await login(client, email, password)

    assert response.status_code == 401
    assert response.json() == {"detail": "Incorrect email or password"}


@pytest.mark.parametrize("state", ["inactive", "deleted"])
async def test_login_rejects_disabled_accounts(client, db, make_user, state):
    user = await make_user()
    if state == "inactive":
        user.is_active = False
    else:
        user.soft_delete()
    await db.commit()

    response = await login(client)

    assert response.status_code == 401


async def test_account_locks_after_too_many_failures(client, db, make_user):
    user = await make_user()

    for _ in range(settings.max_failed_login_attempts):
        await login(client, password="wrong-password")
    response = await login(client)

    assert response.status_code == 401
    assert (await fetch(db, user)).locked_until > datetime.now(UTC)


async def test_expired_lock_allows_login_and_resets_counter(client, db, make_user):
    user = await make_user(
        failed_login_attempts=settings.max_failed_login_attempts,
        locked_until=datetime.now(UTC) - timedelta(minutes=1),
    )

    response = await login(client)

    assert response.status_code == 200
    stored = await fetch(db, user)
    assert stored.failed_login_attempts == 0
    assert stored.locked_until is None


async def test_one_failure_after_expired_lock_does_not_lock_again(
    client, db, make_user
):
    user = await make_user(
        failed_login_attempts=settings.max_failed_login_attempts,
        locked_until=datetime.now(UTC) - timedelta(minutes=1),
    )

    await login(client, password="wrong-password")

    stored = await fetch(db, user)
    assert stored.failed_login_attempts == 1
    assert stored.locked_until is None


@pytest.mark.parametrize(
    "token",
    [
        "garbage",
        create_access_token("not-a-uuid"),
        create_access_token(str(uuid.uuid4())),
    ],
)
async def test_invalid_tokens_are_rejected(client, token):
    response = await client.get(
        "/users/me", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 401


async def test_inactive_user_token_is_rejected(client, db, make_user, auth_headers):
    user = await make_user()
    user.is_active = False
    await db.commit()

    response = await client.get("/users/me", headers=auth_headers(user))

    assert response.status_code == 401
