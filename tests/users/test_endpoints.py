import uuid

import pytest
from sqlalchemy import select

from app.core.security import verify_password
from app.modules.users.models import User
from app.shared.types import UserRole
from tests.conftest import PASSWORD

REGISTRATION = {
    "email": "New@Example.com",
    "password": PASSWORD,
    "first_name": "Luis",
    "last_name": "Rojas",
}
PRIVATE_FIELDS = {"password", "hashed_password", "failed_login_attempts", "locked_until"}


async def fetch(db, user_id):
    return await db.scalar(
        select(User)
        .where(User.id == user_id)
        .execution_options(populate_existing=True)
    )


async def test_register_creates_a_customer(client, db):
    response = await client.post("/users", json=REGISTRATION)

    body = response.json()
    assert response.status_code == 201
    assert body["email"] == "new@example.com"
    assert body["role"] == "customer"
    assert PRIVATE_FIELDS.isdisjoint(body)
    stored = await fetch(db, uuid.UUID(body["id"]))
    assert verify_password(PASSWORD, stored.hashed_password)


async def test_register_cannot_choose_a_role(client):
    response = await client.post("/users", json={**REGISTRATION, "role": "admin"})

    assert response.status_code == 422


async def test_register_rejects_duplicate_email(client, make_user):
    await make_user(email="new@example.com")

    response = await client.post("/users", json=REGISTRATION)

    assert response.status_code == 409


async def test_email_of_deleted_user_stays_reserved(client, db, make_user):
    user = await make_user(email="new@example.com")
    user.soft_delete()
    await db.commit()

    response = await client.post("/users", json=REGISTRATION)

    assert response.status_code == 409


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/users"),
        ("get", "/users/me"),
        ("get", f"/users/{uuid.uuid4()}"),
        ("patch", f"/users/{uuid.uuid4()}"),
        ("delete", f"/users/{uuid.uuid4()}"),
    ],
)
async def test_protected_endpoints_require_a_token(client, method, path):
    response = await client.request(method, path)

    assert response.status_code == 401


async def test_me_returns_the_current_user(client, make_user, auth_headers):
    user = await make_user()

    response = await client.get("/users/me", headers=auth_headers(user))

    assert response.status_code == 200
    assert response.json()["id"] == str(user.id)
    assert PRIVATE_FIELDS.isdisjoint(response.json())


@pytest.mark.parametrize("role", [UserRole.CUSTOMER, UserRole.STAFF])
async def test_only_admins_can_list_users(client, make_user, auth_headers, role):
    user = await make_user(role=role)

    response = await client.get("/users", headers=auth_headers(user))

    assert response.status_code == 403


async def test_admin_lists_users_without_deleted_ones(
    client, db, make_user, auth_headers
):
    admin = await make_user(email="admin@example.com", role=UserRole.ADMIN)
    kept = await make_user(email="kept@example.com")
    removed = await make_user(email="removed@example.com")
    removed.soft_delete()
    await db.commit()

    response = await client.get("/users", headers=auth_headers(admin))

    ids = {item["id"] for item in response.json()}
    assert response.status_code == 200
    assert ids == {str(admin.id), str(kept.id)}


async def test_list_users_is_paginated(client, make_user, auth_headers):
    admin = await make_user(email="admin@example.com", role=UserRole.ADMIN)
    await make_user(email="one@example.com")

    page = await client.get("/users?limit=1&offset=1", headers=auth_headers(admin))
    too_big = await client.get("/users?limit=101", headers=auth_headers(admin))

    assert len(page.json()) == 1
    assert too_big.status_code == 422


@pytest.mark.parametrize("method", ["get", "patch", "delete"])
async def test_customer_cannot_access_another_user(
    client, make_user, auth_headers, method
):
    user = await make_user()
    other = await make_user(email="other@example.com")

    response = await client.request(
        method,
        f"/users/{other.id}",
        headers=auth_headers(user),
        json={"first_name": "Hacked"} if method == "patch" else None,
    )

    assert response.status_code == 403


async def test_admin_can_read_another_user(client, make_user, auth_headers):
    admin = await make_user(email="admin@example.com", role=UserRole.ADMIN)
    other = await make_user()

    response = await client.get(f"/users/{other.id}", headers=auth_headers(admin))

    assert response.status_code == 200
    assert response.json()["id"] == str(other.id)


