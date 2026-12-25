from unicodedata import normalize

from sqlalchemy import case, func, select

from ...models.product import Product
from .models import ProductVariant

VIETNAMESE = "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
ASCII = "".join(normalize("NFD", character)[0] if character != "đ" else "d" for character in VIETNAMESE)
ACCENT_TABLE = str.maketrans(VIETNAMESE, ASCII)
sku_totals = (
    select(
        ProductVariant.product_id,
        func.coalesce(
            func.min(ProductVariant.price).filter(ProductVariant.stock > 0),
            func.min(ProductVariant.price),
        ).label("price"),
        func.sum(ProductVariant.stock).label("stock"),
    )
    .where(ProductVariant.is_active.is_(True))
    .group_by(ProductVariant.product_id)
    .subquery()
)
vnd_price = case(
    (sku_totals.c.price.is_not(None), sku_totals.c.price),
    (Product.price > 0, Product.price),
    (Product.reference_currency == "VND", Product.reference_price),
)


def catalog(db):
    return db.query(Product).filter(Product.brand.is_not(None), Product.is_active.is_(True))


def product_cards(db, products, images):
    if not products:
        return []
    rows = db.query(sku_totals).filter(sku_totals.c.product_id.in_([p.id for p in products]))
    totals = {row.product_id: (row.price, row.stock) for row in rows}
    return [product_data(p, images, *totals.get(p.id, ())) for p in products]


def search_term(column, word):
    return func.translate(func.lower(column), VIETNAMESE, ASCII).contains(
        word.lower().translate(ACCENT_TABLE), autoescape=True
    )


def product_data(product, image_service, sku_price=None, sku_stock=None):
    data = {
        "id": product.id,
        "title": product.title,
        "category": product.category,
        "brand": product.brand,
        "description": product.description,
        "price": float(product.price if product.price > 0 else product.reference_price or 0),
        "currency": product.reference_currency if product.price <= 0 and product.reference_currency else "VND",
        "sale_price": int(product.price) if product.price > 0 else None,
        "reference_price": float(product.reference_price) if product.reference_price is not None else None,
        "reference_currency": product.reference_currency,
        "can_order": product.price > 0 and product.stock > 0,
        "source_name": product.source_name,
        "model": product.model_code,
        "stock": product.stock,
        "rating": float(product.rating),
        "active": product.is_active,
        "image": image_service.get_image_url(product.img_key) if product.img_key else product.source_image_url,
        "source_url": product.source_url,
        "source_synced_at": product.source_synced_at,
        "specifications": product.specifications or [],
    }
    if sku_price is not None:
        data.update(
            price=int(sku_price), sale_price=int(sku_price), stock=sku_stock,
            currency="VND", can_order=sku_stock > 0, has_variants=True,
        )
    return data
