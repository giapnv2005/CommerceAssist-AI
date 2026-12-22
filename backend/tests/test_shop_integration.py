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
        self.assertGreaterEqual(dashboard.json()["fulfilled_revenue"], 10_000_000)
        audits = self.get("/operations/audit-logs", "admin")
        self.assertEqual(audits.status_code, 200)
        self.assertTrue(len(audits.json()) >= 1)


