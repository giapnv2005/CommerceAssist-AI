from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

from app.features.assistant.retrieval import budget_limit, cosine, rank_products, vector
from app.features.assistant.generation import answer_chunks


def evaluation_catalog():
    return [
        SimpleNamespace(title=title, category=category, brand=brand, price=price,
                        description="", stock=3, rating=4)
        for title, category, brand, price in (
            ("Laptop Vivobook", "Laptop", "ASUS", 14_000_000),
            ("Điện thoại Galaxy A56", "Điện thoại", "Samsung", 9_000_000),
            ("Tai nghe WH-1000XM5", "Âm thanh", "Sony", 7_000_000),
            ("SSD NVMe 1 TB", "Linh kiện PC", "Samsung", 2_000_000),
            ("Đồng hồ GPS chạy bộ", "Đồng hồ", "Garmin", 6_000_000),
        )
    ]


class RetrievalUnitTests(TestCase):
    def test_vector_normalizes_vietnamese(self):
        self.assertEqual(vector("ĐIỆN THOẠI"), vector("dien thoai"))
        self.assertEqual(cosine(vector("laptop"), vector("laptop")), 1)

    def test_budget_understands_decimal_millions_and_thousands(self):
        self.assertEqual(budget_limit("dưới 12,5 triệu"), 12_500_000)
        self.assertEqual(budget_limit("tối đa 800k"), 800_000)
        self.assertIsNone(budget_limit("iPhone 16"))

    def test_empty_query_has_no_recommendations(self):
        self.assertEqual(rank_products("tôi muốn mua", []), [])

    @patch("app.features.assistant.generation.urlopen")
    def test_ollama_stream_chunks(self, urlopen):
        response = MagicMock()
        response.__iter__.return_value = iter([
            b'{"message":{"content":"Chao "},"done":false}\n',
            b'{"message":{"content":"ban"},"done":true}\n',
        ])
        urlopen.return_value.__enter__.return_value = response
        self.assertEqual(list(answer_chunks("laptop", [])), ["Chao ", "ban"])
        self.assertTrue(urlopen.call_args.args[0].full_url.endswith("/api/chat"))


class AssistantEvaluation(TestCase):
    def test_catalog_grounding(self):
        catalog = evaluation_catalog()
        cases = (
            ("laptop dưới 20 triệu", "Laptop", 20_000_000),
            ("điện thoại dưới 10 triệu", "Điện thoại", 10_000_000),
            ("tai nghe Sony", "Âm thanh", None),
            ("SSD nâng cấp linh kiện PC", "Linh kiện PC", None),
            ("đồng hồ GPS chạy bộ", "Đồng hồ", None),
        )
        for question, category, maximum in cases:
            with self.subTest(question=question):
                result = rank_products(question, catalog)
                self.assertTrue(result)
                self.assertEqual(result[0].category, category)
                self.assertTrue(all(product in catalog and product.stock > 0 for product in result))
                if maximum:
                    self.assertTrue(all(product.price <= maximum for product in result))

    def test_no_invented_products_or_unavailable_stock(self):
        catalog = evaluation_catalog()
        self.assertFalse(rank_products("vé máy bay đi paris", catalog))
        self.assertFalse(rank_products("laptop dưới 500k", catalog))
        for product in catalog:
            product.stock = 0
        self.assertFalse(rank_products("laptop", catalog))
