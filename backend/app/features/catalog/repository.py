from unicodedata import normalize

from sqlalchemy import case, func

from ...models.product import Product

VIETNAMESE = "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
ASCII = "".join(normalize("NFD", character)[0] if character != "đ" else "d" for character in VIETNAMESE)
ACCENT_TABLE = str.maketrans(VIETNAMESE, ASCII)
vnd_price = case(
    (Product.price > 0, Product.price),
    (Product.reference_currency == "VND", Product.reference_price),
)


def catalog(db):
    return db.query(Product).filter(Product.brand.is_not(None), Product.is_active.is_(True))


def search_term(column, word):
    return func.translate(func.lower(column), VIETNAMESE, ASCII).contains(
        word.lower().translate(ACCENT_TABLE), autoescape=True
    )


def product_data(product, image_service):
    return {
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
