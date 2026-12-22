from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError


async def test_product_defaults(make_product):
    product = await make_product()

    assert isinstance(product.id, int)
    assert product.currency == "PEN"
    assert product.attributes == {}
    assert product.price == Decimal("2999.00")
    assert product.is_active is True
    assert product.is_featured is False


async def test_category_defaults(make_category):
    category = await make_category()

    assert category.sort_order == 0
    assert category.parent_id is None
    assert category.is_active is True


@pytest.mark.parametrize("field", ["sku", "slug"])
async def test_product_identifiers_are_unique(make_product, field):
    first = await make_product()

    with pytest.raises(IntegrityError):
        await make_product(**{"sku": "LAP-002", field: getattr(first, field)})


async def test_category_slug_is_unique(make_category):
    await make_category()

    with pytest.raises(IntegrityError):
        await make_category()


@pytest.mark.parametrize(
    "field", ["price", "compare_at_price", "cost_price", "weight_grams"]
)
async def test_negative_values_are_rejected(make_product, field):
    with pytest.raises(IntegrityError):
        await make_product(**{field: -1})


async def test_only_one_main_image_per_product(make_product, make_image):
    product = await make_product()
    await make_image(product, is_main=True)

    with pytest.raises(IntegrityError):
        await make_image(product, is_main=True)


async def test_deleted_main_image_frees_the_slot(db, make_product, make_image):
    product = await make_product()
    first = await make_image(product, is_main=True)
    first.soft_delete()
    await db.commit()

    second = await make_image(product, is_main=True)

    assert second.is_main is True
