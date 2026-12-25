import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ...database import SessionLocal, get_db
from ...extensions import limiter
from ...models import Product
from ...routers.auth import require_admin
from ...routers.deps import get_image_service
from ..accounts.access import get_optional_user, require_customer
from ..catalog.repository import catalog, product_cards
from .generation import answer_chunks, model_name
from .models import AssistantSettings, ChatMessage
from .retrieval import rank_products

router = APIRouter(tags=["shop assistant"])


class SettingsInput(BaseModel):
    assistant_enabled: bool
    assistant_message: str = Field(min_length=1, max_length=500)
    assistant_mode: Literal["catalog", "ollama"] = "catalog"


class HistoryTurn(BaseModel):
    question: str = Field(max_length=500)
    answer: str = Field(default="", max_length=1000)


class Question(BaseModel):
    message: str = Field(min_length=2, max_length=500)
    history: list[HistoryTurn] = Field(default_factory=list, max_length=6)


@router.get("/assistant/settings")
def greeting(db=Depends(get_db)):
    return db.get(AssistantSettings, 1)


@router.get("/assistant/history")
def get_history(user=Depends(require_customer), db=Depends(get_db), images=Depends(get_image_service)):
    records = (
        db.query(ChatMessage)
        .filter(ChatMessage.user_id == user.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(20)
        .all()
    )
    records.reverse()
    all_ids = {pid for rec in records for pid in (rec.product_ids or [])}
    products_map = {}
    if all_ids:
        products = catalog(db).filter(Product.id.in_(all_ids)).all()
        products_map = {str(row["id"]): row for row in product_cards(db, products, images)}
    return [
        {
            "id": str(rec.id),
            "question": rec.question,
            "answer": rec.answer,
            "products": [products_map[pid] for pid in (rec.product_ids or []) if pid in products_map],
            "created_at": rec.created_at,
        }
        for rec in records
    ]


@router.delete("/assistant/history", status_code=204)
def clear_history(user=Depends(require_customer), db=Depends(get_db)):
    db.query(ChatMessage).filter(ChatMessage.user_id == user.id).delete(synchronize_session=False)
    db.commit()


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
    return {
        "assistant_enabled": settings.assistant_enabled,
        "assistant_message": settings.assistant_message,
        "assistant_mode": settings.assistant_mode,
        "model_available": bool(model_name()),
    }


def event(kind, value):
    return f"event: {kind}\ndata: {json.dumps(jsonable_encoder(value), ensure_ascii=False)}\n\n"


def _persist_chat(user_id, question: str, answer: str, product_ids: list[str]):
    try:
        with SessionLocal() as session:
            session.add(ChatMessage(user_id=user_id, question=question, answer=answer, product_ids=product_ids))
            session.commit()
    except Exception:
        return


@router.post("/assistant/stream")
@limiter.limit("20/minute")
def stream_answer(
    request: Request,
    data: Question,
    user=Depends(get_optional_user),
    db=Depends(get_db),
    images=Depends(get_image_service),
):
    if user is not None and user.role != "customer":
        raise HTTPException(403, "Chỉ khách hàng và khách truy cập có thể dùng trợ lý mua sắm")
    settings = db.get(AssistantSettings, 1)
    if not settings.assistant_enabled:
        raise HTTPException(503, "Trợ lý đang tạm dừng")

    history = [turn.model_dump() for turn in data.history]
    if not history and user is not None:
        recent = (
            db.query(ChatMessage)
            .filter(ChatMessage.user_id == user.id)
            .order_by(ChatMessage.created_at.desc())
            .limit(3)
            .all()
        )
        history = [{"question": r.question, "answer": r.answer} for r in reversed(recent)]

    products = rank_products(data.message, catalog(db).all(), history=history)
    recommendations = product_cards(db, products, images)
    use_model = settings.assistant_mode == "ollama" and bool(model_name())
    user_id = user.id if user is not None else None

    def stream():
        chunks: list[str] = []

        def emit_text(part: str):
            chunks.append(part)
            return event("text", part)

        if recommendations:
            yield emit_text("Mình tìm được các mẫu phù hợp trong danh mục. ")
            yield event("products", recommendations)
            if use_model:
                try:
                    for chunk in answer_chunks(data.message, recommendations, history=history):
                        yield emit_text(chunk)
                except (OSError, ValueError):
                    yield emit_text(" Bạn có thể xem thông tin chính xác trong các sản phẩm bên dưới.")
            else:
                yield emit_text("Bạn có thể mở từng sản phẩm hoặc thêm trực tiếp vào giỏ hàng bên dưới.")
        else:
            yield emit_text("Mình chưa tìm thấy sản phẩm phù hợp. Hãy thử tên hãng, loại thiết bị hoặc khoảng giá.")

        if user_id is not None:
            _persist_chat(user_id, data.message, "".join(chunks), [str(item["id"]) for item in recommendations])
        yield event("done", {})

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
