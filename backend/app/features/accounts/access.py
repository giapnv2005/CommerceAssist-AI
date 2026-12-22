from typing import Annotated

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ...database import get_db
from ...models.user import User
from ...routers.auth import get_current_user

Authenticated = Annotated[User, Depends(get_current_user)]


def require_customer(user: Authenticated):
    if user.role != "customer":
        raise HTTPException(403, "Chỉ khách hàng có thể sử dụng chức năng này")
    return user


def require_staff(user: Authenticated):
    if user.role not in {"staff", "admin"}:
        raise HTTPException(403, "Cần quyền nhân viên")
    return user


async def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    auth_header = request.headers.get("authorization", "")
    if not auth_header.lower().startswith("bearer "):
        return None
    token = auth_header[7:].strip()
    if not token:
        return None
    try:
        return await get_current_user(token=token, db=db)
    except HTTPException:
        return None
