import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.modules.users.models import User
from app.shared.types import UserRole


async def test_user_defaults(make_user):
    user = await make_user()

    assert isinstance(user.id, uuid.UUID)
    assert user.role is UserRole.CUSTOMER
    assert user.is_active is True
    assert user.is_email_verified is False
    assert user.accepts_marketing is False
    assert user.failed_login_attempts == 0
    assert user.created_at is not None
    assert user.updated_at is not None
    assert user.deleted_at is None


def test_email_is_stored_lowercased():
    assert User(email="  Ana@Example.COM ").email == "ana@example.com"


async def test_email_is_unique(make_user):
    await make_user(email="ana@example.com")

    with pytest.raises(IntegrityError):
        await make_user(email="ANA@example.com")
