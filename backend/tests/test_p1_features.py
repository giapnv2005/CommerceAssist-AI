from decimal import Decimal
from unittest import TestCase
from uuid import uuid4

from app.features.assistant.retrieval import price_bounds, rank_products
from app.features.orders.service import (
    calculate_shipping_fee,
    sign_sandbox_payment,
    verify_sandbox_signature,
)
from tests.test_retrieval import evaluation_catalog


class Phase2UnitTests(TestCase):
    def test_price_bounds_supports_ranges_and_approx(self):
        self.assertEqual(price_bounds("laptop từ 10 đến 20 triệu"), (10_000_000, 20_000_000))
        self.assertEqual(price_bounds("điện thoại 8-12 triệu"), (8_000_000, 12_000_000))
        self.assertEqual(price_bounds("trên 15 triệu"), (15_000_000, None))
        self.assertEqual(price_bounds("khoảng 10 triệu"), (8_000_000, 12_000_000))

    def test_multi_turn_history_helps_followup_retrieval(self):
        catalog = evaluation_catalog()
        history = [{"question": "laptop văn phòng dưới 20 triệu", "answer": "Có Laptop Vivobook"}]
        result = rank_products("ASUS", catalog, history=history)
        self.assertTrue(result)
        self.assertEqual(result[0].category, "Laptop")

    def test_shipping_fee_threshold(self):
        self.assertEqual(calculate_shipping_fee(Decimal("0")), Decimal("0"))
        self.assertEqual(calculate_shipping_fee(Decimal("4999999")), Decimal("30000"))
        self.assertEqual(calculate_shipping_fee(Decimal("5000000")), Decimal("0"))

    def test_sandbox_hmac_signature_verification(self):
        order_id = uuid4()
        sig = sign_sandbox_payment(order_id, 15_000_000)
        self.assertTrue(verify_sandbox_signature(order_id, 15_000_000, sig))
        self.assertFalse(verify_sandbox_signature(order_id, 14_000_000, sig))
        self.assertFalse(verify_sandbox_signature(uuid4(), 15_000_000, sig))
