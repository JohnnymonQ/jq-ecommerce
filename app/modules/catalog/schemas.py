from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, ClassVar, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    StringConstraints,
    TypeAdapter,
    model_validator,
)

from app.shared.types import Currency, Pagination

MAX_INT = 2_147_483_647

url_adapter = TypeAdapter(HttpUrl)


def validate_url(value: str) -> str:
    url_adapter.validate_python(value)
    return value


def text_of(max_length: int) -> type[str]:
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length),
    ]


def slug_of(max_length: int) -> type[str]:
    return Annotated[
        str,
        Field(max_length=max_length, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$"),
    ]


Id = Annotated[int, Field(ge=1, le=MAX_INT)]
Count = Annotated[int, Field(ge=0, le=MAX_INT)]
SortOrder = Annotated[int, Field(ge=-MAX_INT, le=MAX_INT)]
Price = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Url = Annotated[str, Field(max_length=500), AfterValidator(validate_url)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Update(Input):
    required_columns: ClassVar[set[str]] = set()

    @model_validator(mode="after")
    def reject_null_for_required_columns(self) -> Self:
        for name in self.required_columns & self.model_fields_set:
            if getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class CategoryCreate(Input):
    name: text_of(100)
    slug: slug_of(120) | None = None
    description: str | None = None
    parent_id: Id | None = None
    image_url: Url | None = None
    sort_order: SortOrder = 0
    is_active: bool = True


class CategoryUpdate(Update):
    required_columns = {"name", "slug", "sort_order", "is_active"}

    name: text_of(100) | None = None
    slug: slug_of(120) | None = None
    description: str | None = None
    parent_id: Id | None = None
    image_url: Url | None = None
    sort_order: SortOrder | None = None
    is_active: bool | None = None


class ProductCreate(Input):
    sku: text_of(64)
    name: text_of(200)
    slug: slug_of(220) | None = None
    short_description: text_of(500)
    description: str
    brand: text_of(100) | None = None
    price: Price
    compare_at_price: Price | None = None
    cost_price: Price | None = None
    currency: Currency = Currency.PEN
    category_id: Id
    attributes: dict[str, Any] = Field(default_factory=dict)
    weight_grams: Count | None = None
    is_active: bool = True
    is_featured: bool = False
    meta_title: text_of(200) | None = None
    meta_description: text_of(500) | None = None


class ProductUpdate(Update):
    required_columns = {
        "sku",
        "name",
        "slug",
        "short_description",
        "description",
        "price",
        "currency",
        "category_id",
        "attributes",
        "is_active",
        "is_featured",
    }

    sku: text_of(64) | None = None
    name: text_of(200) | None = None
    slug: slug_of(220) | None = None
    short_description: text_of(500) | None = None
    description: str | None = None
    brand: text_of(100) | None = None
    price: Price | None = None
    compare_at_price: Price | None = None
    cost_price: Price | None = None
    currency: Currency | None = None
    category_id: Id | None = None
    attributes: dict[str, Any] | None = None
    weight_grams: Count | None = None
    is_active: bool | None = None
    is_featured: bool | None = None
    meta_title: text_of(200) | None = None
    meta_description: text_of(500) | None = None


class ImageCreate(Input):
    url: Url
    alt_text: text_of(255)
    sort_order: SortOrder = 0
    is_main: bool = False


class ImageUpdate(Update):
    required_columns = {"url", "alt_text", "sort_order", "is_main"}

    url: Url | None = None
    alt_text: text_of(255) | None = None
    sort_order: SortOrder | None = None
    is_main: bool | None = None


class ProductFilters(Pagination):
    category: str | None = None
    brand: str | None = None
    is_featured: bool | None = None
    currency: Currency | None = None


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CategoryPublic(Output):
    id: int
    name: str
    slug: str
    description: str | None
    parent_id: int | None
    image_url: str | None
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ImagePublic(Output):
    id: int
    product_id: int
    url: str
    alt_text: str
    sort_order: int
    is_main: bool
    created_at: datetime


class ProductPublic(Output):
    id: int
    sku: str
    name: str
    slug: str
    short_description: str
    description: str
    brand: str | None
    price: Decimal
    compare_at_price: Decimal | None
    currency: Currency
    category_id: int
    attributes: dict[str, Any]
    weight_grams: int | None
    is_active: bool
    is_featured: bool
    meta_title: str | None
    meta_description: str | None
    images: list[ImagePublic]
    created_at: datetime
    updated_at: datetime


class ProductAdmin(ProductPublic):
    cost_price: Decimal | None
