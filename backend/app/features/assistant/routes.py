import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ...database import get_db
from ...extensions import limiter
from ...routers.auth import require_admin
from ...routers.deps import get_image_service
from ..accounts.access import require_customer
from ..catalog.repository import catalog, product_data
from .models import AssistantSettings
from .generation import answer_chunks, model_name
from .retrieval import rank_products

router = APIRouter(tags=["shop assistant"])


class SettingsInput(BaseModel):
    assistant_enabled: bool
    assistant_message: str = Field(min_length=1, max_length=500)
    assistant_mode: Literal["catalog", "ollama"] = "catalog"


class Question(BaseModel):
    message: str = Field(min_length=2, max_length=500)


@router.get("/assistant/settings", dependencies=[Depends(require_customer)])
def greeting(db=Depends(get_db)):
    return db.get(AssistantSettings, 1)


@router.put("/assistant/settings", dependencies=[Depends(require_admin)])
def update_settings(data: SettingsInput, db=Depends(get_db)):
    if data.assistant_mode == "ollama" and not model_name():
        raise HTTPException(422, "Cấu hình SHOP_OLLAMA_MODEL trên máy chủ trước")
    settings = db.get(AssistantSettings, 1)
    settings.assistant_enabled = data.assistant_enabled
    settings.assistant_message = data.assistant_message
    settings.assistant_mode = data.assistant_mode
    db.commit()
    db.refresh(settings)
    return settings


@router.get("/operations/assistant", dependencies=[Depends(require_admin)])
def admin_settings(db=Depends(get_db)):
    settings = db.get(AssistantSettings, 1)
    return {"assistant_enabled": settings.assistant_enabled, "assistant_message": settings.assistant_message,
            "assistant_mode": settings.assistant_mode, "model_available": bool(model_name())}


def event(kind, value):
    return f"event: {kind}\ndata: {json.dumps(jsonable_encoder(value), ensure_ascii=False)}\n\n"


@router.post("/assistant/stream", dependencies=[Depends(require_customer)])
@limiter.limit("20/minute")
def stream_answer(request: Request, data: Question, db=Depends(get_db), images=Depends(get_image_service)):
    settings = db.get(AssistantSettings, 1)
    if not settings.assistant_enabled:
        raise HTTPException(503, "Trợ lý đang tạm dừng")
    products = rank_products(data.message, catalog(db).all())
    recommendations = [product_data(p, images) for p in products]
    use_model = settings.assistant_mode == "ollama" and bool(model_name())

    def stream():
        if recommendations:
            yield event("text", "Mình tìm được các mẫu phù hợp trong danh mục. ")
            yield event("products", recommendations)
            if use_model:
                try:
                    for chunk in answer_chunks(data.message, recommendations):
                        yield event("text", chunk)
                except (OSError, ValueError):
                    yield event("text", " Bạn có thể xem thông tin chính xác trong các sản phẩm bên dưới.")
            else:
                yield event("text", "Bạn có thể mở từng sản phẩm để xem cấu hình và giá hiện tại.")
        else:
            yield event("text", "Mình chưa tìm thấy sản phẩm phù hợp. Hãy thử tên hãng, loại thiết bị hoặc ngân sách.")
        yield event("done", {})

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
