from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from app.core.database import SessionDep
from app.core.security import (
    CurrentUser,
    CurrentUserDep,
    OptionalUserDep,
    require_staff,
)
from app.modules.catalog import service
from app.modules.catalog.models import Category, Product, ProductImage
from app.modules.catalog.schemas import (
    MAX_INT,
    CategoryCreate,
    CategoryPublic,
    CategoryUpdate,
    ImageCreate,
    ImagePublic,
    ImageUpdate,
    ProductAdmin,
    ProductCreate,
    ProductFilters,
    ProductPublic,
    ProductUpdate,
)
from app.shared.types import UserRole

router = APIRouter()

STAFF_ONLY = [Depends(require_staff)]

PathId = Annotated[int, Path(ge=1, le=MAX_INT)]


def present(product: Product, actor: CurrentUser | None) -> ProductPublic:
    is_admin = actor is not None and actor.role is UserRole.ADMIN
    schema = ProductAdmin if is_admin else ProductPublic
    return schema.model_validate(product)


@router.get("/categories", tags=["categories"], response_model=list[CategoryPublic])
async def list_categories(
    current_user: OptionalUserDep, db: SessionDep
) -> Sequence[Category]:
    return await service.list_categories(db, current_user)


@router.get(
    "/categories/{slug}", tags=["categories"], response_model=CategoryPublic
)
async def read_category(
    slug: str, current_user: OptionalUserDep, db: SessionDep
) -> Category:
    return await service.read_category(db, current_user, slug)


@router.post(
    "/categories",
    tags=["categories"],
    response_model=CategoryPublic,
    status_code=status.HTTP_201_CREATED,
    dependencies=STAFF_ONLY,
)
async def create_category(data: CategoryCreate, db: SessionDep) -> Category:
    return await service.create_category(db, data)


@router.patch(
    "/categories/{category_id}",
    tags=["categories"],
    response_model=CategoryPublic,
    dependencies=STAFF_ONLY,
)
async def update_category(
    category_id: PathId, data: CategoryUpdate, db: SessionDep
) -> Category:
    return await service.update_category(db, category_id, data)


@router.delete(
    "/categories/{category_id}",
    tags=["categories"],
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=STAFF_ONLY,
)
async def delete_category(category_id: PathId, db: SessionDep) -> None:
    await service.delete_category(db, category_id)


@router.get(
    "/products",
    tags=["products"],
    response_model=list[ProductAdmin | ProductPublic],
)
async def list_products(
    filters: Annotated[ProductFilters, Query()],
    current_user: OptionalUserDep,
    db: SessionDep,
) -> list[ProductPublic]:
    products = await service.list_products(db, current_user, filters)
    return [present(product, current_user) for product in products]


@router.get(
    "/products/{slug}",
    tags=["products"],
    response_model=ProductAdmin | ProductPublic,
)
async def read_product(
    slug: str, current_user: OptionalUserDep, db: SessionDep
) -> ProductPublic:
    product = await service.read_product(db, current_user, slug)
    return present(product, current_user)


@router.post(
    "/products",
    tags=["products"],
    response_model=ProductAdmin | ProductPublic,
    status_code=status.HTTP_201_CREATED,
    dependencies=STAFF_ONLY,
)
async def create_product(
    data: ProductCreate, current_user: CurrentUserDep, db: SessionDep
) -> ProductPublic:
    product = await service.create_product(db, current_user, data)
    return present(product, current_user)


@router.patch(
    "/products/{product_id}",
    tags=["products"],
    response_model=ProductAdmin | ProductPublic,
    dependencies=STAFF_ONLY,
)
async def update_product(
    product_id: PathId,
    data: ProductUpdate,
    current_user: CurrentUserDep,
    db: SessionDep,
) -> ProductPublic:
    product = await service.update_product(db, current_user, product_id, data)
    return present(product, current_user)


@router.delete(
    "/products/{product_id}",
    tags=["products"],
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=STAFF_ONLY,
)
async def delete_product(product_id: PathId, db: SessionDep) -> None:
    await service.delete_product(db, product_id)


@router.post(
    "/products/{product_id}/images",
    tags=["products"],
    response_model=ImagePublic,
    status_code=status.HTTP_201_CREATED,
    dependencies=STAFF_ONLY,
)
async def add_image(
    product_id: PathId, data: ImageCreate, db: SessionDep
) -> ProductImage:
    return await service.add_image(db, product_id, data)


@router.patch(
    "/products/{product_id}/images/{image_id}",
    tags=["products"],
    response_model=ImagePublic,
    dependencies=STAFF_ONLY,
)
async def update_image(
    product_id: PathId, image_id: PathId, data: ImageUpdate, db: SessionDep
) -> ProductImage:
    return await service.update_image(db, product_id, image_id, data)


@router.delete(
    "/products/{product_id}/images/{image_id}",
    tags=["products"],
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=STAFF_ONLY,
)
async def delete_image(product_id: PathId, image_id: PathId, db: SessionDep) -> None:
    await service.delete_image(db, product_id, image_id)
