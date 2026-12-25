import os
from contextlib import contextmanager
from pathlib import Path
from typing import get_args
from datetime import datetime, timedelta, timezone
from unittest import TestCase, skipUnless
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app
from app.models import Product, User
from app.routers.auth import create_access_token
from app.schemas.products import Category
from import_collection import Listing, legacy_seed_ids, publish


@skipUnless(os.environ.get("SHOP_INTEGRATION_TEST") == "1", "Requires migrated PostgreSQL test database")
class ShopIntegrationTests(TestCase):
    def setUp(self):
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.addCleanup(self.connection.close)
        self.addCleanup(self.transaction.rollback)

        def request_session():
            with Session(bind=self.connection, join_transaction_mode="create_savepoint") as db:
                yield db

        app.dependency_overrides[get_db] = request_session
        self.addCleanup(app.dependency_overrides.pop, get_db)
        self.enterContext(patch("app.services.image_service.ensure_bucket"))
        self.client = self.enterContext(TestClient(app, raise_server_exceptions=True))
        with Session(bind=self.connection, join_transaction_mode="create_savepoint") as db:
            self.headers = {}
            self.users = {}
            for key, role in (("customer", "customer"), ("other", "customer"), ("staff", "staff"), ("admin", "admin")):
                user = User(id=uuid4(), username=f"test_{uuid4().hex[:12]}", role=role, hashed_password="unused")
                db.add(user)
                self.users[key] = str(user.id)
                token = create_access_token(user.username, user.id, role, timedelta(minutes=5))
                self.headers[key] = {"Authorization": f"Bearer {token}"}
            product = Product(id=uuid4(), title="Laptop Kiểm thử", brand="Integration", category="Laptop",
                              stock=2, price=10_000_000, rating=4, description="Laptop văn phòng")
            db.add(product)
            self.product = str(product.id)
            db.commit()
        self.payload = {"request_id": str(uuid4()), "recipient": "Khách kiểm thử", "phone": "0901234567",
                        "address": "12 Đường kiểm thử, Hà Nội", "items": [{"id": self.product, "quantity": 1}]}

    def get(self, path, role=None):
        return self.client.get(f"/api/shop{path}", headers=self.headers.get(role))

    def post(self, path, data, role):
        return self.client.post(f"/api/shop{path}", json=data, headers=self.headers[role])

    def patch(self, path, data, role):
        return self.client.patch(f"/api/shop{path}", json=data, headers=self.headers[role])

    def test_public_catalog_and_privilege_boundaries(self):
        self.assertEqual(self.get("/catalog?q=Integration").json()["total"], 1)
        self.assertEqual(self.get("/catalog?q=kiem%20thu").json()["total"], 1)
        self.assertEqual(self.get("/orders").status_code, 401)
        self.assertEqual(self.get("/operations/orders", "customer").status_code, 403)
        self.assertEqual(self.get("/inventory", "staff").status_code, 403)
        self.assertEqual(self.get("/inventory", "admin").status_code, 200)
        self.assertEqual(self.patch(f"/accounts/{self.users['admin']}", {"role": "staff"}, "admin").status_code, 409)
        self.assertEqual(self.patch(f"/accounts/{self.users['other']}", {"role": "staff"}, "admin").status_code, 200)
        self.assertEqual(self.get("/operations/orders", "other").status_code, 200)

    def test_variant_basket_checkout_and_stock_restoration(self):
        def create(sku, price, stock):
            response = self.post(f"/inventory/{self.product}/variants", {
                "sku": sku, "name": sku, "price": price, "stock": stock,
            }, "admin")
            self.assertEqual(response.status_code, 201, response.text)
            return response.json()["id"]

        small = create("RAM-8", 8_000_000, 4)
        large = create("RAM-16", 12_000_000, 1)
        self.assertEqual(self.post("/orders", self.payload, "customer").status_code, 409)
        lines = [
            {"id": self.product, "variant_id": small, "quantity": 2},
            {"id": self.product, "variant_id": large, "quantity": 1},
        ]
        merged = self.post("/cart/merge", {"items": lines}, "customer")
        self.assertEqual(merged.status_code, 200, merged.text)
        self.assertEqual(merged.json()["subtotal"], 28_000_000)
        self.assertEqual(len(merged.json()["items"]), 2)
        outdated = {**lines[1], "expected_price": 10_000_000}
        rejected = self.post("/orders", {**self.payload, "items": [lines[0], outdated]}, "customer")
        self.assertEqual(rejected.status_code, 409)
        changed = self.client.put(
            f"/api/shop/cart/items/{self.product}",
            headers=self.headers["customer"], json={"quantity": 1, "variant_id": small},
        )
        self.assertEqual(changed.json()["subtotal"], 20_000_000)
        deleted = self.client.delete(
            f"/api/shop/cart/items/{self.product}?variant_id={large}", headers=self.headers["customer"]
        )
        self.assertEqual([line["product"]["variant_id"] for line in deleted.json()["items"]], [small])
        payload = {**self.payload, "items": lines}
        self.assertEqual(self.post("/orders", {**payload, "items": lines + lines}, "customer").status_code, 409)
        self.assertEqual(self.post("/orders", {
            **payload, "items": [{**lines[0], "variant_id": str(uuid4())}],
        }, "customer").status_code, 409)
        order = self.post("/orders", payload, "customer")
        self.assertEqual(order.status_code, 201, order.text)
        self.assertEqual(order.json()["total"], 28_000_000)
        self.assertEqual({row["variant_sku"] for row in order.json()["items"]}, {"RAM-8", "RAM-16"})
        self.assertEqual(self.post("/orders", payload, "customer").json()["id"], order.json()["id"])
        self.assertEqual(self.get("/cart", "customer").json()["items"], [])

        def stocks():
            return {v["id"]: v["stock"] for v in self.get(f"/catalog/{self.product}").json()["variants"]}

        self.assertEqual(stocks(), {small: 2, large: 0})
        self.assertEqual(self.get("/catalog?q=Integration").json()["items"][0]["price"], 8_000_000)
        cancel = f"/orders/{order.json()['id']}/cancel"
        self.assertEqual(self.post(cancel, {}, "customer").status_code, 200)
        self.assertEqual(stocks(), {small: 4, large: 1})
        path = f"/operations/inventory/{self.product}/stock"
        self.assertEqual(self.patch(path, {"stock": 1, "variant_id": small}, "staff").status_code, 200)
        self.assertEqual(stocks(), {small: 1, large: 1})
        conflict = self.patch(path, {"stock": 4, "variant_id": small, "expected_stock": 3}, "staff")
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(stocks(), {small: 1, large: 1})
        rows = self.get("/operations/inventory?q=RAM-8", "staff").json()
        self.assertEqual([(r["variant_id"], r["stock"]) for r in rows], [(small, 1)])
        sku_path = f"/inventory/{self.product}/variants/{small}"
        updated = {"name": "8 GB RAM", "price": 7_500_000}
        self.assertEqual(self.patch(sku_path, updated, "staff").status_code, 403)
        self.assertEqual(self.patch(sku_path, updated, "admin").json()["price"], updated["price"])
        self.assertEqual(self.get(f"/catalog/{self.product}").json()["price"], updated["price"])
        self.assertEqual(self.get(f"/inventory/{self.product}/variants", "staff").status_code, 403)
        self.assertEqual(len(self.get(f"/inventory/{self.product}/variants", "admin").json()), 2)
        self.assertEqual(self.get("/wishlist", "customer").json(), [])
        self.assertEqual(self.post(f"/wishlist/{self.product}", {}, "customer").status_code, 201)
        self.assertEqual(self.get("/wishlist", "customer").json()[0]["price"], updated["price"])
        self.assertEqual(self.client.delete(f"/api/shop{sku_path}", headers=self.headers["admin"]).status_code, 204)
        self.assertEqual(stocks(), {large: 1})
        self.assertEqual(self.get("/orders", "customer").json()[0]["total"], 28_000_000)

    def test_checkout_uses_server_price_and_is_idempotent(self):
        self.payload["items"][0]["price"] = 1
        self.assertEqual(self.post("/orders", self.payload, "staff").status_code, 403)
        order = self.post("/orders", self.payload, "customer")
        self.assertEqual(order.status_code, 201, order.text)
        self.assertEqual(order.json()["total"], 10_000_000)
        order_id = order.json()["id"]
        self.assertEqual(self.post("/orders", self.payload, "customer").json()["id"], order_id)
        self.assertEqual(self.get(f"/catalog/{self.product}").json()["stock"], 1)
        blocked = {**self.payload, "request_id": str(uuid4()), "items": [{"id": self.product, "quantity": 2}]}
        self.assertEqual(self.post("/orders", blocked, "customer").status_code, 409)
        self.assertEqual(self.get(f"/catalog/{self.product}").json()["stock"], 1)
        self.assertEqual(self.get("/orders", "other").json(), [])
        self.assertEqual(self.post(f"/orders/{order_id}/cancel", {}, "other").status_code, 404)
        self.assertEqual(self.patch(f"/operations/orders/{order_id}", {"status": "cancelled"}, "staff").status_code, 200)
        self.assertEqual(self.get(f"/catalog/{self.product}").json()["stock"], 2)

    def test_reference_prices_are_not_checkout_prices(self):
        with Session(bind=self.connection, join_transaction_mode="create_savepoint") as db:
            product = db.get(Product, self.product)
            product.price = 0
            product.reference_price = 439.99
            product.reference_currency = "USD"
            db.commit()
        detail = self.get(f"/catalog/{self.product}").json()
        self.assertEqual((detail["price"], detail["currency"], detail["can_order"]), (439.99, "USD", False))
        self.assertEqual(self.get("/catalog?q=Integration&max_price=10000000").json()["total"], 0)
        self.assertEqual(self.post("/orders", self.payload, "customer").status_code, 409)
        approved = self.client.put(f"/api/shop/inventory/{self.product}", headers=self.headers["admin"], json={
            "title": "Laptop Kiểm thử", "category": "Laptop", "brand": "Integration",
            "description": "Đã có giá bán", "price": 10_000_000, "stock": 2,
        })
        self.assertEqual(approved.status_code, 200, approved.text)
        self.assertTrue(approved.json()["can_order"])
        self.assertEqual(self.post("/orders", self.payload, "customer").json()["total"], 10_000_000)

    def test_assistant_stream_and_support_ownership(self):
        result = self.post("/assistant/stream", {"message": "laptop dưới 12 triệu"}, "customer")
        self.assertTrue(result.headers["content-type"].startswith("text/event-stream"))
        self.assertIn("event: products", result.text)
        self.assertIn(self.product, result.text)
        self.assertIn("event: done", result.text)
        ticket = self.post("/support", {"message": "Tôi muốn được tư vấn laptop"}, "customer")
        self.assertEqual(ticket.status_code, 201)
        self.assertEqual(self.get("/support", "other").json(), [])
        self.assertEqual(self.patch(f"/operations/support/{ticket.json()['id']}", {"message": "Đã tiếp nhận"}, "staff").status_code, 200)
        self.assertEqual(self.get("/support", "customer").json()[0]["reply"], "Đã tiếp nhận")
        settings = {"assistant_enabled": False, "assistant_message": "Xin chào", "assistant_mode": "catalog"}
        for role, expected in (("staff", 403), ("admin", 200)):
            result = self.client.put("/api/shop/assistant/settings", json=settings, headers=self.headers[role])
            self.assertEqual(result.status_code, expected)
        self.assertEqual(self.post("/assistant/stream", {"message": "laptop"}, "customer").status_code, 503)

    def test_import_archives_legacy_seed_and_preserves_existing_stock(self):
        seed_id = legacy_seed_ids()[0]
        with Session(bind=self.connection, join_transaction_mode="create_savepoint") as db:
            db.add(Product(id=seed_id, title="Legacy seed", category="Laptop", brand="Example", price=1000, rating=4))
            db.commit()

        products = [
            Listing(title=f"Example {category}", category=category, brand="Example", model=f"EX-{index}",
                    price=1_000_000, currency="VND", source="GEARVN",
                    specifications={"Weight": "100 g", "Color": "Black"},
                    source_url=f"https://gearvn.com/products/example-{index}",
                    image_url="https://cdn.hstatic.net/example.jpg", image_file="images/example.jpg",
                    image_sha256="0" * 64, image_checked_at=datetime.now(timezone.utc))
            for index, category in enumerate(get_args(Category))
        ]

        def session():
            return Session(bind=self.connection, join_transaction_mode="create_savepoint")

        @contextmanager
        def transaction():
            with session() as db, db.begin():
                yield db

        with (patch("import_collection.SessionLocal") as sessions,
              patch("import_collection.read_rows", return_value=[(product, b"image") for product in products]),
              patch("import_collection.ensure_bucket"), patch("import_collection.upload_image")):
            sessions.begin.side_effect = transaction
            self.assertEqual(publish(Path("snapshot.json"), False, 7), (8, 1))
            self.assertEqual(publish(Path("snapshot.json"), False, 20), (8, 0))
        with session() as db:
            self.assertFalse(db.get(Product, seed_id).is_active)
            self.assertTrue(db.get(Product, self.product).is_active)
            self.assertEqual(db.query(Product).filter(Product.source_url == products[0].source_url).one().stock, 7)

    def test_p0_account_deactivation_and_high_value_order(self):
        with Session(bind=self.connection, join_transaction_mode="create_savepoint") as db:
            expensive = Product(id=uuid4(), title="Workstation Cao Cấp", brand="Integration", category="Laptop",
                                stock=5, price=120_000_000, rating=5, description="Đơn vượt 100 triệu")
            db.add(expensive)
            db.commit()
            expensive_id = str(expensive.id)
        high_payload = {**self.payload, "request_id": str(uuid4()), "items": [{"id": expensive_id, "quantity": 1}]}
        high_order = self.post("/orders", high_payload, "customer")
        self.assertEqual(high_order.status_code, 201, high_order.text)
        self.assertEqual(high_order.json()["total"], 120_000_000)
        locked = self.patch(f"/accounts/{self.users['other']}", {"is_active": False}, "admin")
        self.assertEqual(locked.status_code, 200)
        self.assertFalse(locked.json()["is_active"])
        self.assertEqual(self.get("/orders", "other").status_code, 401)

    def test_p1_p2_cart_sandbox_reviews_wishlist_dashboard_and_guest_chat(self):
        merged = self.post("/cart/merge", {"items": [{"id": self.product, "quantity": 1}]}, "customer")
        self.assertEqual(merged.status_code, 200)
        self.assertEqual(merged.json()["subtotal"], 10_000_000)

        guest_chat = self.client.post("/api/shop/assistant/stream", json={"message": "laptop dưới 15 triệu"})
        self.assertEqual(guest_chat.status_code, 200)
        self.assertIn(self.product, guest_chat.text)

        sandbox_payload = {
            **self.payload,
            "request_id": str(uuid4()),
            "payment_method": "vnpay_sandbox",
        }
        created = self.post("/orders", sandbox_payload, "customer")
        self.assertEqual(created.status_code, 201, created.text)
        order_id = created.json()["id"]
        session = self.get(f"/orders/{order_id}/sandbox-payment", "customer")
        self.assertEqual(session.status_code, 200)
        paid = self.post(
            f"/orders/{order_id}/sandbox-payment/callback",
            {"action": "success", "signature": session.json()["signature"]},
            "customer",
        )
        self.assertEqual(paid.status_code, 200)
        self.assertEqual(paid.json()["payment_status"], "paid")
        self.assertEqual(paid.json()["status"], "confirmed")

        self.assertEqual(
            self.post(f"/catalog/{self.product}/reviews", {"rating": 5, "comment": "Chưa hoàn tất đơn"}, "customer").status_code,
            403,
        )
        self.assertEqual(
            self.patch(f"/operations/orders/{order_id}", {"status": "shipping", "tracking_code": "VN123456"}, "staff").status_code,
            200,
        )
        self.assertEqual(
            self.patch(f"/operations/orders/{order_id}", {"status": "fulfilled"}, "staff").status_code,
            200,
        )
        review = self.post(
            f"/catalog/{self.product}/reviews",
            {"rating": 5, "comment": "Máy chạy rất mượt, giao hàng nhanh"},
            "customer",
        )
        self.assertEqual(review.status_code, 201, review.text)

        self.assertEqual(self.post(f"/wishlist/{self.product}", {}, "customer").status_code, 201)
        self.assertEqual(len(self.get("/wishlist", "customer").json()), 1)

        dashboard = self.get("/operations/dashboard", "staff")
        self.assertEqual(dashboard.status_code, 200)
        self.assertNotIn("fulfilled_revenue", dashboard.json())
        self.assertNotIn("pipeline_revenue", dashboard.json())
        self.assertNotIn("top_products", dashboard.json())
        self.assertGreaterEqual(self.get("/operations/dashboard", "admin").json()["fulfilled_revenue"], 10_000_000)
        audits = self.get("/operations/audit-logs", "admin")
        self.assertEqual(audits.status_code, 200)
        self.assertTrue(len(audits.json()) >= 1)


