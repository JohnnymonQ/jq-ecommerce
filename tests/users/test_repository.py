from app.modules.users import repository


async def test_find_by_id_ignores_deleted_users(db, make_user):
    user = await make_user()
    assert await repository.find_by_id(db, user.id) is user

    user.soft_delete()
    await db.commit()

    assert await repository.find_by_id(db, user.id) is None
    assert await repository.find_for_login(db, user.email) is None
    assert await repository.email_exists(db, user.email) is True


async def test_list_not_deleted_is_paginated(db, make_user):
    await make_user(email="one@example.com")
    await make_user(email="two@example.com")

    users = await repository.list_not_deleted(db, limit=1, offset=1)

    assert len(users) == 1
