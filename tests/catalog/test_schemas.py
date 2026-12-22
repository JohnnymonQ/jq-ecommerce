from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.catalog.schemas import (
    CategoryCreate,
    CategoryUpdate,
    ImageCreate,
    ImageUpdate,
    ProductCreate,
    ProductUpdate,
)
from app.shared.types import Currency

PRODUCT = {
    "sku": "LAP-001",
    "name": "Lenovo IdeaPad 5",
    "short_description": "A laptop",
    "description": "A very good laptop",
    "price": "2999.00",
    "category_id": 1,
}


def test_product_defaults_to_soles():
    product = ProductCreate(**PRODUCT)

    assert product.currency is Currency.PEN
    assert product.price == Decimal("2999.00")
    assert product.slug is None
    assert product.attributes == {}


def test_product_accepts_dollars():
    assert ProductCreate(**PRODUCT, currency="USD").currency is Currency.USD


@pytest.mark.parametrize(
    "values",
    [
        {"currency": "EUR"},
        {"price": "-1"},
        {"price": "1.001"},
        {"price": "10000000000.00"},
        {"slug": "Not A Slug"},
        {"sku": "  "},
        {"category_id": 0},
        {"weight_grams": -5},
        {"stock": 3},
    ],
)
def test_product_rejects_invalid_values(values):
    with pytest.raises(ValidationError):
        ProductCreate(**PRODUCT | values)


@pytest.mark.parametrize(
    "schema,field",
    [
        (ProductUpdate, "price"),
        (ProductUpdate, "currency"),
        (ProductUpdate, "category_id"),
        (ProductUpdate, "slug"),
        (CategoryUpdate, "name"),
        (CategoryUpdate, "is_active"),
        (ImageUpdate, "url"),
    ],
)
def test_updates_reject_null_for_required_columns(schema, field):
    with pytest.raises(ValidationError):
        schema(**{field: None})


def test_updates_allow_clearing_optional_columns():
    assert ProductUpdate(brand=None).model_dump(exclude_unset=True) == {"brand": None}
    assert CategoryUpdate(parent_id=None).model_fields_set == {"parent_id"}


@pytest.mark.parametrize("url", ["javascript:alert(1)", "not-a-url", "ftp://x/a.jpg"])
def test_image_urls_must_be_http(url):
    with pytest.raises(ValidationError):
        ImageCreate(url=url, alt_text="A")


def test_category_image_url_must_be_http():
    with pytest.raises(ValidationError):
        CategoryCreate(name="Laptops", image_url="javascript:alert(1)")
