from fastapi import UploadFile
from fastapi import HTTPException
from botocore.exceptions import ClientError
from ..storage.storage import storage_client, ensure_bucket, public_storage_client

BUCKET = "image-bucket"

class ImageService:
    def __init__(self, bucket: str = BUCKET):
        self.bucket = bucket
        ensure_bucket(self.bucket)

    def validate_image(self, content_type: str):
        if not content_type or not content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail="Upload must be an image file")

    async def create_image(self, product_id: int, upload_file: UploadFile, content_type: str):
        self.validate_image(content_type or upload_file.content_type)

        object_key = f"products/{product_id}/{upload_file.filename}"

        data = await upload_file.read()
        max_bytes = 10 * 1024 * 1024
        if len(data) > max_bytes:
            raise HTTPException(status_code=400, detail="Image too large")

        try:
            storage_client.put_object(
                Bucket=self.bucket,
                Key=object_key,
                Body=data,
                ContentType=content_type or upload_file.content_type,
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to upload image: {e}")

        return object_key
    
    async def delete_image(self, key:str):
        if not key:
            return
    
        obj_key = key.lstrip("/")

        try:
            storage_client.delete_object(Bucket=self.bucket, Key=obj_key)
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code")
            if code in ("NoSuchKey", "404", "NotFound"):
                return
            raise
        
    
    def get_image_url(self, key:str, expires_in=3600)-> str:
        return public_storage_client.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": self.bucket, "Key": key},
            ExpiresIn=expires_in,
        )
        