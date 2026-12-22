from collections.abc import Sequence

from sqlalchemy import CTE, Select, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, selectinload

from app.modules.catalog.models import Category, Product, ProductImage
from app.modules.catalog.schemas import ProductFilters


def visible_category_tree() -> CTE:
    tree = (
        select(Category.id)
        .where(
            Category.parent_id.is_(None),
            Category.is_active,
            Category.deleted_at.is_(None),
        )
        .cte("visible_categories", recursive=True)
    )
    child = aliased(Category)
    return tree.union(
        select(child.id).where(
            child.parent_id == tree.c.id,
            child.is_active,
            child.deleted_at.is_(None),
        )
    )


def subtree_of(slug: str) -> CTE:
    tree = (
        select(Category.id)
        .where(Category.slug == slug, Category.deleted_at.is_(None))
        .cte("category_subtree", recursive=True)
    )
    child = aliased(Category)
    return tree.union(
        select(child.id).where(
            child.parent_id == tree.c.id, child.deleted_at.is_(None)
        )
    )


def select_categories(public: bool) -> Select[tuple[Category]]:
    query = select(Category).where(Category.deleted_at.is_(None))
    if public:
        query = query.where(Category.id.in_(select(visible_category_tree().c.id)))
    return query


def select_products(public: bool) -> Select[tuple[Product]]:
    query = (
        select(Product)
        .where(Product.deleted_at.is_(None))
        .options(selectinload(Product.images))
        .execution_options(populate_existing=True)
    )
    if public:
        query = query.where(
            Product.is_active,
            Product.category_id.in_(select(visible_category_tree().c.id)),
        )
    return query


async def list_categories(db: AsyncSession, public: bool) -> Sequence[Category]:
    result = await db.scalars(
        select_categories(public).order_by(
            Category.sort_order, Category.name, Category.id
        )
    )
    return result.all()


async def find_category(db: AsyncSession, category_id: int) -> Category | None:
    return await db.scalar(
        select_categories(public=False).where(Category.id == category_id)
    )


async def find_category_by_slug(
    db: AsyncSession, slug: str, public: bool
) -> Category | None:
    return await db.scalar(select_categories(public).where(Category.slug == slug))


async def ancestor_ids(db: AsyncSession, category_id: int) -> set[int]:
    chain = (
        select(Category.id, Category.parent_id)
        .where(Category.id == category_id)
        .cte("ancestors", recursive=True)
    )
    parent = aliased(Category)
    chain = chain.union(
        select(parent.id, parent.parent_id).where(parent.id == chain.c.parent_id)
    )
    result = await db.scalars(select(chain.c.id))
    return set(result.all())


async def category_is_in_use(db: AsyncSession, category_id: int) -> bool:
    child = select(Category.id).where(
        Category.parent_id == category_id, Category.deleted_at.is_(None)
    )
    product = select(Product.id).where(
        Product.category_id == category_id, Product.deleted_at.is_(None)
    )
    return await db.scalar(select(child.exists() | product.exists()))


async def category_is_visible(db: AsyncSession, category_id: int) -> bool:
    query = select_categories(public=True).where(Category.id == category_id)
    return await db.scalar(select(query.exists()))


async def list_products(
    db: AsyncSession, filters: ProductFilters, public: bool
) -> Sequence[Product]:
    query = select_products(public)
    if filters.category is not None:
        query = query.where(
            Product.category_id.in_(select(subtree_of(filters.category).c.id))
        )
    if filters.brand is not None:
        query = query.where(func.lower(Product.brand) == filters.brand.lower())
    if filters.is_featured is not None:
        query = query.where(Product.is_featured == filters.is_featured)
    if filters.currency is not None:
        query = query.where(Product.currency == filters.currency)
    result = await db.scalars(
        query.order_by(Product.created_at.desc(), Product.id.desc())
        .limit(filters.limit)
        .offset(filters.offset)
    )
    return result.all()


async def find_product(db: AsyncSession, product_id: int) -> Product | None:
    return await db.scalar(
        select_products(public=False).where(Product.id == product_id)
    )


async def find_product_by_slug(
    db: AsyncSession, slug: str, public: bool
) -> Product | None:
    return await db.scalar(select_products(public).where(Product.slug == slug))


async def find_image(
    db: AsyncSession, product_id: int, image_id: int
) -> ProductImage | None:
    return await db.scalar(
        select(ProductImage).where(
            ProductImage.id == image_id,
            ProductImage.product_id == product_id,
            ProductImage.deleted_at.is_(None),
        )
    )


async def clear_main_image(db: AsyncSession, product_id: int) -> None:
    await db.execute(
        update(ProductImage)
        .where(
            ProductImage.product_id == product_id,
            ProductImage.is_main,
            ProductImage.deleted_at.is_(None),
        )
        .values(is_main=False)
    )


async def save[Entity: (Category, Product, ProductImage)](
    db: AsyncSession, entity: Entity
) -> Entity:
    db.add(entity)
    await db.commit()
    await db.refresh(entity)
    return entity


async def commit(db: AsyncSession) -> None:
    await db.commit()
