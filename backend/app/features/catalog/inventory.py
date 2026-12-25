from ...models import Product
from .models import ProductVariant


def load_inventory(db, product_ids, *, lock=False, restoring=False):
    """Lock products before SKUs in a stable order for checkout and cancellation."""
    if not product_ids:
        return {}
    products = db.query(Product).filter(Product.id.in_(product_ids)).order_by(Product.id)
    variants = db.query(ProductVariant).filter(ProductVariant.product_id.in_(product_ids)).order_by(ProductVariant.id)
    if not restoring:
        products = products.filter(Product.is_active.is_(True), Product.brand.is_not(None))
        variants = variants.filter(ProductVariant.is_active.is_(True))
    if lock:
        products = products.with_for_update()
        variants = variants.with_for_update()
    parents = {p.id: p for p in products.all()}
    inventory = {(pid, None): product for pid, product in parents.items()}
    for variant in variants.all():
        if variant.product_id not in parents:
            continue
        if not restoring:
            inventory.pop((variant.product_id, None), None)
        inventory[variant.product_id, variant.id] = variant
    return inventory
