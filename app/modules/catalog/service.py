import re
import unicodedata
from collections.abc import Sequence

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import bus
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidError,
    NotFoundError,
)
from app.core.security import CurrentUser
from app.modules.catalog import repository
from app.modules.catalog.events import ProductCreated
from app.modules.catalog.models import Category, Product, ProductImage
from app.modules.catalog.schemas import (
    CategoryCreate,
    CategoryUpdate,
    ImageCreate,
    ImageUpdate,
    ProductCreate,
    ProductFilters,
    ProductUpdate,
)
from app.shared.types import UserRole

CATEGORY_CONFLICT = "Category slug already exists"
PRODUCT_CONFLICT = "Product slug or SKU already exists"
IMAGE_CONFLICT = "Product already has a main image"


def is_staff(user: CurrentUser | None) -> bool:
    return user is not None and user.role in {UserRole.ADMIN, UserRole.STAFF}


def slugify(name: str, max_length: int) -> str:
    ascii_name = (
        unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    )
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")
    slug = slug[:max_length].rstrip("-")
    if not slug:
        raise InvalidError("A slug cannot be generated from the name, provide one")
    return slug


async def save[Entity: (Category, Product, ProductImage)](
    db: AsyncSession, entity: Entity, conflict: str
) -> Entity:
    try:
        return await repository.save(db, entity)
    except IntegrityError as error:
        await db.rollback()
        raise ConflictError(conflict) from error


async def list_categories(
    db: AsyncSession, actor: CurrentUser | None
) -> Sequence[Category]:
    return await repository.list_categories(db, public=not is_staff(actor))


async def read_category(
    db: AsyncSession, actor: CurrentUser | None, slug: str
) -> Category:
    category = await repository.find_category_by_slug(
        db, slug, public=not is_staff(actor)
    )
    if category is None:
        raise NotFoundError("Category not found")
    return category


async def get_category(db: AsyncSession, category_id: int) -> Category:
    category = await repository.find_category(db, category_id)
    if category is None:
        raise NotFoundError("Category not found")
    return category


async def ensure_category_exists(db: AsyncSession, category_id: int) -> None:
    if await repository.find_category(db, category_id) is None:
        raise InvalidError("Category does not exist")


async def create_category(db: AsyncSession, data: CategoryCreate) -> Category:
    if data.parent_id is not None:
        await ensure_category_exists(db, data.parent_id)
    category = Category(**data.model_dump(exclude={"slug"}))
    category.slug = data.slug or slugify(data.name, 120)
    return await save(db, category, CATEGORY_CONFLICT)


async def update_category(
    db: AsyncSession, category_id: int, data: CategoryUpdate
) -> Category:
    category = await get_category(db, category_id)
    if data.parent_id is not None:
        await ensure_category_exists(db, data.parent_id)
        if category.id in await repository.ancestor_ids(db, data.parent_id):
            raise InvalidError("A category cannot be its own ancestor")
    for name, value in data.model_dump(exclude_unset=True).items():
        setattr(category, name, value)
    return await save(db, category, CATEGORY_CONFLICT)


async def delete_category(db: AsyncSession, category_id: int) -> None:
    category = await get_category(db, category_id)
    if await repository.category_is_in_use(db, category.id):
        raise ConflictError("Category has subcategories or products")
    category.soft_delete()
    await repository.save(db, category)


async def list_products(
    db: AsyncSession, actor: CurrentUser | None, filters: ProductFilters
) -> Sequence[Product]:
    return await repository.list_products(db, filters, public=not is_staff(actor))


async def read_product(
    db: AsyncSession, actor: CurrentUser | None, slug: str
) -> Product:
    product = await repository.find_product_by_slug(
        db, slug, public=not is_staff(actor)
    )
    if product is None:
        raise NotFoundError("Product not found")
    return product


async def get_product(db: AsyncSession, product_id: int) -> Product:
    product = await repository.find_product(db, product_id)
    if product is None:
        raise NotFoundError("Product not found")
    return product


def ensure_can_set_cost(
    actor: CurrentUser, data: ProductCreate | ProductUpdate
) -> None:
    if "cost_price" in data.model_fields_set and actor.role is not UserRole.ADMIN:
        raise ForbiddenError("Only admins can set cost_price")


async def create_product(
    db: AsyncSession, actor: CurrentUser, data: ProductCreate
) -> Product:
    ensure_can_set_cost(actor, data)
    await ensure_category_exists(db, data.category_id)
    product = Product(**data.model_dump(exclude={"slug"}))
    product.slug = data.slug or slugify(data.name, 220)
    await save(db, product, PRODUCT_CONFLICT)
    await bus.publish(ProductCreated(product_id=product.id, sku=product.sku))
    return await get_product(db, product.id)


async def update_product(
    db: AsyncSession, actor: CurrentUser, product_id: int, data: ProductUpdate
) -> Product:
    ensure_can_set_cost(actor, data)
    product = await get_product(db, product_id)
    if data.category_id is not None:
        await ensure_category_exists(db, data.category_id)
    for name, value in data.model_dump(exclude_unset=True).items():
        setattr(product, name, value)
    await save(db, product, PRODUCT_CONFLICT)
    return await get_product(db, product_id)


async def delete_product(db: AsyncSession, product_id: int) -> None:
    product = await get_product(db, product_id)
    for image in product.images:
        image.soft_delete()
    product.soft_delete()
    await repository.commit(db)


async def get_image(db: AsyncSession, product_id: int, image_id: int) -> ProductImage:
    await get_product(db, product_id)
    image = await repository.find_image(db, product_id, image_id)
    if image is None:
        raise NotFoundError("Image not found")
    return image


async def add_image(
    db: AsyncSession, product_id: int, data: ImageCreate
) -> ProductImage:
    await get_product(db, product_id)
    if data.is_main:
        await repository.clear_main_image(db, product_id)
    image = ProductImage(product_id=product_id, **data.model_dump())
    return await save(db, image, IMAGE_CONFLICT)


async def update_image(
    db: AsyncSession, product_id: int, image_id: int, data: ImageUpdate
) -> ProductImage:
    image = await get_image(db, product_id, image_id)
    if data.is_main:
        await repository.clear_main_image(db, product_id)
    for name, value in data.model_dump(exclude_unset=True).items():
        setattr(image, name, value)
    return await save(db, image, IMAGE_CONFLICT)


async def delete_image(db: AsyncSession, product_id: int, image_id: int) -> None:
    image = await get_image(db, product_id, image_id)
    image.soft_delete()
    await repository.save(db, image)