async def test_admin_gets_404_for_unknown_user(client, make_user, auth_headers):
    admin = await make_user(role=UserRole.ADMIN)

    response = await client.get(f"/users/{uuid.uuid4()}", headers=auth_headers(admin))

    assert response.status_code == 404


async def test_owner_updates_own_profile(client, make_user, auth_headers):
    user = await make_user()

    response = await client.patch(
        f"/users/{user.id}",
        headers=auth_headers(user),
        json={"first_name": "Maria", "phone": "+51999999999"},
    )

    assert response.status_code == 200
    assert response.json()["first_name"] == "Maria"
    assert response.json()["phone"] == "+51999999999"


@pytest.mark.parametrize(
    "change",
    [{"role": "admin"}, {"is_active": False}, {"is_email_verified": True}],
)
async def test_owner_cannot_change_admin_fields(
    client, make_user, auth_headers, change
):
    user = await make_user()

    response = await client.patch(
        f"/users/{user.id}", headers=auth_headers(user), json=change
    )

    assert response.status_code == 403


async def test_admin_changes_admin_fields(client, make_user, auth_headers):
    admin = await make_user(email="admin@example.com", role=UserRole.ADMIN)
    other = await make_user()

    response = await client.patch(
        f"/users/{other.id}",
        headers=auth_headers(admin),
        json={"role": "staff", "is_email_verified": True, "is_active": False},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "staff"
    assert response.json()["is_email_verified"] is True
    assert response.json()["is_active"] is False


@pytest.mark.parametrize(
    "change", [{"email": "changed@example.com"}, {"password": "another-password"}]
)
@pytest.mark.parametrize("proof", [{}, {"current_password": "wrong-password"}])
async def test_owner_needs_current_password_for_credentials(
    client, make_user, auth_headers, change, proof
):
    user = await make_user()

    response = await client.patch(
        f"/users/{user.id}", headers=auth_headers(user), json={**change, **proof}
    )

    assert response.status_code == 403


async def test_owner_changes_password(client, db, make_user, auth_headers):
    user = await make_user()

    response = await client.patch(
        f"/users/{user.id}",
        headers=auth_headers(user),
        json={"password": "another-password", "current_password": PASSWORD},
    )

    assert response.status_code == 200
    stored = await fetch(db, user.id)
    assert verify_password("another-password", stored.hashed_password)


async def test_new_email_must_be_verified_again(client, make_user, auth_headers):
    user = await make_user(is_email_verified=True)

    response = await client.patch(
        f"/users/{user.id}",
        headers=auth_headers(user),
        json={"email": "Changed@Example.com", "current_password": PASSWORD},
    )

    assert response.json()["email"] == "changed@example.com"
    assert response.json()["is_email_verified"] is False


async def test_update_rejects_taken_email(client, make_user, auth_headers):
    admin = await make_user(email="admin@example.com", role=UserRole.ADMIN)
    other = await make_user()

    response = await client.patch(
        f"/users/{other.id}",
        headers=auth_headers(admin),
        json={"email": "admin@example.com"},
    )

    assert response.status_code == 409


async def test_update_validates_document_against_stored_type(
    client, make_user, auth_headers
):
    user = await make_user(document_type="DNI", document_number="12345678")

    invalid = await client.patch(
        f"/users/{user.id}",
        headers=auth_headers(user),
        json={"document_number": "123"},
    )
    valid = await client.patch(
        f"/users/{user.id}",
        headers=auth_headers(user),
        json={"document_number": "87654321"},
    )

    assert invalid.status_code == 422
    assert valid.status_code == 200
    assert valid.json()["document_number"] == "87654321"


async def test_delete_is_soft(client, db, make_user, auth_headers):
    admin = await make_user(email="admin@example.com", role=UserRole.ADMIN)
    user = await make_user()

    response = await client.delete(f"/users/{user.id}", headers=auth_headers(admin))
    after = await client.get(f"/users/{user.id}", headers=auth_headers(admin))

    assert response.status_code == 204
    assert after.status_code == 404
    stored = await fetch(db, user.id)
    assert stored.deleted_at is not None
    assert stored.is_active is False


async def test_deleted_user_token_stops_working(client, make_user, auth_headers):
    user = await make_user()
    headers = auth_headers(user)

    await client.delete(f"/users/{user.id}", headers=headers)
    response = await client.get("/users/me", headers=headers)

    assert response.status_code == 401
