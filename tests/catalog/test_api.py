from decimal import Decimal

from app.modules.catalog import api


async def test_get_product_returns_a_summary(db, make_product):
    product = await make_product(cost_price=Decimal("1.00"))

    summary = await api.get_product(db, product.id)

    assert summary == api.ProductSummary(
        id=product.id,
        sku="LAP-001",
        name="Lenovo IdeaPad 5",
        price=Decimal("2999.00"),
        currency="PEN",
        is_active=True,
    )


async def test_product_in_a_hidden_category_is_not_active(
    db, make_category, make_product
):
    category = await make_category(is_active=False)
    product = await make_product(category=category)

    assert (await api.get_product(db, product.id)).is_active is False


async def test_get_product_ignores_missing_and_deleted(db, make_product):
    product = await make_product()
    product.soft_delete()
    await db.commit()

    assert await api.get_product(db, product.id) is None
    assert await api.get_product(db, 999) is None
