"""Publish the verified multi-source Vietnamese VND snapshot to the local shop."""

import argparse
import hashlib
import re
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal, get_args
from urllib.parse import urlsplit
from uuid import NAMESPACE_URL, uuid5

from botocore.exceptions import ClientError
from pydantic import AwareDatetime, BaseModel, Field, TypeAdapter
from sqlalchemy import and_, case, or_, select, update
from sqlalchemy.dialects.postgresql import insert

from app.database import SessionLocal
from app.models.product import Product
from app.services.image_service import BUCKET
from app.storage.storage import ensure_bucket, storage_client
from app.schemas.products import Category

ALLOWED_SOURCES = {
    "CellphoneS",
    "Hoàng Hà Mobile",
    "MemoryZone",
    "Phong Vũ",
    "GEARVN",
    "Thế Giới Di Động",
}
ALLOWED_HOSTS = {
    "cellphones.com.vn",
    "hoanghamobile.com",
    "memoryzone.com.vn",
    "phongvu.vn",
    "gearvn.com",
    "www.thegioididong.com",
}


# Original keys let the importer archive demo products without deleting order history.
LEGACY_FIXED_TITLES = """iPhone 16 128 GB
Galaxy S25 256 GB
Redmi Note 14 8/256 GB
Reno13 5G 256 GB
Galaxy A56 5G 128 GB
Pixel 9 128 GB
MacBook Air M4 13 inch
Vivobook 15 Core i5
IdeaPad Slim 5 Ryzen 5
Nitro V 15 RTX 4050
Inspiron 14 Core 5
Pavilion 15 Ryzen 7
iPad Air M3 11 inch Wi-Fi
iPad A16 128 GB Wi-Fi
Galaxy Tab S10 FE
Pad 7 8/128 GB
Tab M11 128 GB
Galaxy Tab A9+ 64 GB
Ryzen 5 7600
Core i5-14400F
GeForce RTX 4060 Ventus 8 GB
Fury Beast DDR5 32 GB
SSD 990 EVO Plus 1 TB
Nguồn CX650 650 W
UltraGear 24GS60F 24 inch
P2425H 24 inch
Odyssey G5 27 inch QHD
ProArt PA278QV 27 inch
24B30HM2 24 inch
UltraFine 27UP650 27 inch
Chuột MX Master 3S
Bàn phím cơ K2
Củ sạc Nano 65 W
Hub USB-C 6 trong 1
Thẻ nhớ Ultra microSD 128 GB
Webcam C920 HD Pro
WH-1000XM5
AirPods Pro 2 USB-C
Flip 6
Space One
WF-C700N
R1280DBs
Watch Series 10 GPS 42 mm
Galaxy Watch7 Bluetooth 44 mm
Forerunner 165
Balance
Watch S4
Watch GT 5 46 mm""".splitlines()


def legacy_seed_ids():
    prefix = "e-commerce-python/electronics"
    return [uuid5(NAMESPACE_URL, f"{prefix}/hard/{title}") for title in LEGACY_FIXED_TITLES] + [
        uuid5(NAMESPACE_URL, f"{prefix}/soft/{number}") for number in range(1, 1001)
    ]


class Listing(BaseModel):
    title: str = Field(min_length=1, max_length=600)
    brand: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=255)
    category: Category
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: Literal["VND"]
    rating: float = Field(ge=0, le=5, default=0)
    source: Literal["CellphoneS", "Hoàng Hà Mobile", "MemoryZone", "Phong Vũ", "GEARVN", "Thế Giới Di Động"]
    source_url: str = Field(max_length=500)
    image_url: str = Field(max_length=1000)
    image_file: str
    image_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    image_checked_at: AwareDatetime
    price_checked_at: AwareDatetime | None = None
    specifications: dict[str, str]


def read_rows(snapshot: Path):
    entries = TypeAdapter(list[Listing]).validate_json(snapshot.read_bytes())
    if {row.category for row in entries} != set(get_args(Category)) or len({row.source_url for row in entries}) != len(entries):
        raise ValueError("The snapshot must cover every category and have unique source URLs")
    for row in entries:
        source = urlsplit(row.source_url)
        if source.scheme != "https" or source.netloc not in ALLOWED_HOSTS:
            raise ValueError(f"Unexpected source URL: {row.source_url}")
        if not re.fullmatch(r"images/[0-9a-f]{24}\.jpg", row.image_file):
            raise ValueError(f"Invalid snapshot image path: {row.image_file}")
        body = (snapshot.parent / row.image_file).read_bytes()
        if not body.startswith(b"\xff\xd8\xff") or hashlib.sha256(body).hexdigest() != row.image_sha256:
            raise ValueError(f"Invalid snapshot image: {row.image_file}")
        yield row, body


