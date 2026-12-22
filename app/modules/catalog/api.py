from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalog import repository
from app.shared.types import Currency


@dataclass(frozen=True)
class ProductSummary:
    id: int
    sku: str
    name: str
    price: Decimal
    currency: Currency
    is_active: bool


async def get_product(db: AsyncSession, product_id: int) -> ProductSummary | None:
    product = await repository.find_product(db, product_id)
    if product is None:
        return None
    return ProductSummary(
        id=product.id,
        sku=product.sku,
        name=product.name,
        price=product.price,
        currency=Currency(product.currency),
        is_active=product.is_active
        and await repository.category_is_visible(db, product.category_id),
    )
