from datetime import datetime

from pydantic import BaseModel, ConfigDict
from typing import List, Literal, Optional
from uuid import UUID

Category = Literal["Điện thoại", "Laptop", "Máy tính bảng", "Linh kiện PC", "Màn hình", "Phụ kiện", "Âm thanh", "Đồng hồ"]


class CreateProductRequest(BaseModel):
    title: str
    category: str
    price: float
    rating: Optional[float] = 0.0

class UpdateProductRequest(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    price: Optional[float] = None
    rating: Optional[float] = None

class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    category: str
    price: float
    rating: float
    image_url: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

class ProductsPage(BaseModel):
    products: List[ProductResponse]
    total: int
    limit: int
    skip: int
