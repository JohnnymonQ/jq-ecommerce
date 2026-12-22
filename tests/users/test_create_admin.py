import pytest

from app.modules.users.create_admin import create_admin
from app.shared.types import UserRole
from app.modules.users.service import EmailAlreadyRegistered
from tests.conftest import PASSWORD


async def test_create_admin_creates_a_verified_admin(db):
    user = await create_admin(db, "Boss@Example.com", "Big", "Boss", PASSWORD)

    assert user.email == "boss@example.com"
    assert user.role is UserRole.ADMIN
    assert user.is_email_verified is True


async def test_create_admin_rejects_duplicate_email(db, make_user):
    await make_user(email="boss@example.com")

    with pytest.raises(EmailAlreadyRegistered):
        await create_admin(db, "boss@example.com", "Big", "Boss", PASSWORD)
