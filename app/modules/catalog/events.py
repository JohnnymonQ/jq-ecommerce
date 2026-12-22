from dataclasses import dataclass


@dataclass(frozen=True)
class ProductCreated:
    product_id: int
    sku: str