def upload_image(key: str, body: bytes):
    try:
        storage_client.head_object(Bucket=BUCKET, Key=key)
    except ClientError as error:
        if error.response["Error"]["Code"] not in {"404", "NoSuchKey", "NotFound"}:
            raise
        storage_client.put_object(
            Bucket=BUCKET,
            Key=key,
            Body=body,
            ContentType="image/jpeg",
            CacheControl="public, max-age=86400",
        )


def publish(snapshot: Path, bootstrap: bool, initial_stock: int = 15):
    listings = list(read_rows(snapshot))
    snapshot_urls = {row.source_url for row, _ in listings}

    if bootstrap:
        with SessionLocal() as db:
            has_legacy_usd = db.scalar(
                select(Product.id)
                .where(
                    Product.is_active.is_(True),
                    (Product.source_name == "Amazon Reviews 2023") | (Product.reference_currency == "USD"),
                )
                .limit(1)
            )
            has_sellable_vn = db.scalar(
                select(Product.id)
                .where(
                    Product.is_active.is_(True),
                    Product.source_name.in_(ALLOWED_SOURCES),
                    Product.price > 0,
                    Product.stock > 0,
                )
                .limit(1)
            )
            if has_sellable_vn and not has_legacy_usd:
                return 0, 0

    ensure_bucket(BUCKET)
    inputs = []
    for row, body in listings:
        key = f"collection/{row.image_sha256}.jpg"
        upload_image(key, body)
        sale_price = min(int(row.price), 99_999_999)
        facts = [{"name": name[:100], "value": value[:500]} for name, value in row.specifications.items()]
        inputs.append({
            "title": row.title,
            "brand": row.brand,
            "model_code": row.model,
            "category": row.category,
            "reference_price": row.price,
            "reference_currency": "VND",
            "source_name": row.source,
            "source_url": row.source_url,
            "source_image_url": row.image_url,
            "source_synced_at": row.price_checked_at,
            "img_key": key,
            "price": sale_price,
            "stock": initial_stock,
            "rating": row.rating,
            "is_active": True,
            "description": " · ".join(f"{entry['name']}: {entry['value']}" for entry in facts[:8])[:2000],
            "specifications": facts,
        })

    with SessionLocal.begin() as db:
        table = Product.__table__
        insert_rows = insert(table).values(inputs)
        source_managed = (
            "title",
            "brand",
            "model_code",
            "category",
            "reference_price",
            "reference_currency",
            "source_name",
            "source_image_url",
            "source_synced_at",
            "img_key",
            "price",
            "rating",
            "description",
            "specifications",
            "is_active",
        )
        update_values: dict[str, Any] = {field: insert_rows.excluded[field] for field in source_managed}
        update_values["stock"] = case(
            (table.c.stock > 0, table.c.stock),
            else_=insert_rows.excluded.stock,
        )
        db.execute(
            insert_rows.on_conflict_do_update(
                index_elements=[table.c.source_url],
                set_=update_values,
            )
        )
        archived = db.execute(
            update(Product)
            .where(
                Product.is_active.is_(True),
                or_(
                    Product.id.in_(legacy_seed_ids()),
                    Product.source_name == "Amazon Reviews 2023",
                    Product.reference_currency == "USD",
                    and_(Product.source_name.is_not(None), Product.source_url.notin_(snapshot_urls)),
                ),
            )
            .values(is_active=False)
        ).rowcount
    return len(inputs), archived


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--bootstrap", action="store_true")
    parser.add_argument("--initial-stock", type=int, default=15)
    args = parser.parse_args()
    if not 1 <= args.initial_stock <= 1000:
        parser.error("--initial-stock must be between 1 and 1000")
    count, archived = publish(args.snapshot, args.bootstrap, args.initial_stock)
    print(f"Catalog collection: {count} opened for sale (VND), {archived} legacy/Amazon products archived.")
