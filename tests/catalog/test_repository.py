from app.modules.catalog import repository
from app.modules.catalog.schemas import ProductFilters


async def build_tree(make_category, **root_fields):
    root = await make_category(slug="electronics", **root_fields)
    child = await make_category(slug="computers", parent_id=root.id)
    leaf = await make_category(slug="laptops", parent_id=child.id)
    return root, child, leaf


async def skus(db, public=True, **filters):
    products = await repository.list_products(db, ProductFilters(**filters), public)
    return [product.sku for product in products]


async def test_hidden_category_hides_its_subtree(db, make_category, make_product):
    _, _, leaf = await build_tree(make_category, is_active=False)
    await make_product(category=leaf)

    assert await repository.list_categories(db, public=True) == []
    assert len(await repository.list_categories(db, public=False)) == 3
    assert await skus(db) == []
    assert await skus(db, public=False) == ["LAP-001"]


async def test_public_list_skips_inactive_and_deleted_products(db, make_product):
    await make_product("A")
    await make_product("B", is_active=False)
    deleted = await make_product("C")
    deleted.soft_delete()
    await db.commit()

    assert await skus(db) == ["A"]
    assert await skus(db, public=False) == ["B", "A"]


async def test_category_filter_includes_subcategories(
    db, make_category, make_product
):
    root, _, leaf = await build_tree(make_category)
    await make_product("A", category=root)
    await make_product("B", category=leaf)
    await make_product("C")

    assert await skus(db, category="electronics") == ["B", "A"]
    assert await skus(db, category="laptops") == ["B"]
    assert await skus(db, category="missing") == []


async def test_other_filters_and_pagination(db, make_product):
    await make_product("A", brand="Lenovo", currency="USD")
    await make_product("B", brand="HP", is_featured=True)

    assert await skus(db, brand="lenovo") == ["A"]
    assert await skus(db, currency="USD") == ["A"]
    assert await skus(db, is_featured=True) == ["B"]
    assert await skus(db, limit=1, offset=1) == ["A"]


async def test_images_are_loaded_sorted_without_deleted_ones(
    db, make_product, make_image
):
    product = await make_product()
    await make_image(product, alt_text="second", sort_order=2)
    await make_image(product, alt_text="first", sort_order=1)
    removed = await make_image(product, alt_text="removed")
    removed.soft_delete()
    await db.commit()

    found = await repository.find_product(db, product.id)

    assert [image.alt_text for image in found.images] == ["first", "second"]


async def test_ancestor_ids(db, make_category):
    root, child, leaf = await build_tree(make_category)

    assert await repository.ancestor_ids(db, leaf.id) == {root.id, child.id, leaf.id}
