import pytest

from app.shared.types import UserRole


@pytest.fixture
def headers_for(make_user, auth_headers):
    async def factory(role):
        user = await make_user(email=f"{role.value}@example.com", role=role)
        return auth_headers(user)

    return factory


def product_payload(category, **values):
    return {
        "sku": "LAP-001",
        "name": "Lenovo IdeaPad 5",
        "short_description": "A laptop",
        "description": "A very good laptop",
        "price": "2999.00",
        "category_id": category.id,
    } | values


WRITES = [
    ("post", "/categories"),
    ("patch", "/categories/1"),
    ("delete", "/categories/1"),
    ("post", "/products"),
    ("patch", "/products/1"),
    ("delete", "/products/1"),
    ("post", "/products/1/images"),
    ("patch", "/products/1/images/1"),
    ("delete", "/products/1/images/1"),
]


@pytest.mark.parametrize("method,path", WRITES)
async def test_writes_require_a_token(client, method, path):
    response = await client.request(method, path, json={})

    assert response.status_code == 401


@pytest.mark.parametrize("method,path", WRITES)
async def test_customers_cannot_write(client, headers_for, method, path):
    headers = await headers_for(UserRole.CUSTOMER)
    body = {
        "name": "A",
        "sku": "A",
        "short_description": "A",
        "description": "A",
        "price": "1",
        "category_id": 1,
        "url": "https://cdn.example.com/a.jpg",
        "alt_text": "A",
    }
    if method == "patch" or path.endswith(("categories", "images")):
        body = {}

    response = await client.request(method, path, json=body, headers=headers)

    assert response.status_code in {403, 422}


async def test_category_lifecycle(client, headers_for):
    headers = await headers_for(UserRole.STAFF)

    created = await client.post(
        "/categories", json={"name": "Laptops"}, headers=headers
    )
    category_id = created.json()["id"]
    updated = await client.patch(
        f"/categories/{category_id}", json={"sort_order": 3}, headers=headers
    )
    listed = await client.get("/categories")
    read = await client.get("/categories/laptops")
    deleted = await client.delete(f"/categories/{category_id}", headers=headers)
    missing = await client.get("/categories/laptops")

    assert created.status_code == 201
    assert updated.json()["sort_order"] == 3
    assert [item["slug"] for item in listed.json()] == ["laptops"]
    assert read.json()["name"] == "Laptops"
    assert deleted.status_code == 204
    assert missing.status_code == 404


async def test_product_lifecycle(client, headers_for, make_category):
    headers = await headers_for(UserRole.ADMIN)
    category = await make_category()

    created = await client.post(
        "/products",
        json=product_payload(category, currency="USD", cost_price="100.00"),
        headers=headers,
    )
    product_id = created.json()["id"]
    image = await client.post(
        f"/products/{product_id}/images",
        json={"url": "https://cdn.example.com/a.jpg", "alt_text": "A"},
        headers=headers,
    )
    image_path = f"/products/{product_id}/images/{image.json()['id']}"
    changed = await client.patch(image_path, json={"is_main": True}, headers=headers)
    read = await client.get("/products/lenovo-ideapad-5")
    removed = await client.delete(image_path, headers=headers)
    updated = await client.patch(
        f"/products/{product_id}", json={"price": "2500"}, headers=headers
    )
    deleted = await client.delete(f"/products/{product_id}", headers=headers)
    missing = await client.get("/products/lenovo-ideapad-5")

    assert created.status_code == 201
    assert created.json()["cost_price"] == "100.00"
    assert image.status_code == 201
    assert changed.json()["is_main"] is True
    assert read.json()["currency"] == "USD"
    assert read.json()["images"][0]["is_main"] is True
    assert removed.status_code == 204
    assert updated.json()["images"] == []
    assert deleted.status_code == 204
    assert missing.status_code == 404


@pytest.mark.parametrize(
    "role,sees_cost",
    [
        (None, False),
        (UserRole.CUSTOMER, False),
        (UserRole.STAFF, False),
        (UserRole.ADMIN, True),
    ],
)
async def test_only_admins_see_cost_price(
    client, headers_for, make_product, role, sees_cost
):
    await make_product(cost_price=100)
    headers = await headers_for(role) if role else {}

    read = await client.get("/products/lap-001", headers=headers)
    listed = await client.get("/products", headers=headers)

    assert ("cost_price" in read.json()) is sees_cost
    assert ("cost_price" in listed.json()[0]) is sees_cost


async def test_staff_cannot_send_cost_price(client, headers_for, make_category):
    headers = await headers_for(UserRole.STAFF)
    category = await make_category()

    response = await client.post(
        "/products",
        json=product_payload(category, cost_price="1"),
        headers=headers,
    )

    assert response.status_code == 403


@pytest.mark.parametrize(
    "role,status_code",
    [(None, 404), (UserRole.CUSTOMER, 404), (UserRole.STAFF, 200)],
)
async def test_inactive_products_are_hidden_from_the_public(
    client, headers_for, make_product, role, status_code
):
    await make_product(is_active=False)
    headers = await headers_for(role) if role else {}

    response = await client.get("/products/lap-001", headers=headers)

    assert response.status_code == status_code


async def test_list_products_filters(client, make_product):
    await make_product("A", currency="USD")
    await make_product("B")

    response = await client.get("/products", params={"currency": "USD"})
    invalid = await client.get("/products", params={"currency": "EUR"})

    assert [item["sku"] for item in response.json()] == ["A"]
    assert invalid.status_code == 422


async def test_out_of_range_id_is_rejected(client, headers_for):
    headers = await headers_for(UserRole.ADMIN)

    response = await client.delete("/products/99999999999", headers=headers)

    assert response.status_code == 422
