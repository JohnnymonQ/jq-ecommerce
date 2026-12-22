import pytest

from app.core.events import bus
from app.modules.users.events import UserRegistered
from tests.conftest import PASSWORD

REGISTRATION = {
    "email": "new@example.com",
    "password": PASSWORD,
    "first_name": "Luis",
    "last_name": "Rojas",
}


@pytest.fixture
def published():
    events = []

    async def record(event):
        events.append(event)

    bus.subscribe(UserRegistered, record)
    yield events
    bus.unsubscribe(UserRegistered, record)


async def test_registration_publishes_user_registered(client, published):
    response = await client.post("/users", json=REGISTRATION)

    assert [(str(e.user_id), e.email) for e in published] == [
        (response.json()["id"], "new@example.com")
    ]


async def test_failed_registration_publishes_nothing(client, make_user, published):
    await make_user(email="new@example.com")

    await client.post("/users", json=REGISTRATION)

    assert published == []
