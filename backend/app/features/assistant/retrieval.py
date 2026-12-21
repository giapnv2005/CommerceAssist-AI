import math
import re
import unicodedata
from collections import Counter

ALIASES = {
    "dien thoai": "phone iphone smartphone chup anh",
    "laptop": "notebook may tinh xach tay hoc tap van phong gaming",
    "may tinh bang": "tablet ipad ghi chu but cam ung",
    "linh kien pc": "cpu gpu ram ssd card do hoa o cung nang cap gaming",
    "man hinh": "monitor do hoa gaming",
    "phu kien": "chuot ban phim sac cap hub",
    "am thanh": "tai nghe loa bluetooth earbuds",
    "dong ho": "watch smartwatch the thao suc khoe",
}
STOP_WORDS = {"toi", "can", "muon", "mua", "cho", "nen", "nao", "tim", "xin", "hay",
              "voi", "duoi", "trieu", "nghin", "may", "di"}


def normalize(text):
    text = text.casefold().replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


def vector(text):
    return Counter(word for word in re.findall(r"[a-z0-9]+", normalize(text)) if word not in STOP_WORDS)


def cosine(left, right):
    dot = sum(weight * right.get(term, 0) for term, weight in left.items())
    return dot / (math.hypot(*left.values()) * math.hypot(*right.values())) if dot else 0


def budget_limit(message):
    match = re.search(r"(?:duoi|toi da|khong qua)\s+(\d+(?:[.,]\d+)?)\s*(trieu|tr|nghin|k)\b", normalize(message))
    if match:
        multiplier = 1_000_000 if match[2] in {"trieu", "tr"} else 1_000
        return int(float(match[1].replace(",", ".")) * multiplier)
    return None


def rank_products(message, products, limit=4):
    query = vector(message)
    budget = budget_limit(message)
    matches = []
    for product in products:
        sellable = product.stock > 0 and product.price > 0
        reference = getattr(product, "reference_price", None) if product.price <= 0 else None
        currency = getattr(product, "reference_currency", None) if reference else "VND"
        price = reference if reference else product.price
        if not sellable and not reference:
            continue
        if budget is not None and (currency != "VND" or price > budget):
            continue
        category = ALIASES.get(normalize(product.category), "")
        document = vector(f"{product.title} {product.brand} {product.category} {category} {product.description or ''}")
        score = cosine(query, document)
        if score > 0:
            matches.append((score, sellable, product))
    matches.sort(key=lambda item: (-item[0], -item[1], -item[2].rating))
    return [product for _, _, product in matches[:limit]]
