import uuid
from decimal import Decimal

import pytest

from app.core.events import bus
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidError,
    NotFoundError,
)
from app.core.security import CurrentUser
from app.modules.catalog import service
from app.modules.catalog.events import ProductCreated
from app.modules.catalog.schemas import (
    CategoryCreate,
    CategoryUpdate,
    ImageCreate,
    ImageUpdate,
    ProductCreate,
    ProductUpdate,
)
from app.shared.types import UserRole

ADMIN = CurrentUser(id=uuid.uuid4(), role=UserRole.ADMIN, is_active=True)
STAFF = CurrentUser(id=uuid.uuid4(), role=UserRole.STAFF, is_active=True)


def product_data(category, **values):
    return ProductCreate(
        **{
            "sku": "LAP-001",
            "name": "Lenovo IdeaPad 5",
            "short_description": "A laptop",
            "description": "A very good laptop",
            "price": "2999.00",
            "category_id": category.id,
        }
        | values
    )


def image_data(**values):
    return ImageCreate(
        **{"url": "https://cdn.example.com/a.jpg", "alt_text": "A"} | values
    )


@pytest.fixture
def published():
    events = []

    async def record(event):
        events.append(event)

    bus.subscribe(ProductCreated, record)
    yield events
    bus.unsubscribe(ProductCreated, record)


@pytest.mark.parametrize(
    "name,slug",
    [("Zapatillas Niño 2", "zapatillas-nino-2"), ("  A -- B!  ", "a-b")],
)
def test_slugify(name, slug):
    assert service.slugify(name, 120) == slug


def test_slugify_rejects_names_without_usable_characters():
    with pytest.raises(InvalidError):
        service.slugify("!!!", 120)


async def test_create_product_generates_slug_and_publishes(
    db, make_category, published
):
    category = await make_category()

    product = await service.create_product(db, ADMIN, product_data(category))

    assert product.slug == "lenovo-ideapad-5"
    assert product.images == []
    assert published == [ProductCreated(product_id=product.id, sku="LAP-001")]


@pytest.mark.parametrize("values", [{"slug": "other"}, {"sku": "OTHER"}])
async def test_duplicate_product_is_a_conflict(db, make_category, published, values):
    category = await make_category()
    await service.create_product(db, ADMIN, product_data(category))

    with pytest.raises(ConflictError):
        await service.create_product(db, ADMIN, product_data(category, **values))

    assert len(published) == 1


async def test_product_requires_an_existing_category(db, make_category):
    category = await make_category()
    category.soft_delete()
    await db.commit()

    with pytest.raises(InvalidError):
        await service.create_product(db, ADMIN, product_data(category))


async def test_staff_cannot_set_cost_price(db, make_category, make_product):
    category = await make_category()
    product = await make_product(category=category)

    with pytest.raises(ForbiddenError):
        await service.create_product(
            db, STAFF, product_data(category, sku="B", cost_price="1")
        )
    with pytest.raises(ForbiddenError):
        await service.update_product(
            db, STAFF, product.id, ProductUpdate(cost_price=None)
        )


async def test_update_product(db, make_product):
    product = await make_product()

    updated = await service.update_product(
        db, ADMIN, product.id, ProductUpdate(price="10.50", currency="USD")
    )

    assert (updated.price, updated.currency) == (Decimal("10.50"), "USD")


async def test_delete_product_deletes_its_images(db, make_product, make_image):
    product = await make_product()
    image = await make_image(product)

    await service.delete_product(db, product.id)

    await db.refresh(image)
    assert image.deleted_at is not None
    with pytest.raises(NotFoundError):
        await service.delete_product(db, product.id)


async def test_new_main_image_replaces_the_previous_one(db, make_product):
    product = await make_product()
    first = await service.add_image(db, product.id, image_data(is_main=True))
    second = await service.add_image(db, product.id, image_data(is_main=True))
    await db.refresh(first)
    assert (first.is_main, second.is_main) == (False, True)

    await service.update_image(db, product.id, first.id, ImageUpdate(is_main=True))

    await db.refresh(first)
    await db.refresh(second)
    assert (first.is_main, second.is_main) == (True, False)


async def test_image_must_belong_to_the_product(db, make_product, make_image):
    owner = await make_product("A")
    other = await make_product("B")
    image = await make_image(owner)

    with pytest.raises(NotFoundError):
        await service.delete_image(db, other.id, image.id)


async def test_category_parent_must_exist(db):
    with pytest.raises(InvalidError):
        await service.create_category(db, CategoryCreate(name="A", parent_id=999))


async def test_category_cannot_be_its_own_ancestor(db, make_category):
    root = await make_category(slug="root")
    child = await make_category(slug="child", parent_id=root.id)

    for parent_id in (root.id, child.id):
        with pytest.raises(InvalidError):
            await service.update_category(
                db, root.id, CategoryUpdate(parent_id=parent_id)
            )


async def test_duplicate_category_slug_is_a_conflict(db, make_category):
    await make_category()

    with pytest.raises(ConflictError):
        await service.create_category(db, CategoryCreate(name="Laptops"))


async def test_category_in_use_cannot_be_deleted(db, make_category, make_product):
    root = await make_category(slug="root")
    child = await make_category(slug="child", parent_id=root.id)
    product = await make_product(category=child)

    for category_id in (root.id, child.id):
        with pytest.raises(ConflictError):
            await service.delete_category(db, category_id)

    await service.delete_product(db, product.id)
    await service.delete_category(db, child.id)
    await service.delete_category(db, root.id)
