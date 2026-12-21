from typing import Annotated

from fastapi import Depends, HTTPException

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
