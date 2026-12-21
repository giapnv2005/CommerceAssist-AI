from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ...database import get_db
from ...models.user import User
from ...routers.auth import require_admin
from ...schemas.users import UserResponse

router = APIRouter(prefix="/accounts", tags=["shop accounts"])


class RoleUpdate(BaseModel):
    role: Literal["customer", "staff", "admin"]


@router.get("", response_model=list[UserResponse], dependencies=[Depends(require_admin)])
def list_accounts(db: Session = Depends(get_db)):
    return db.query(User).order_by(User.username).all()


@router.patch("/{user_id}", response_model=UserResponse)
def update_role(user_id: UUID, data: RoleUpdate, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if user_id == admin.id:
        raise HTTPException(409, "Không thể tự thay đổi quyền")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Không tìm thấy tài khoản")
    user.role = data.role
    db.commit()
    return user
