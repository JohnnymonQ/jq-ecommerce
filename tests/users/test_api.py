import uuid

from app.core.security import CurrentUser
from app.modules.users import api
from app.shared.types import UserRole


async def test_get_user_returns_a_summary_without_secrets(db, make_user):
    user = await make_user()

    summary = await api.get_user(db, user.id)

    assert isinstance(summary, api.UserSummary)
    assert (summary.id, summary.email) == (user.id, user.email)
    assert not hasattr(summary, "hashed_password")


async def test_get_user_returns_none_for_unknown_user(db):
    assert await api.get_user(db, uuid.uuid4()) is None
    assert await api.load_current_user(db, uuid.uuid4()) is None


async def test_load_current_user(db, make_user):
    user = await make_user(role=UserRole.ADMIN)

    current_user = await api.load_current_user(db, user.id)

    assert current_user == CurrentUser(id=user.id, role=UserRole.ADMIN, is_active=True)
