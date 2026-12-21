"""Collect a clean, unified 100% VND Vietnamese electronics catalog from 6 retail sources.

Sources:
1. MemoryZone (memoryzone.com.vn) - Laptop, Linh kien PC, Man hinh, Phu kien, Am thanh
2. Hoang Ha Mobile (hoanghamobile.com) - Dien thoai, Laptop, May tinh bang, Man hinh, Phu kien, Am thanh, Dong ho
3. CellphoneS (cellphones.com.vn) - Dien thoai, Laptop, May tinh bang, Man hinh, Phu kien, Am thanh, Dong ho
4. Phong Vu (phongvu.vn) - Laptop, Linh kien PC, Man hinh, Phu kien, Am thanh
5. GEARVN (gearvn.com) - Linh kien PC, Man hinh, Phu kien, Am thanh
6. The Gioi Di Dong (www.thegioididong.com) - verified local snapshot bootstrap
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent
IMAGES_DIR = ROOT / "images"
TGDD_SEED = ROOT.parent / "backend" / "data" / "tgdd-products.json"
USER_AGENT = "TechNovaCatalogCollector/2.0"

TARGETS = {
    "Điện thoại": 55,
    "Laptop": 55,
    "Máy tính bảng": 35,
    "Linh kiện PC": 55,
    "Màn hình": 45,
    "Phụ kiện": 45,
    "Âm thanh": 45,
    "Đồng hồ": 35,
}

# Canonical brand whitelist & alias mapping (eliminates obscure/garbage brands & case duplicates)
BRAND_ALIASES: dict[str, str] = {
    "apple": "Apple",
    "iphone": "Apple",
    "iphone (apple)": "Apple",
    "ipad": "Apple",
    "ipad (apple)": "Apple",
    "macbook": "Apple",
    "apple watch": "Apple",
    "airpods": "Apple",
    "beats": "Apple",
    "samsung": "Samsung",
    "galaxy": "Samsung",
    "xiaomi": "Xiaomi",
    "redmi": "Xiaomi",
    "poco": "Xiaomi",
    "oppo": "OPPO",
    "honor": "HONOR",
    "vivo": "Vivo",
    "realme": "Realme",
    "tecno": "Tecno",
    "nubia": "Nubia",
    "nokia": "Nokia",
    "motorola": "Motorola",
    "huawei": "Huawei",
    "asus": "ASUS",
    "asus rog": "ASUS",
    "rog": "ASUS",
    "tuf": "ASUS",
    "lenovo": "Lenovo",
    "thinkpad": "Lenovo",
    "legion": "Lenovo",
    "dell": "Dell",
    "alienware": "Dell",
    "hp": "HP",
    "acer": "Acer",
    "msi": "MSI",
    "gigabyte": "Gigabyte",
    "aorus": "Gigabyte",
    "lg": "LG",
    "sony": "Sony",
    "jbl": "JBL",
    "marshall": "Marshall",
    "bose": "Bose",
    "sennheiser": "Sennheiser",
    "edifier": "Edifier",
    "harman kardon": "Harman Kardon",
    "anker": "Anker",
    "soundcore": "Anker",
    "baseus": "Baseus",
    "ugreen": "UGREEN",
    "garmin": "Garmin",
    "amazfit": "Amazfit",
    "coros": "Coros",
    "logitech": "Logitech",
    "logitech g": "Logitech",
    "razer": "Razer",
    "corsair": "Corsair",
    "hyperx": "HyperX",
    "steelseries": "SteelSeries",
    "keychron": "Keychron",
    "akko": "AKKO",
    "dareu": "DareU",
    "rapoo": "Rapoo",
    "kingston": "Kingston",
    "adata": "ADATA",
    "xpg": "ADATA",
    "western digital": "Western Digital",
    "wd": "Western Digital",
    "sandisk": "Western Digital",
    "crucial": "Crucial",
    "lexar": "Lexar",
    "seagate": "Seagate",
    "intel": "Intel",
    "amd": "AMD",
    "asrock": "ASRock",
    "cooler master": "Cooler Master",
    "nzxt": "NZXT",
    "deepcool": "DeepCool",
    "viewsonic": "ViewSonic",
    "philips": "Philips",
    "benq": "BenQ",
    "aoc": "AOC",
    "edra": "E-Dra",
    "e-dra": "E-Dra",
    "g.skill": "G.Skill",
    "gskill": "G.Skill",
    "teamgroup": "TeamGroup",
    "pny": "PNY",
    "colorful": "Colorful",
    "inno3d": "Inno3D",
    "zotac": "ZOTAC",
    "galax": "GALAX",
}

# Ordered longer names first for title inference
TITLE_BRAND_KEYS = sorted(BRAND_ALIASES.keys(), key=len, reverse=True)


def normalize_brand(raw_brand: str | None, title: str = "") -> str | None:
    if raw_brand:
        cleaned = re.sub(r"\s+", " ", raw_brand).strip().casefold()
        if cleaned in BRAND_ALIASES:
            return BRAND_ALIASES[cleaned]
        for alias, canonical in BRAND_ALIASES.items():
            if len(alias) >= 3 and re.search(rf"\b{re.escape(alias)}\b", cleaned):
                return canonical
    title_low = title.casefold()
    for alias in TITLE_BRAND_KEYS:
        if len(alias) < 2:
            continue
        if re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", title_low):
            return BRAND_ALIASES[alias]
    return None


class SimpleHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts: list[str] = []
        self.text: list[str] = []
        self.links: list[str] = []
        self._in_ld = False
        self._in_ignore = False

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        if tag == "script":
            if attr_map.get("type") == "application/ld+json":
                self._in_ld = True
            else:
                self._in_ignore = True
        elif tag == "style":
            self._in_ignore = True
        elif tag == "a" and attr_map.get("href"):
            self.links.append(attr_map["href"])

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_ld = False
            self._in_ignore = False
        elif tag == "style":
            self._in_ignore = False

    def handle_data(self, data):
        if self._in_ld:
            self.scripts.append(data)
        elif not self._in_ignore:
            self.text.append(data)


def parse_html(html: str) -> SimpleHTMLParser:
    p = SimpleHTMLParser()
    p.feed(html)
    p.close()
    return p


def plain_text(value) -> str:
    if not isinstance(value, (str, int, float)):
        return ""
    s = str(value)
    if "<" in s and ">" in s:
        p = parse_html(s)
        s = " ".join(p.text)
    return " ".join(s.split())


def extract_jsonld(html: str) -> list[dict]:
    p = parse_html(html)
    objs: list[dict] = []
    for raw in p.scripts:
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        if isinstance(data, dict):
            graph = data.get("@graph")
            objs.extend(graph if isinstance(graph, list) else [data])
        elif isinstance(data, list):
            objs.extend(item for item in data if isinstance(item, dict))
    return objs


def extract_title_specs(title: str, category: str) -> dict[str, str]:
    specs: dict[str, str] = {}
    t = title

    # Screen size
    m = re.search(r"(\d{1,2}(?:[.,]\d)?)\s*(?:inch|inches|\"|\'\')", t, re.I)
    if m:
        specs["Kích thước màn hình"] = f"{m.group(1).replace(',', '.')} inch"

    # Refresh rate
    m = re.search(r"\b(60|75|90|100|120|144|165|180|200|240|300|360)\s*Hz\b", t, re.I)
    if m:
        specs["Tần số quét"] = f"{m.group(1)} Hz"

    # Panel type
    m = re.search(r"\b(OLED|AMOLED|Super AMOLED|IPS|Fast IPS|VA|Mini[- ]?LED|LTPO|Retina)\b", t, re.I)
    if m:
        specs["Tấm nền"] = m.group(1).upper() if len(m.group(1)) <= 4 else m.group(1)

    # Resolution
    m = re.search(r"\b(4K|UHD|2K|QHD|WQHD|FHD|Full HD|HD\+|2\.5K|2\.8K|3K)\b", t, re.I)
    if m:
        specs["Độ phân giải"] = m.group(1).upper()

    # CPU / Chip
    for pat in (
        r"\b(Apple\s*M[1-6](?:\s*(?:Pro|Max|Ultra))?|M[1-6]\s*(?:Pro|Max))\b",
        r"\b((?:Intel\s*)?Core\s*(?:Ultra\s*[3579]|i[3579]|[3579])[- ]?[A-Za-z0-9]+)\b",
        r"\b(Ryzen\s*(?:AI\s*)?[3579]\s*[A-Za-z0-9-]+)\b",
        r"\b(Snapdragon\s*[A-Za-z0-9+ ]{2,18})\b",
        r"\b(Dimensity\s*\d{3,4}[A-Za-z0-9+]*)\b",
        r"\b(Helio\s*[A-Za-z0-9]+)\b",
    ):
        m = re.search(pat, t, re.I)
        if m:
            specs["Vi xử lý"] = re.sub(r"\s+", " ", m.group(1)).strip()
            break

    # GPU
    m = re.search(r"\b((?:RTX|GTX|RX)\s*\d{3,4}(?:\s*(?:Ti|Super|XT))?(?:\s*\d+GB)?)\b", t, re.I)
    if m:
        specs["Đồ họa"] = re.sub(r"\s+", " ", m.group(1)).strip().upper()

    # RAM / Storage pattern like 16GB/512GB or 8GB 256GB
    m = re.search(r"\b(\d{1,3})\s*GB\s*[/\-| ]\s*(\d{2,4}\s*GB|\d\s*TB)\b", t, re.I)
    if m and category in ("Điện thoại", "Laptop", "Máy tính bảng"):
        ram_val = int(m.group(1))
        if ram_val in (3, 4, 6, 8, 12, 16, 18, 24, 32, 36, 48, 64, 128):
            specs["RAM"] = f"{ram_val} GB"
            specs["Bộ nhớ"] = re.sub(r"\s+", " ", m.group(2)).upper()
    else:
        m_cap = re.search(r"\b(64GB|128GB|256GB|512GB|1TB|2TB|4TB|8TB)\b", t, re.I)
        if m_cap:
            key = "Dung lượng" if category == "Linh kiện PC" else "Bộ nhớ"
            specs[key] = m_cap.group(1).upper()
        m_ram = re.search(r"\b(DDR[45])\b", t, re.I)
        if m_ram:
            specs["Chuẩn bộ nhớ"] = m_ram.group(1).upper()

    # Power / Watts
    m = re.search(r"\b(\d{2,4}\s*W)\b", t, re.I)
    if m:
        specs["Công suất"] = m.group(1).replace(" ", "").upper()

    # Interface / Connectivity
    m = re.search(r"\b(PCIe\s*(?:Gen\s*)?[345](?:\.\d)?|NVMe|SATA\s*III|USB-C|Bluetooth\s*5\.\d|5G|Wi-?Fi\s*[67]E?|ANC)\b", t, re.I)
    if m:
        specs["Kết nối / Giao tiếp"] = m.group(1)

    # Watch diameter
    m = re.search(r"\b(38|40|41|42|43|44|45|46|47|49)\s*mm\b", t, re.I)
    if m:
        specs["Kích thước mặt"] = f"{m.group(1)} mm"

    # Always provide clean fallback metadata if under 2 specs
    if len(specs) < 2:
        specs.setdefault("Danh mục", category)
    if len(specs) < 2:
        specs.setdefault("Tình trạng", "Hàng chính hãng mới 100%")
    return specs


def parse_html_spec_bullets(html_fragment: str) -> dict[str, str]:
    specs: dict[str, str] = {}
    if not html_fragment:
        return specs
    text = re.sub(r"<(?:br|/p|/li|/tr|/div)[^>]*>", "\n", html_fragment, flags=re.I)
    text = plain_text(text.replace("\n", " ||| "))
    for line in text.split(" ||| "):
        line = line.strip(" -•*\t")
        if ":" in line:
            k, v = line.split(":", 1)
            k, v = k.strip(), v.strip()
            if 2 <= len(k) <= 45 and 1 <= len(v) <= 200 and not k.lower().startswith("http"):
                specs.setdefault(k, v)
                if len(specs) >= 12:
                    break
    return specs


class PoliteClient:
    def __init__(self):
        self.robots: dict[str, RobotFileParser] = {}
        self.last_hit: dict[str, float] = {}
        self.blocked_hosts: set[str] = set()

    def _ensure_robots(self, host: str):
        if host in self.robots:
            return
        rp = RobotFileParser()
        try:
            req = Request(f"https://{host}/robots.txt", headers={"User-Agent": USER_AGENT})
            with urlopen(req, timeout=8) as r:
                rp.parse(r.read(100_000).decode("utf-8", "ignore").splitlines())
        except Exception:
            rp.parse([])
        self.robots[host] = rp

    def get_bytes(self, url: str, min_delay: float = 0.6, max_bytes: int = 4_000_000) -> bytes | None:
        parts = urlsplit(url)
        host = parts.netloc
        if host in self.blocked_hosts:
            return None
        if not host.startswith(("cdn", "img", "i.", "bizweb", "product.hstatic", "lh3.")):
            self._ensure_robots(host)
            if not self.robots[host].can_fetch(USER_AGENT, url):
                return None
            delay = max(min_delay, float(self.robots[host].crawl_delay(USER_AGENT) or 0))
        else:
            delay = 0.05

        now = time.monotonic()
        wait = self.last_hit.get(host, 0) + delay - now
        if wait > 0:
            time.sleep(wait)
        self.last_hit[host] = time.monotonic()

        req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json,text/html,image/*"})
        try:
            with urlopen(req, timeout=14) as r:
                return r.read(max_bytes)
        except HTTPError as err:
            if err.code in (403, 429):
                if not host.startswith(("cdn", "img", "i.", "bizweb", "product.hstatic")):
                    print(f"  [!] {host} returned HTTP {err.code}; pausing host.", flush=True)
                    self.blocked_hosts.add(host)
            return None
        except (URLError, TimeoutError, OSError):
            return None

    def get_text(self, url: str, min_delay: float = 0.6) -> str | None:
        raw = self.get_bytes(url, min_delay=min_delay)
        return raw.decode("utf-8", "ignore") if raw else None


def download_and_verify_image(client: PoliteClient, image_urls: list[str]) -> tuple[str, bytes, str, int, int] | None:
    for url in image_urls:
        if not url or not url.startswith("http"):
            continue
        if url.startswith("http://"):
            url = "https://" + url[7:]
        raw = client.get_bytes(url, min_delay=0.05, max_bytes=8_000_000)
        if not raw or len(raw) < 1500:
            continue
        try:
            with Image.open(io.BytesIO(raw)) as img:
                img.load()
                w, h = img.size
                if min(w, h) < 220:
                    continue
                img = ImageOps.exif_transpose(img)
                if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                    bg = Image.new("RGB", img.size, (255, 255, 255))
                    rgba = img.convert("RGBA")
                    bg.paste(rgba, mask=rgba.split()[3])
                    rgb = bg
                else:
                    rgb = img.convert("RGB")
                rgb.thumbnail((700, 700), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                rgb.save(buf, format="JPEG", quality=88, optimize=True)
                jpeg_bytes = buf.getvalue()
                pixel_hash = hashlib.sha256(rgb.resize((64, 64)).tobytes()).hexdigest()
                return url, jpeg_bytes, pixel_hash, w, h
        except Exception:
            continue
    return None


def classify_memoryzone(product_type: str, title: str) -> str | None:
    pt = (product_type or "").casefold()
    tl = title.casefold()
    if any(bad in pt or bad in tl for bad in ("ghế", "bàn gaming", "balo", "bàn di", "lót chuột", "miếng dán", "ốp lưng", "vệ sinh", "cáp nối", "giá đỡ", "arm màn hình", "túi chống sốc", "phụ kiện bàn phím", "keycap", "switch", "combo pc", "pc đồng bộ", "pc gaming", "máy bộ")):
        return None
    if "laptop" in pt or tl.startswith("laptop") or "macbook" in tl:
        return "Laptop"
    if "màn hình" in pt or tl.startswith("màn hình"):
        return "Màn hình"
    if "tai nghe" in pt or "loa" in pt or tl.startswith(("tai nghe", "loa ")):
        return "Âm thanh"
    if "bàn phím" in pt or "chuột" in pt or "webcam" in pt or "sạc" in pt or "hub" in pt:
        return "Phụ kiện"
    if any(k in pt for k in ("ssd", "ram", "linh kiện", "cpu", "vga", "mainboard", "nguồn", "tản nhiệt", "hdd")) or any(
        tl.startswith(k) for k in ("ssd ", "ổ cứng", "ram ", "card màn hình", "vga ", "mainboard", "bo mạch", "cpu ", "nguồn ", "tản nhiệt")
    ):
        return "Linh kiện PC"
    if "đồng hồ" in pt or "smartwatch" in tl:
        return "Đồng hồ"
    if "máy tính bảng" in pt or "tablet" in pt or "ipad" in tl:
        return "Máy tính bảng"
    return None


def collect_memoryzone(client: PoliteClient) -> list[dict]:
    print("\n[1/6] Collecting MemoryZone (public JSON catalog)...", flush=True)
    candidates: list[dict] = []
    now_iso = datetime.now(timezone.utc).isoformat()
    for page in range(1, 16):
        text = client.get_text(f"https://memoryzone.com.vn/collections/all/products.json?limit=50&page={page}", min_delay=0.5)
        if not text:
            break
        try:
            data = json.loads(text)
        except ValueError:
            break
        prods = data.get("products") or []
        if not prods:
            break
        for p in prods:
            title = plain_text(p.get("name") or p.get("title"))
            if not title or len(title) < 6:
                continue
            category = classify_memoryzone(p.get("product_type", ""), title)
            if not category:
                continue
            brand = normalize_brand(p.get("vendor"), title)
            if not brand:
                continue
            price = 0
            for v in p.get("variants") or []:
                try:
                    vp = int(float(v.get("price") or 0))
                except (ValueError, TypeError):
                    vp = 0
                if vp > 0:
                    price = vp
                    break
            if not 100_000 <= price <= 99_000_000:
                continue
            imgs: list[str] = []
            if p.get("featured_image") and isinstance(p["featured_image"], dict) and p["featured_image"].get("src"):
                imgs.append(p["featured_image"]["src"])
            for im in p.get("images") or []:
                src = im.get("src") if isinstance(im, dict) else (im if isinstance(im, str) else None)
                if src and src not in imgs:
                    imgs.append(src)
            if not imgs:
                continue
            alias = p.get("alias") or p.get("handle") or str(p.get("id", ""))
            if not alias:
                continue
            url = f"https://memoryzone.com.vn/{alias.lstrip('/')}"
            specs = parse_html_spec_bullets(p.get("summary") or "")
            if len(specs) < 3:
                for k, v in parse_html_spec_bullets(p.get("content") or "").items():
                    specs.setdefault(k, v)
            for k, v in extract_title_specs(title, category).items():
                specs.setdefault(k, v)
            candidates.append({
                "category": category,
                "title": title[:200],
                "brand": brand,
                "model": alias[:120],
                "source_id": str(p.get("id") or alias),
                "price": price,
                "currency": "VND",
                "price_kind": "retail_reference_price",
                "rating": 0.0,
                "specifications": specs,
                "source": "MemoryZone",
                "source_url": url,
                "price_checked_at": now_iso,
                "images": imgs[:4],
            })
    print(f"  MemoryZone candidates: {len(candidates)} ({dict(Counter(c['category'] for c in candidates))})", flush=True)
    return candidates


def parse_jsonld_product(html: str, url: str, category: str, source_name: str, fallback_brand: str | None = None) -> dict | None:
    objs = extract_jsonld(html)
    prod = next((o for o in objs if o.get("@type") == "Product"), None)
    if not prod:
        return None
    title = plain_text(prod.get("name"))
    if not title or len(title) < 5:
        return None
    # Skip non-electronics accessories/services accidentally mixed in
    tl = title.casefold()
    if any(bad in tl for bad in ("dán màn hình", "miếng dán", "kính cường lực", "ốp lưng", "bao da", "dây đeo", "túi chống sốc", "bảo hành", "phiếu mua")):
        return None

    offer = prod.get("offers")
    if isinstance(offer, list):
        offer = next((o for o in offer if isinstance(o, dict) and o.get("price")), None)
    if not isinstance(offer, dict):
        return None
    currency = offer.get("priceCurrency") or "VND"
    if currency != "VND":
        return None
    raw_price = offer.get("price") or offer.get("lowPrice")
    try:
        price = int(float(str(raw_price).replace(",", "").replace(".", ""))) if isinstance(raw_price, str) and "." in raw_price and len(raw_price.split(".")[-1]) == 3 else int(float(str(raw_price)))
    except (ValueError, TypeError):
        return None
    if not 150_000 <= price <= 99_000_000:
        return None

    brand_field = prod.get("brand")
    raw_brand = brand_field.get("name") if isinstance(brand_field, dict) else (brand_field if isinstance(brand_field, str) else "")
    brand = normalize_brand(raw_brand, title) or normalize_brand(fallback_brand, title)
    if not brand:
        return None

    raw_images = prod.get("image") or []
    if isinstance(raw_images, str):
        raw_images = [raw_images]
    elif isinstance(raw_images, dict):
        raw_images = [raw_images.get("url") or raw_images.get("contentUrl") or ""]
    imgs: list[str] = []
    for im in raw_images:
        u = im.get("contentUrl") or im.get("url") if isinstance(im, dict) else (im if isinstance(im, str) else "")
        if u and u.startswith("http") and "/58:58/" not in u and u not in imgs:
            imgs.append(u)
    if source_name == "CellphoneS" and imgs:
        token = urlsplit(imgs[0]).path.rsplit("/", 1)[-1]
        hi_res = [u for u in re.findall(r'https://cdn2\.cellphones\.com\.vn/[^" <>\\]+', html) if u.endswith("/" + token) and "/58:58/" not in u]
        imgs = list(dict.fromkeys([*hi_res, *imgs]))
    if not imgs:
        return None

    specs: dict[str, str] = {}
    for prop in prod.get("additionalProperty") or []:
        if isinstance(prop, dict):
            k, v = plain_text(prop.get("name"))[:80], plain_text(prop.get("value"))[:300]
            if k and v:
                specs.setdefault(k, v)
    if len(specs) < 2 and prod.get("description"):
        for k, v in parse_html_spec_bullets(str(prod["description"])).items():
            specs.setdefault(k, v)
    for k, v in extract_title_specs(title, category).items():
        specs.setdefault(k, v)

    rating = 0.0
    agg = prod.get("aggregateRating")
    if isinstance(agg, dict):
        try:
            rv = float(agg.get("ratingValue") or 0)
            if 0 < rv <= 5:
                rating = round(rv, 1)
        except (ValueError, TypeError):
            pass

    slug = urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1].replace(".html", "")
    model = plain_text(prod.get("mpn") or prod.get("sku") or slug)[:120] or slug[:120]

    return {
        "category": category,
        "title": title[:200],
        "brand": brand,
        "model": model,
        "source_id": slug[:120],
        "price": price,
        "currency": "VND",
        "price_kind": "retail_reference_price",
        "rating": rating,
        "specifications": dict(list(specs.items())[:25]),
        "source": source_name,
        "source_url": url,
        "price_checked_at": datetime.now(timezone.utc).isoformat(),
        "images": imgs[:4],
    }


def collect_hoanghamobile(client: PoliteClient) -> list[dict]:
    print("\n[2/6] Collecting Hoàng Hà Mobile...", flush=True)
    routes = [
        ("Điện thoại", "/dien-thoai-di-dong/iphone", "Apple", 12),
        ("Điện thoại", "/dien-thoai-di-dong/samsung", "Samsung", 12),
        ("Điện thoại", "/dien-thoai-di-dong/xiaomi", "Xiaomi", 10),
        ("Điện thoại", "/dien-thoai-di-dong/oppo", "OPPO", 8),
        ("Điện thoại", "/dien-thoai-di-dong/honor", "HONOR", 8),
        ("Máy tính bảng", "/tablet/ipad", "Apple", 12),
        ("Máy tính bảng", "/tablet/samsung", "Samsung", 10),
        ("Máy tính bảng", "/tablet/xiaomi", "Xiaomi", 8),
        ("Máy tính bảng", "/tablet/lenovo", "Lenovo", 6),
        ("Đồng hồ", "/dong-ho/apple-watch", "Apple", 12),
        ("Đồng hồ", "/dong-ho/samsung-galaxy-watch", "Samsung", 8),
        ("Đồng hồ", "/dong-ho/garmin", "Garmin", 10),
        ("Đồng hồ", "/dong-ho/huawei", "Huawei", 8),
        ("Đồng hồ", "/dong-ho/xiaomi", "Xiaomi", 6),
        ("Âm thanh", "/tai-nghe/apple-airpods", "Apple", 8),
        ("Âm thanh", "/tai-nghe/sony", "Sony", 8),
        ("Âm thanh", "/tai-nghe/jbl", "JBL", 8),
        ("Âm thanh", "/tai-nghe/samsung", "Samsung", 6),
        ("Âm thanh", "/loa/jbl", "JBL", 8),
        ("Âm thanh", "/loa/marshall", "Marshall", 6),
        ("Laptop", "/laptop/macbook", "Apple", 10),
        ("Laptop", "/laptop/asus", "ASUS", 8),
        ("Laptop", "/laptop/lenovo", "Lenovo", 8),
        ("Laptop", "/laptop/dell", "Dell", 8),
        ("Laptop", "/laptop/hp", "HP", 6),
        ("Màn hình", "/man-hinh", None, 12),
    ]
    candidates: list[dict] = []
    seen: set[str] = set()
    prod_prefixes = ("/dien-thoai/", "/laptop/", "/may-tinh-bang/", "/man-hinh/", "/tai-nghe/", "/loa/", "/dong-ho/", "/phu-kien/")

    for category, route, hint_brand, limit in routes:
        if "hoanghamobile.com" in client.blocked_hosts:
            break
        listing = client.get_text(f"https://hoanghamobile.com{route}", min_delay=0.35)
        if not listing:
            continue
        links = list(dict.fromkeys(re.findall(r'href="(/(?:dien-thoai|laptop|may-tinh-bang|man-hinh|tai-nghe|loa|dong-ho|phu-kien)/[a-z0-9-]+)"', listing)))
        got = 0
        for path in links:
            if got >= limit:
                break
            if path == route or path.count("/") != 2 or not path.startswith(prod_prefixes):
                continue
            # Skip brand hub pages like /dong-ho/garmin or /tai-nghe/sony
            slug = path.rsplit("/", 1)[-1]
            if slug in ("iphone", "samsung", "xiaomi", "oppo", "honor", "vivo", "realme", "ipad", "macbook", "asus", "dell", "hp", "lenovo", "acer", "msi", "apple-watch", "samsung-galaxy-watch", "garmin", "huawei", "sony", "jbl", "marshall", "apple-airpods", "gigabyte", "lg"):
                continue
            url = f"https://hoanghamobile.com{path}"
            if url in seen:
                continue
            seen.add(url)
            html = client.get_text(url, min_delay=0.3)
            if not html:
                continue
            item = parse_jsonld_product(html, url, category, "Hoàng Hà Mobile", hint_brand)
            if item:
                candidates.append(item)
                got += 1
    print(f"  Hoàng Hà Mobile candidates: {len(candidates)} ({dict(Counter(c['category'] for c in candidates))})", flush=True)
    return candidates


def collect_cellphones(client: PoliteClient) -> list[dict]:
    print("\n[3/6] Collecting CellphoneS...", flush=True)
    routes = [
        ("Điện thoại", "/mobile/apple.html", "Apple", 10),
        ("Điện thoại", "/mobile/samsung.html", "Samsung", 10),
        ("Điện thoại", "/mobile/xiaomi.html", "Xiaomi", 8),
        ("Điện thoại", "/mobile/oppo.html", "OPPO", 8),
        ("Điện thoại", "/mobile/honor.html", "HONOR", 6),
        ("Máy tính bảng", "/tablet/ipad.html", "Apple", 10),
        ("Máy tính bảng", "/tablet/samsung.html", "Samsung", 8),
        ("Máy tính bảng", "/tablet/xiaomi.html", "Xiaomi", 6),
        ("Laptop", "/laptop/mac.html", "Apple", 8),
        ("Laptop", "/laptop/asus.html", "ASUS", 8),
        ("Laptop", "/laptop/lenovo.html", "Lenovo", 8),
        ("Laptop", "/laptop/hp.html", "HP", 6),
        ("Laptop", "/laptop/acer.html", "Acer", 6),
        ("Đồng hồ", "/do-choi-cong-nghe.html", None, 14),
        ("Đồng hồ", "/do-choi-cong-nghe/apple-watch.html", "Apple", 12),
        ("Đồng hồ", "/do-choi-cong-nghe/samsung.html", "Samsung", 8),
        ("Đồng hồ", "/do-choi-cong-nghe/garmin.html", "Garmin", 10),
        ("Đồng hồ", "/do-choi-cong-nghe/huawei.html", "Huawei", 8),
        ("Đồng hồ", "/do-choi-cong-nghe/xiaomi.html", "Xiaomi", 8),
        ("Đồng hồ", "/do-choi-cong-nghe/amazfit.html", "Amazfit", 8),
        ("Âm thanh", "/thiet-bi-am-thanh/tai-nghe.html", None, 12),
        ("Âm thanh", "/thiet-bi-am-thanh/loa.html", None, 10),
        ("Màn hình", "/man-hinh.html", None, 12),
        ("Phụ kiện", "/phu-kien/sac-du-phong.html", None, 10),
        ("Phụ kiện", "/phu-kien/chuot-ban-phim-may-tinh.html", None, 10),
    ]
    candidates: list[dict] = []
    seen: set[str] = set()
    skip_slugs = {"mobile.html", "laptop.html", "tablet.html", "man-hinh.html", "phu-kien.html", "thiet-bi-am-thanh.html", "do-choi-cong-nghe.html", "tivi.html", "nha-thong-minh.html", "hang-cu.html"}

    for category, route, hint_brand, limit in routes:
        if "cellphones.com.vn" in client.blocked_hosts:
            break
        listing = client.get_text(f"https://cellphones.com.vn{route}", min_delay=0.45)
        if not listing:
            continue
        raw_links = re.findall(r'href="(https://cellphones\.com\.vn/[a-z0-9-]+\.html|/[a-z0-9-]+\.html)"', listing)
        links = list(dict.fromkeys(urljoin("https://cellphones.com.vn", l) for l in raw_links))
        got = 0
        for url in links:
            if got >= limit:
                break
            slug = urlsplit(url).path.lstrip("/")
            if slug in skip_slugs or "-" not in slug or len(slug) < 12 or url in seen:
                continue
            seen.add(url)
            html = client.get_text(url, min_delay=0.35)
            if not html:
                continue
            item = parse_jsonld_product(html, url, category, "CellphoneS", hint_brand)
            if item:
                candidates.append(item)
                got += 1
    print(f"  CellphoneS candidates: {len(candidates)} ({dict(Counter(c['category'] for c in candidates))})", flush=True)
    return candidates


def collect_phongvu(client: PoliteClient) -> list[dict]:
    print("\n[4/6] Collecting Phong Vũ...", flush=True)
    routes = [
        ("Linh kiện PC", "/c/linh-kien-may-tinh", 18),
        ("Màn hình", "/c/man-hinh-may-tinh", 14),
        ("Phụ kiện", "/c/chuot-may-tinh", 12),
        ("Âm thanh", "/c/tai-nghe", 10),
        ("Laptop", "/c/laptop", 10),
    ]
    candidates: list[dict] = []
    seen: set[str] = set()
    for category, route, limit in routes:
        if "phongvu.vn" in client.blocked_hosts:
            break
        listing = client.get_text(f"https://phongvu.vn{route}", min_delay=0.4)
        if not listing:
            continue
        links = list(dict.fromkeys(re.findall(r'href="(/[^"#?]+--s\d+)"', listing)))
        got = 0
        for path in links:
            if got >= limit:
                break
            url = f"https://phongvu.vn{path}"
            if url in seen:
                continue
            seen.add(url)
            html = client.get_text(url, min_delay=0.35)
            if not html:
                continue
            item = parse_jsonld_product(html, url, category, "Phong Vũ")
            if item:
                candidates.append(item)
                got += 1
    print(f"  Phong Vũ candidates: {len(candidates)} ({dict(Counter(c['category'] for c in candidates))})", flush=True)
    return candidates


def collect_gearvn(client: PoliteClient) -> list[dict]:
    print("\n[5/6] Collecting GEARVN...", flush=True)
    routes = [
        ("Linh kiện PC", "/collections/linh-kien-may-tinh", 14),
        ("Linh kiện PC", "/collections/vga-card-man-hinh", 10),
        ("Linh kiện PC", "/collections/cpu-bo-vi-xu-ly", 10),
        ("Màn hình", "/collections/man-hinh", 10),
        ("Phụ kiện", "/collections/ban-phim-may-tinh", 8),
        ("Phụ kiện", "/collections/chuot-may-tinh", 8),
    ]
    candidates: list[dict] = []
    seen: set[str] = set()
    for category, route, limit in routes:
        if "gearvn.com" in client.blocked_hosts:
            break
        listing = client.get_text(f"https://gearvn.com{route}", min_delay=0.45)
        if not listing:
            continue
        links = list(dict.fromkeys(re.findall(r'href="(/products/[^"#?]+)"', listing)))
        got = 0
        for path in links:
            if got >= limit:
                break
            url = f"https://gearvn.com{path}"
            if url in seen:
                continue
            seen.add(url)
            html = client.get_text(url, min_delay=0.35)
            if not html:
                continue
            item = parse_jsonld_product(html, url, category, "GEARVN")
            if item:
                candidates.append(item)
                got += 1
    print(f"  GEARVN candidates: {len(candidates)} ({dict(Counter(c['category'] for c in candidates))})", flush=True)
    return candidates


def collect_tgdd_local() -> list[dict]:
    print("\n[6/6] Loading verified Thế Giới Di Động snapshot...", flush=True)
    if not TGDD_SEED.exists():
        return []
    raw = json.loads(TGDD_SEED.read_text(encoding="utf-8"))
    candidates: list[dict] = []
    for row in raw:
        category = row.get("category")
        if category not in TARGETS:
            continue
        title = plain_text(row.get("title"))
        brand = normalize_brand(row.get("brand"), title)
        if not brand:
            continue
        price = int(row.get("price") or 0)
        if not 150_000 <= price <= 99_000_000:
            continue
        specs = {plain_text(s["name"])[:80]: plain_text(s["value"])[:300] for s in (row.get("specifications") or []) if s.get("name") and s.get("value")}
        for k, v in extract_title_specs(title, category).items():
            specs.setdefault(k, v)
        slug = urlsplit(row["source_url"]).path.rstrip("/").rsplit("/", 1)[-1]
        candidates.append({
            "category": category,
            "title": title[:200],
            "brand": brand,
            "model": slug[:120],
            "source_id": slug[:120],
            "price": price,
            "currency": "VND",
            "price_kind": "retail_reference_price",
            "rating": float(row.get("rating") or 0),
            "specifications": dict(list(specs.items())[:25]),
            "source": "Thế Giới Di Động",
            "source_url": row["source_url"],
            "price_checked_at": row.get("source_synced_at") or datetime.now(timezone.utc).isoformat(),
            "images": [row["source_image_url"]],
        })
    print(f"  TGDD snapshot candidates: {len(candidates)}", flush=True)
    return candidates


def save_outputs(rows: list[dict]):
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    (ROOT / "products.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    csv_fields = ["category", "title", "brand", "model", "price", "currency", "rating", "source", "source_url", "image_file"]
    with (ROOT / "products.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in csv_fields})

    summary = {
        "products": len(rows),
        "by_category": dict(Counter(r["category"] for r in rows)),
        "by_source": dict(Counter(r["source"] for r in rows)),
        "by_currency": dict(Counter(r["currency"] for r in rows)),
        "unique_brands": len({r["brand"] for r in rows}),
        "brands": sorted({r["brand"] for r in rows}),
        "unique_image_files": len({r["image_file"] for r in rows}),
        "unique_image_urls": len({r["image_url"] for r in rows}),
    }
    (ROOT / "verified-summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    client = PoliteClient()

    # Run per-source collectors in parallel (each source hits a different host politely)
    with ThreadPoolExecutor(max_workers=5) as pool:
        f_mz = pool.submit(collect_memoryzone, PoliteClient())
        f_hh = pool.submit(collect_hoanghamobile, PoliteClient())
        f_cps = pool.submit(collect_cellphones, PoliteClient())
        f_pv = pool.submit(collect_phongvu, PoliteClient())
        f_gv = pool.submit(collect_gearvn, PoliteClient())

        all_candidates: list[dict] = []
        all_candidates.extend(collect_tgdd_local())
        for fut in (f_cps, f_hh, f_pv, f_gv, f_mz):
            try:
                all_candidates.extend(fut.result())
            except Exception as exc:
                print(f"Collector error: {exc}", file=sys.stderr, flush=True)

    print(f"\nTotal raw candidates collected: {len(all_candidates)}", flush=True)

    # Interleave sources so every category gets a balanced mix across sources & brands
    by_cat: dict[str, list[dict]] = {cat: [] for cat in TARGETS}
    for cand in all_candidates:
        if cand["category"] in by_cat:
            by_cat[cand["category"]].append(cand)

    # Clean old images directory before saving verified VN images
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    for old_img in IMAGES_DIR.glob("*.jpg"):
        old_img.unlink()

    accepted: list[dict] = []
    seen_urls: set[str] = set()
    seen_titles: set[str] = set()
    seen_models: set[tuple[str, str, str]] = set()
    seen_img_urls: set[str] = set()
    seen_sha: set[str] = set()
    seen_pixels: set[str] = set()
    now_iso = datetime.now(timezone.utc).isoformat()

    for category, target in TARGETS.items():
        cands = by_cat[category]
        # Prefer diverse sources first (interleave by source)
        by_src: dict[str, list[dict]] = {}
        for c in cands:
            by_src.setdefault(c["source"], []).append(c)
        ordered: list[dict] = []
        src_keys = list(by_src.keys())
        idx = 0
        while True:
            added = False
            for sk in src_keys:
                if idx < len(by_src[sk]):
                    ordered.append(by_src[sk][idx])
                    added = True
            if not added:
                break
            idx += 1

        cat_count = 0
        for cand in ordered:
            if cat_count >= target:
                break
            norm_title = re.sub(r"\s+", " ", cand["title"]).casefold()
            model_key = (category, cand["brand"].casefold(), re.sub(r"[^a-z0-9]", "", cand["model"].casefold()))
            if cand["source_url"] in seen_urls or norm_title in seen_titles or model_key in seen_models:
                continue

            img_result = download_and_verify_image(client, cand["images"])
            if not img_result:
                continue
            img_url, jpeg_bytes, pixel_hash, width, height = img_result
            sha = hashlib.sha256(jpeg_bytes).hexdigest()
            if img_url in seen_img_urls or sha in seen_sha or pixel_hash in seen_pixels:
                continue

            fname = f"{hashlib.sha256(cand['source_url'].encode()).hexdigest()[:24]}.jpg"
            (IMAGES_DIR / fname).write_bytes(jpeg_bytes)

            record = {
                "category": category,
                "title": cand["title"],
                "brand": cand["brand"],
                "model": cand["model"],
                "source_id": cand["source_id"],
                "price": cand["price"],
                "currency": "VND",
                "price_kind": "retail_reference_price",
                "rating": cand.get("rating", 0.0),
                "specifications": cand["specifications"],
                "source": cand["source"],
                "source_url": cand["source_url"],
                "price_checked_at": cand["price_checked_at"],
                "image_url": img_url,
                "image_file": f"images/{fname}",
                "image_sha256": sha,
                "image_pixel_sha256": pixel_hash,
                "image_width_source": width,
                "image_height_source": height,
                "image_checked_at": now_iso,
            }
            accepted.append(record)
            seen_urls.add(cand["source_url"])
            seen_titles.add(norm_title)
            seen_models.add(model_key)
            seen_img_urls.add(img_url)
            seen_sha.add(sha)
            seen_pixels.add(pixel_hash)
            cat_count += 1
        print(f"  Final {category:15}: {cat_count}/{target}", flush=True)

    summary = save_outputs(accepted)
    print("\n=== SUMMARY ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def topup_watches():
    existing = json.loads((ROOT / "products.json").read_text(encoding="utf-8"))
    client = PoliteClient()
    watch_routes = [
        ("/do-choi-cong-nghe.html", None, 16),
        ("/do-choi-cong-nghe/apple-watch.html", "Apple", 12),
        ("/do-choi-cong-nghe/samsung.html", "Samsung", 8),
        ("/do-choi-cong-nghe/garmin.html", "Garmin", 12),
        ("/do-choi-cong-nghe/huawei.html", "Huawei", 10),
        ("/do-choi-cong-nghe/xiaomi.html", "Xiaomi", 10),
        ("/do-choi-cong-nghe/amazfit.html", "Amazfit", 10),
        ("/do-choi-cong-nghe/coros.html", "Coros", 6),
    ]
    seen_urls = {r["source_url"] for r in existing}
    seen_titles = {re.sub(r"\s+", " ", r["title"]).casefold() for r in existing}
    seen_models = {(r["category"], r["brand"].casefold(), re.sub(r"[^a-z0-9]", "", r["model"].casefold())) for r in existing}
    seen_img_urls = {r["image_url"] for r in existing}
    seen_sha = {r["image_sha256"] for r in existing}
    seen_pixels = {r["image_pixel_sha256"] for r in existing}
    watch_count = sum(1 for r in existing if r["category"] == "Đồng hồ")
    target = TARGETS["Đồng hồ"]
    now_iso = datetime.now(timezone.utc).isoformat()

    print(f"Topping up Đồng hồ from {watch_count} -> {target}...", flush=True)
    for route, hint_brand, limit in watch_routes:
        if watch_count >= target or "cellphones.com.vn" in client.blocked_hosts:
            break
        listing = client.get_text(f"https://cellphones.com.vn{route}", min_delay=0.4)
        if not listing:
            continue
        raw_links = re.findall(r'href="(https://cellphones\.com\.vn/[a-z0-9-]+\.html|/[a-z0-9-]+\.html)"', listing)
        links = list(dict.fromkeys(urljoin("https://cellphones.com.vn", l) for l in raw_links))
        got = 0
        for url in links:
            if watch_count >= target or got >= limit:
                break
            slug = urlsplit(url).path.lstrip("/")
            if slug.count("/") > 0 or "-" not in slug or len(slug) < 12 or url in seen_urls:
                continue
            if not any(k in slug for k in ("watch", "dong-ho", "garmin", "band", "amazfit", "coros", "forerunner", "fenix", "instinct", "venu")):
                continue
            html = client.get_text(url, min_delay=0.35)
            if not html:
                continue
            cand = parse_jsonld_product(html, url, "Đồng hồ", "CellphoneS", hint_brand)
            if not cand:
                continue
            norm_title = re.sub(r"\s+", " ", cand["title"]).casefold()
            model_key = ("Đồng hồ", cand["brand"].casefold(), re.sub(r"[^a-z0-9]", "", cand["model"].casefold()))
            if norm_title in seen_titles or model_key in seen_models:
                continue
            img_result = download_and_verify_image(client, cand["images"])
            if not img_result:
                continue
            img_url, jpeg_bytes, pixel_hash, width, height = img_result
            sha = hashlib.sha256(jpeg_bytes).hexdigest()
            if img_url in seen_img_urls or sha in seen_sha or pixel_hash in seen_pixels:
                continue
            fname = f"{hashlib.sha256(cand['source_url'].encode()).hexdigest()[:24]}.jpg"
            (IMAGES_DIR / fname).write_bytes(jpeg_bytes)
            existing.append({
                "category": "Đồng hồ",
                "title": cand["title"],
                "brand": cand["brand"],
                "model": cand["model"],
                "source_id": cand["source_id"],
                "price": cand["price"],
                "currency": "VND",
                "price_kind": "retail_reference_price",
                "rating": cand.get("rating", 0.0),
                "specifications": cand["specifications"],
                "source": cand["source"],
                "source_url": cand["source_url"],
                "price_checked_at": cand["price_checked_at"],
                "image_url": img_url,
                "image_file": f"images/{fname}",
                "image_sha256": sha,
                "image_pixel_sha256": pixel_hash,
                "image_width_source": width,
                "image_height_source": height,
                "image_checked_at": now_iso,
            })
            seen_urls.add(url)
            seen_titles.add(norm_title)
            seen_models.add(model_key)
            seen_img_urls.add(img_url)
            seen_sha.add(sha)
            seen_pixels.add(pixel_hash)
            watch_count += 1
            got += 1
            print(f"  + [{watch_count}/{target}] {cand['brand']} - {cand['title']}", flush=True)

    # Also top up from Hoàng Hà Mobile /dong-ho-thong-minh/ if still under target
    if watch_count < target:
        for route, hint_brand in (
            ("/dong-ho/apple-watch", "Apple"),
            ("/dong-ho/garmin", "Garmin"),
            ("/dong-ho/huawei", "Huawei"),
            ("/dong-ho/samsung-galaxy-watch", "Samsung"),
            ("/dong-ho/amazfit", "Amazfit"),
            ("/dong-ho/xiaomi", "Xiaomi"),
        ):
            if watch_count >= target:
                break
            listing = client.get_text(f"https://hoanghamobile.com{route}", min_delay=0.35)
            if not listing:
                continue
            links = list(dict.fromkeys(re.findall(r'href="(/dong-ho-thong-minh/[a-z0-9-]+)"', listing)))
            for path in links:
                if watch_count >= target:
                    break
                url = f"https://hoanghamobile.com{path}"
                if url in seen_urls:
                    continue
                html = client.get_text(url, min_delay=0.35)
                if not html:
                    continue
                cand = parse_jsonld_product(html, url, "Đồng hồ", "Hoàng Hà Mobile", hint_brand)
                if not cand:
                    continue
                norm_title = re.sub(r"\s+", " ", cand["title"]).casefold()
                model_key = ("Đồng hồ", cand["brand"].casefold(), re.sub(r"[^a-z0-9]", "", cand["model"].casefold()))
                if norm_title in seen_titles or model_key in seen_models:
                    continue
                img_result = download_and_verify_image(client, cand["images"])
                if not img_result:
                    continue
                img_url, jpeg_bytes, pixel_hash, width, height = img_result
                sha = hashlib.sha256(jpeg_bytes).hexdigest()
                if img_url in seen_img_urls or sha in seen_sha or pixel_hash in seen_pixels:
                    continue
                fname = f"{hashlib.sha256(cand['source_url'].encode()).hexdigest()[:24]}.jpg"
                (IMAGES_DIR / fname).write_bytes(jpeg_bytes)
                existing.append({
                    "category": "Đồng hồ",
                    "title": cand["title"],
                    "brand": cand["brand"],
                    "model": cand["model"],
                    "source_id": cand["source_id"],
                    "price": cand["price"],
                    "currency": "VND",
                    "price_kind": "retail_reference_price",
                    "rating": cand.get("rating", 0.0),
                    "specifications": cand["specifications"],
                    "source": cand["source"],
                    "source_url": cand["source_url"],
                    "price_checked_at": cand["price_checked_at"],
                    "image_url": img_url,
                    "image_file": f"images/{fname}",
                    "image_sha256": sha,
                    "image_pixel_sha256": pixel_hash,
                    "image_width_source": width,
                    "image_height_source": height,
                    "image_checked_at": now_iso,
                })
                seen_urls.add(url)
                seen_titles.add(norm_title)
                seen_models.add(model_key)
                seen_img_urls.add(img_url)
                seen_sha.add(sha)
                seen_pixels.add(pixel_hash)
                watch_count += 1
                print(f"  + [{watch_count}/{target}] {cand['brand']} - {cand['title']}", flush=True)

    summary = save_outputs(existing)
    print("\n=== UPDATED SUMMARY ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if "--topup-watches" in sys.argv:
        topup_watches()
    else:
        main()
