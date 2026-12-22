from uuid import uuid4

from botocore.exceptions import ClientError
from fastapi import HTTPException, UploadFile

from ..storage.storage import ensure_bucket, public_storage_client, storage_client

BUCKET = "image-bucket"
MAX_IMAGE_BYTES = 5 * 1024 * 1024


def detect_image_format(data: bytes) -> tuple[str, str]:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "jpg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", "webp"
    raise HTTPException(status_code=422, detail="Tệp ảnh không hợp lệ (chỉ hỗ trợ PNG, JPEG, WebP)")


class ImageService:
    def __init__(self, bucket: str = BUCKET):
        self.bucket = bucket
        ensure_bucket(self.bucket)

    async def create_image(self, product_id, upload_file: UploadFile, content_type: str | None = None):
        data = await upload_file.read(MAX_IMAGE_BYTES + 1)
        if not data:
            raise HTTPException(status_code=422, detail="Tệp ảnh trống")
        if len(data) > MAX_IMAGE_BYTES:
            raise HTTPException(status_code=413, detail="Ảnh vượt quá giới hạn 5 MB")

        detected_mime, ext = detect_image_format(data)
        object_key = f"products/{product_id}/{uuid4().hex}.{ext}"

        try:
            storage_client.put_object(
                Bucket=self.bucket,
                Key=object_key,
                Body=data,
                ContentType=detected_mime,
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Failed to upload image: {exc}")

        return object_key

    async def delete_image(self, key: str):
        if not key:
            return
        obj_key = key.lstrip("/")
        try:
            storage_client.delete_object(Bucket=self.bucket, Key=obj_key)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code")
            if code in ("NoSuchKey", "404", "NotFound"):
                return
            raise

    def get_image_url(self, key: str, expires_in: int = 3600) -> str:
        return public_storage_client.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=expires_in,
        )
