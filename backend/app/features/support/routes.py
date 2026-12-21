from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StringConstraints

from ...database import get_db
from ..accounts.access import require_customer, require_staff
from .models import Ticket

router = APIRouter(tags=["shop support"])


class Message(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=2000)]


@router.get("/support")
def my_tickets(user=Depends(require_customer), db=Depends(get_db)):
    return db.query(Ticket).filter(Ticket.user_id == user.id).order_by(Ticket.created_at.desc()).all()


@router.post("/support", status_code=201)
def create_ticket(data: Message, user=Depends(require_customer), db=Depends(get_db)):
    ticket = Ticket(user_id=user.id, message=data.message)
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/operations/support", dependencies=[Depends(require_staff)])
def staff_tickets(db=Depends(get_db)):
    return db.query(Ticket).order_by(Ticket.created_at.desc()).all()


@router.patch("/operations/support/{ticket_id}", dependencies=[Depends(require_staff)])
def reply(ticket_id: UUID, data: Message, db=Depends(get_db)):
    ticket = db.get(Ticket, ticket_id, with_for_update=True)
    if ticket is None:
        raise HTTPException(404, "Không tìm thấy yêu cầu hỗ trợ")
    ticket.reply = data.message
    db.commit()
    db.refresh(ticket)
    return ticket
