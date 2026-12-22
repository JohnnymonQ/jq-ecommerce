from decimal import Decimal

import pytest

from app.modules.catalog.models import Category, Product, ProductImage


@pytest.fixture
def make_category(db):
    async def factory(slug="laptops", name="Laptops", **fields):
        category = Category(slug=slug, name=name, **fields)
        db.add(category)
        await db.commit()
        await db.refresh(category)
        return category

    return factory


@pytest.fixture
def make_product(db, make_category):
    async def factory(sku="LAP-001", category=None, **fields):
        if category is None:
            category = await make_category(slug=f"category-{sku.lower()}")
        values = {
            "name": "Lenovo IdeaPad 5",
            "slug": sku.lower(),
            "short_description": "A laptop",
            "description": "A very good laptop",
            "price": Decimal("2999.00"),
        } | fields
        product = Product(sku=sku, category_id=category.id, **values)
        db.add(product)
        await db.commit()
        await db.refresh(product)
        return product

    return factory


@pytest.fixture
def make_image(db):
    async def factory(product, **fields):
        values = {"url": "https://cdn.example.com/a.jpg", "alt_text": "A"} | fields
        image = ProductImage(product_id=product.id, **values)
        db.add(image)
        await db.commit()
        await db.refresh(image)
        return image

    return factory
