from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CHAR,
    CheckConstraint,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    false,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.shared.models import BaseModel
from app.shared.types import Currency


class Category(BaseModel):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text)
    parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id"), index=True
    )
    image_url: Mapped[str | None] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(default=0, server_default=text("0"))


class ProductImage(BaseModel):
    __tablename__ = "product_images"
    __table_args__ = (
        Index(
            "uq_product_images_main",
            "product_id",
            unique=True,
            postgresql_where=text("is_main AND deleted_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    url: Mapped[str] = mapped_column(String(500))
    alt_text: Mapped[str] = mapped_column(String(255))
    sort_order: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    is_main: Mapped[bool] = mapped_column(default=False, server_default=false())


class Product(BaseModel):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("price >= 0", name="price_not_negative"),
        CheckConstraint("compare_at_price >= 0", name="compare_at_price_not_negative"),
        CheckConstraint("cost_price >= 0", name="cost_price_not_negative"),
        CheckConstraint("weight_grams >= 0", name="weight_grams_not_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(220), unique=True, index=True)
    short_description: Mapped[str] = mapped_column(String(500))
    description: Mapped[str] = mapped_column(Text)
    brand: Mapped[str | None] = mapped_column(String(100), index=True)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    compare_at_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    cost_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(
        CHAR(3), default=Currency.PEN, server_default=Currency.PEN.value
    )
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    attributes: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    weight_grams: Mapped[int | None]
    is_featured: Mapped[bool] = mapped_column(default=False, server_default=false())
    meta_title: Mapped[str | None] = mapped_column(String(200))
    meta_description: Mapped[str | None] = mapped_column(String(500))

    images: Mapped[list[ProductImage]] = relationship(
        primaryjoin=lambda: (Product.id == ProductImage.product_id)
        & ProductImage.deleted_at.is_(None),
        order_by=lambda: (ProductImage.sort_order, ProductImage.id),
        viewonly=True,
        lazy="raise",
    )
