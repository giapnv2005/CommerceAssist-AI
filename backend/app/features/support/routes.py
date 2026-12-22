from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, StringConstraints

from ...database import get_db
from ...models import Order
from ..accounts.access import require_customer, require_staff
from .models import Ticket, TicketMessage

router = APIRouter(tags=["shop support"])


class Message(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=2000)]
    order_id: UUID | None = None
    status: Literal["open", "in_progress", "resolved"] | None = None


def _ticket_data(db, ticket: Ticket):
    messages = (
        db.query(TicketMessage)
        .filter(TicketMessage.ticket_id == ticket.id)
        .order_by(TicketMessage.created_at.asc())
        .all()
    )
    return {
        "id": ticket.id,
        "user_id": ticket.user_id,
        "order_id": ticket.order_id,
        "status": ticket.status,
        "message": ticket.message,
        "reply": ticket.reply,
        "created_at": ticket.created_at,
        "messages": [
            {
                "id": m.id,
                "sender_role": m.sender_role,
                "message": m.message,
                "created_at": m.created_at,
            }
            for m in messages
        ],
    }


@router.get("/support")
def my_tickets(user=Depends(require_customer), db=Depends(get_db)):
    rows = db.query(Ticket).filter(Ticket.user_id == user.id).order_by(Ticket.created_at.desc()).all()
    return [_ticket_data(db, t) for t in rows]


@router.post("/support", status_code=201)
def create_ticket(data: Message, user=Depends(require_customer), db=Depends(get_db)):
    order_id = None
    if data.order_id is not None:
        owned = db.query(Order).filter(Order.id == data.order_id, Order.user_id == user.id).first()
        if owned is None:
            raise HTTPException(404, "Không tìm thấy đơn hàng liên kết")
        order_id = owned.id
    ticket = Ticket(user_id=user.id, order_id=order_id, status="open", message=data.message)
    db.add(ticket)
    db.flush()
    db.add(TicketMessage(ticket_id=ticket.id, sender_id=user.id, sender_role="customer", message=data.message))
    db.commit()
    db.refresh(ticket)
    return _ticket_data(db, ticket)


@router.post("/support/{ticket_id}/messages", status_code=201)
def customer_followup(ticket_id: UUID, data: Message, user=Depends(require_customer), db=Depends(get_db)):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id, Ticket.user_id == user.id).with_for_update().first()
    if ticket is None:
        raise HTTPException(404, "Không tìm thấy yêu cầu hỗ trợ")
    db.add(TicketMessage(ticket_id=ticket.id, sender_id=user.id, sender_role="customer", message=data.message))
    if ticket.status == "resolved":
        ticket.status = "open"
    db.commit()
    db.refresh(ticket)
    return _ticket_data(db, ticket)


@router.get("/operations/support", dependencies=[Depends(require_staff)])
def staff_tickets(
    response: Response,
    status: str = "",
    page: int | None = Query(None, ge=1),
    size: int = Query(20, ge=1, le=100),
    db=Depends(get_db),
):
    query = db.query(Ticket)
    if status in {"open", "in_progress", "resolved"}:
        query = query.filter(Ticket.status == status)
    response.headers["X-Total-Count"] = str(query.count())
    query = query.order_by(Ticket.created_at.desc())
    if page is not None:
        query = query.offset((page - 1) * size).limit(size)
    return [_ticket_data(db, t) for t in query.all()]


@router.patch("/operations/support/{ticket_id}")
def reply(ticket_id: UUID, data: Message, staff=Depends(require_staff), db=Depends(get_db)):
    ticket = db.get(Ticket, ticket_id, with_for_update=True)
    if ticket is None:
        raise HTTPException(404, "Không tìm thấy yêu cầu hỗ trợ")
    ticket.reply = data.message
    ticket.status = data.status or "in_progress"
    db.add(TicketMessage(ticket_id=ticket.id, sender_id=staff.id, sender_role=staff.role, message=data.message))
    db.commit()
    db.refresh(ticket)
    return _ticket_data(db, ticket)
