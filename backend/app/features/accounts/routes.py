from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...database import get_db
from ...models.refresh_token import RefreshToken
from ...models.user import User
from ...routers.auth import get_current_user, require_admin
from ...schemas.users import UserResponse
from ..backoffice.service import record_audit
from .access import require_customer
from .models import UserAddress

router = APIRouter(tags=["shop accounts"])


class AccountUpdate(BaseModel):
    role: Literal["customer", "staff", "admin"] | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_any_change(self):
        if self.role is None and self.is_active is None:
            raise ValueError("Cần cung cấp role hoặc is_active")
        return self


class ProfileUpdate(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)] | None = None


class AddressInput(BaseModel):
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] = "Nhà riêng"
    recipient: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    phone: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9]{9,15}$")]
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=500)]
    is_default: bool = False


def address_data(item: UserAddress):
    return {
        "id": item.id,
        "label": item.label,
        "recipient": item.recipient,
        "phone": item.phone,
        "address": item.address,
        "is_default": item.is_default,
        "created_at": item.created_at,
    }


@router.get("/accounts", response_model=list[UserResponse], dependencies=[Depends(require_admin)])
def list_accounts(
    response: Response,
    q: str = Query("", max_length=80),
    page: int | None = Query(None, ge=1),
    size: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(User)
    if q.strip():
        query = query.filter(User.username.ilike(f"%{q.strip()}%"))
    response.headers["X-Total-Count"] = str(query.count())
    query = query.order_by(User.username)
    if page is not None:
        query = query.offset((page - 1) * size).limit(size)
    return query.all()


@router.patch("/accounts/{user_id}", response_model=UserResponse)
def update_account(
    user_id: UUID,
    data: AccountUpdate,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if user_id == admin.id:
        raise HTTPException(409, "Không thể tự thay đổi quyền hoặc trạng thái của chính mình")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Không tìm thấy tài khoản")
    if data.role is not None:
        user.role = data.role
    if data.is_active is not None:
        user.is_active = data.is_active
        if not data.is_active:
            db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({"revoked": True})
    record_audit(db, admin, "account.update", "user", user.id, {"role": user.role, "is_active": user.is_active})
    db.commit()
    db.refresh(user)
    return user


@router.get("/profile", response_model=UserResponse)
def get_profile(user: User = Depends(get_current_user)):
    return user


@router.patch("/profile", response_model=UserResponse)
def update_profile(data: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.email = data.email.lower() if data.email else None
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email này đã được sử dụng bởi tài khoản khác")
    db.refresh(user)
    return user


@router.get("/addresses")
def list_addresses(user: User = Depends(require_customer), db: Session = Depends(get_db)):
    items = (
        db.query(UserAddress)
        .filter(UserAddress.user_id == user.id)
        .order_by(UserAddress.is_default.desc(), UserAddress.created_at.desc())
        .all()
    )
    return [address_data(item) for item in items]


@router.post("/addresses", status_code=201)
def create_address(data: AddressInput, user: User = Depends(require_customer), db: Session = Depends(get_db)):
    count = db.query(UserAddress).filter(UserAddress.user_id == user.id).count()
    if count >= 10:
        raise HTTPException(422, "Tối đa 10 địa chỉ giao hàng")
    make_default = data.is_default or count == 0
    if make_default:
        db.query(UserAddress).filter(UserAddress.user_id == user.id).update({"is_default": False})
    item = UserAddress(
        user_id=user.id,
        label=data.label,
        recipient=data.recipient,
        phone=data.phone,
        address=data.address,
        is_default=make_default,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return address_data(item)


@router.patch("/addresses/{address_id}/default")
def set_default_address(address_id: UUID, user: User = Depends(require_customer), db: Session = Depends(get_db)):
    item = db.query(UserAddress).filter(UserAddress.id == address_id, UserAddress.user_id == user.id).first()
    if item is None:
        raise HTTPException(404, "Không tìm thấy địa chỉ")
    db.query(UserAddress).filter(UserAddress.user_id == user.id).update({"is_default": False})
    item.is_default = True
    db.commit()
    db.refresh(item)
    return address_data(item)


@router.delete("/addresses/{address_id}", status_code=204)
def delete_address(address_id: UUID, user: User = Depends(require_customer), db: Session = Depends(get_db)):
    item = db.query(UserAddress).filter(UserAddress.id == address_id, UserAddress.user_id == user.id).first()
    if item is None:
        raise HTTPException(404, "Không tìm thấy địa chỉ")
    db.delete(item)
    db.commit()
