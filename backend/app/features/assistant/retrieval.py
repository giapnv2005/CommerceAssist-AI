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
STOP_WORDS = {
    "toi", "can", "muon", "mua", "cho", "nen", "nao", "tim", "xin", "hay",
    "voi", "duoi", "trieu", "nghin", "may", "di", "tu", "den", "khoang", "tam", "tren",
}


def normalize(text):
    text = text.casefold().replace("đ", "d")
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


def vector(text):
    return Counter(word for word in re.findall(r"[a-z0-9]+", normalize(text)) if word not in STOP_WORDS)


def cosine(left, right):
    dot = sum(weight * right.get(term, 0) for term, weight in left.items())
    return dot / (math.hypot(*left.values()) * math.hypot(*right.values())) if dot else 0


def _to_vnd(raw_num: str, unit: str) -> int:
    multiplier = 1_000_000 if unit in {"trieu", "tr"} else 1_000
    return int(float(raw_num.replace(",", ".")) * multiplier)


def price_bounds(message: str) -> tuple[int | None, int | None]:
    text = normalize(message)

    between = re.search(
        r"(?:tu\s+)?(\d+(?:[.,]\d+)?)\s*(trieu|tr|nghin|k)?\s*(?:den|toi|-)\s*(\d+(?:[.,]\d+)?)\s*(trieu|tr|nghin|k)\b",
        text,
    )
    if between:
        low_unit = between[2] or between[4]
        low = _to_vnd(between[1], low_unit)
        high = _to_vnd(between[3], between[4])
        return (min(low, high), max(low, high))

    approx = re.search(r"(?:khoang|tam)\s+(\d+(?:[.,]\d+)?)\s*(trieu|tr|nghin|k)\b", text)
    if approx:
        center = _to_vnd(approx[1], approx[2])
        return (int(center * 0.8), int(center * 1.2))

    upper_match = re.search(r"(?:duoi|toi da|khong qua)\s+(\d+(?:[.,]\d+)?)\s*(trieu|tr|nghin|k)\b", text)
    upper = _to_vnd(upper_match[1], upper_match[2]) if upper_match else None

    lower_match = re.search(r"(?:tren|it nhat|tu)\s+(\d+(?:[.,]\d+)?)\s*(trieu|tr|nghin|k)(?:\s+tro len)?\b", text)
    lower = _to_vnd(lower_match[1], lower_match[2]) if lower_match else None
    if lower is not None and upper is not None and lower > upper:
        lower = None

    return (lower, upper)


def budget_limit(message: str) -> int | None:
    _, upper = price_bounds(message)
    return upper


def _build_query_vector(message: str, history: list[dict] | None = None) -> Counter:
    query = vector(message)
    if not history:
        return query
    recent_questions = [item.get("question", "") for item in history[-2:] if isinstance(item, dict)]
    if len(query) <= 2 and recent_questions:
        context_vec = vector(" ".join(recent_questions))
        for term, weight in context_vec.items():
            query[term] = query.get(term, 0) + weight * 0.5
    return query


def rank_products(message, products, limit=4, history=None):
    query = _build_query_vector(message, history)
    min_price, max_price = price_bounds(message)
    if min_price is None and max_price is None and history:
        for item in reversed(history[-2:]):
            if isinstance(item, dict) and item.get("question"):
                min_price, max_price = price_bounds(item["question"])
                if min_price is not None or max_price is not None:
                    break
    matches = []
    for product in products:
        sellable = product.stock > 0 and product.price > 0
        reference = getattr(product, "reference_price", None) if product.price <= 0 else None
        currency = getattr(product, "reference_currency", None) if reference else "VND"
        price = reference if reference else product.price
        if not sellable and not reference:
            continue
        if (min_price is not None or max_price is not None) and currency != "VND":
            continue
        if min_price is not None and price < min_price:
            continue
        if max_price is not None and price > max_price:
            continue
        category = ALIASES.get(normalize(product.category), "")
        document = vector(f"{product.title} {product.brand} {product.category} {category} {product.description or ''}")
        score = cosine(query, document)
        if score > 0:
            matches.append((score, sellable, product))
    matches.sort(key=lambda item: (-item[0], -item[1], -item[2].rating))
    return [product for _, _, product in matches[:limit]]
