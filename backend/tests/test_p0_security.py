from io import BytesIO
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from fastapi.testclient import TestClient

from app.main import app
from app.services.image_service import ImageService, detect_image_format


class ImageSecurityTests(IsolatedAsyncioTestCase):
    def test_detect_valid_image_magic_bytes(self):
        self.assertEqual(detect_image_format(b"\x89PNG\r\n\x1a\n" + b"0" * 16), ("image/png", "png"))
        self.assertEqual(detect_image_format(b"\xff\xd8\xff\xe0" + b"0" * 16), ("image/jpeg", "jpg"))
        self.assertEqual(detect_image_format(b"RIFF1234WEBP" + b"0" * 16), ("image/webp", "webp"))

    def test_reject_spoofed_non_image_payload(self):
        for payload in (b"<svg><script>alert(1)</script></svg>", b"<html>evil</html>", b"plain text"):
            with self.assertRaises(HTTPException) as ctx:
                detect_image_format(payload)
            self.assertEqual(ctx.exception.status_code, 422)

    @patch("app.services.image_service.storage_client")
    @patch("app.services.image_service.ensure_bucket")
    async def test_upload_generates_uuid_key_and_ignores_malicious_filename(self, _ensure, mock_storage):
        service = ImageService()
        upload = UploadFile(file=BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 32), filename="../../evil.svg")
        product_id = uuid4()
        key = await service.create_image(product_id, upload, "image/png")
        self.assertTrue(key.startswith(f"products/{product_id}/"))
        self.assertTrue(key.endswith(".png"))
        self.assertNotIn("..", key)
        self.assertNotIn("evil", key)
        mock_storage.put_object.assert_called_once()
        self.assertEqual(mock_storage.put_object.call_args.kwargs["ContentType"], "image/png")


class SecuritySurfaceTests(TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_health_has_security_headers_and_no_low_rate_limit(self):
        for _ in range(8):
            res = self.client.get("/health")
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(res.headers.get("X-Frame-Options"), "DENY")
            self.assertEqual(res.headers.get("Referrer-Policy"), "strict-origin-when-cross-origin")

    def test_legacy_routes_are_removed(self):
        for method, path in (
            ("GET", "/users"),
            ("POST", "/users"),
            ("GET", "/products"),
            ("GET", "/carts"),
            ("POST", "/payment/checkout"),
            ("GET", "/admin/products"),
            ("GET", "/uploads/test.jpg"),
        ):
            res = self.client.request(method, path)
            self.assertEqual(res.status_code, 404, f"{method} {path} should be 404")
