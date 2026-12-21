"""Check the delivered Vietnamese VND catalog and generate a local visual gallery."""

import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from html import escape
from pathlib import Path

from PIL import Image

from collect_vn import ROOT as OUTPUT, TARGETS


def verify(rows):
    images, urls, models, sources = set(), set(), set(), set()
    groups, currencies, sellers = Counter(), Counter(), Counter()
    for row in rows:
        category = row["category"]
        assert category in TARGETS, f"Unknown category: {category}"
        assert all(row[key] for key in ("title", "brand", "model", "source_url", "image_url", "image_checked_at"))
        assert math.isfinite(row["price"]) and row["price"] > 0
        assert row["currency"] == "VND", f"Expected VND only, got {row['currency']}"
        assert isinstance(row["specifications"], dict) and len(row["specifications"]) >= 2
        identity = category, row["brand"].casefold(), re.sub(r"[^a-z0-9]", "", row["model"].casefold())
        assert identity not in models and row["source_url"] not in sources and row["image_url"] not in urls
        models.add(identity)
        sources.add(row["source_url"])
        urls.add(row["image_url"])
        path = OUTPUT / row["image_file"]
        assert path.parent.resolve() == (OUTPUT / "images").resolve()
        checksum = hashlib.sha256(path.read_bytes()).hexdigest()
        assert checksum == row["image_sha256"] and checksum not in images
        images.add(checksum)
        with Image.open(path) as picture:
            assert picture.format == "JPEG" and max(picture.size) <= 700
            assert min(row["image_width_source"], row["image_height_source"]) >= 220
            picture.verify()
        groups[category] += 1
        currencies[row["currency"]] += 1
        sellers[row["source"]] += 1
    files = {f"images/{path.name}" for path in (OUTPUT / "images").glob("*.jpg")}
    assert files == {row["image_file"] for row in rows}
    assert all(groups[category] > 0 for category in TARGETS)
    return {
        "products": len(rows),
        "by_category": dict(groups),
        "by_source": dict(sellers),
        "by_currency": dict(currencies),
        "unique_brands": len({row["brand"] for row in rows}),
        "brands": sorted({row["brand"] for row in rows}),
        "unique_image_files": len(images),
        "unique_image_urls": len(urls),
    }


def gallery(rows, report):
    groups = defaultdict(list)
    for row in rows:
        groups[row["category"]].append(row)
    sections = []
    tabs = []
    for n, (category, items) in enumerate(groups.items()):
        tabs.append(f'<a href="#group-{n}">{escape(category)} · {len(items)}</a>')
        cards = []
        for row in items:
            price = f'{row["price"]:,.0f} ₫'.replace(",", ".")
            specs = "".join(
                f"<dt>{escape(k)}</dt><dd>{escape(v)}</dd>"
                for k, v in row["specifications"].items()
            )
            cards.append(f"""<article>
              <img src="{escape(row['image_file'], quote=True)}" alt="{escape(row['title'], quote=True)}" loading="lazy">
              <div class="info"><small>{escape(row['brand'])} · {escape(row['model'])}</small>
              <h3>{escape(row['title'])}</h3><p class="price">{price}</p>
              <details><summary>Thông số</summary><dl>{specs}</dl></details>
              <a href="{escape(row['source_url'], quote=True)}" target="_blank" rel="noreferrer">{escape(row['source'])} ↗</a></div></article>""")
        sections.append(f'<section id="group-{n}"><h2>{escape(category)} <span>{len(items)}</span></h2><div class="grid">{"".join(cards)}</div></section>')
    page = f"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>Danh mục sản phẩm Việt Nam đã thu thập</title><style>
    *{{box-sizing:border-box}}body{{margin:0;background:#f5f5f7;color:#1d1d1f;font:15px system-ui,sans-serif}}
    main{{width:min(1200px,calc(100% - 36px));margin:auto;padding:34px 0}}h1{{font-size:clamp(28px,5vw,44px);margin:0}}
    nav{{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0}}a{{color:#0071e3}}nav a{{background:#fff;border:1px solid #d2d2d7;border-radius:980px;padding:7px 14px;text-decoration:none;color:#1d1d1f}}
    h2 span{{font-size:14px;color:#6e6e73}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(235px,100%),1fr));gap:14px}}
    article{{background:#fff;border-radius:14px;border:1px solid rgba(0,0,0,.08);overflow:hidden}}.info{{padding:13px}}
    img{{width:100%;height:175px;object-fit:contain;padding:10px;display:block;border-bottom:1px solid rgba(0,0,0,.06)}}
    h3{{font-size:14px;line-height:1.4;margin:6px 0}}small{{color:#6e6e73}}.price{{font-weight:700;color:#d0021c}}
    dl{{display:grid;grid-template-columns:1fr 1.5fr;gap:6px;font-size:13px}}dd{{margin:0;overflow-wrap:anywhere}}
    details{{margin-bottom:9px}}summary{{cursor:pointer}}section{{margin:28px 0}}
    </style></head><body><main><h1>Danh mục sản phẩm Việt Nam (100% VNĐ)</h1>
    <p>{report['products']} sản phẩm · {len(report['by_source'])} nguồn bán lẻ VN · {report['unique_brands']} thương hiệu chuẩn hóa · {report['unique_image_files']} ảnh JPEG đã xác minh</p>
    <nav aria-label="Danh mục">{''.join(tabs)}</nav>{''.join(sections)}</main></body></html>"""
    (OUTPUT / "index.html").write_text(page, encoding="utf-8")


if __name__ == "__main__":
    rows = json.loads((OUTPUT / "products.json").read_text(encoding="utf-8"))
    report = verify(rows)
    gallery(rows, report)
    (OUTPUT / "verified-summary.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
