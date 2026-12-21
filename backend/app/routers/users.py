from datetime import timedelta
from typing import Annotated
import re

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from ..models.user import User
from ..schemas.users import CreateUserRequest, UserResponse
from ..database.db import get_db
from passlib.context import CryptContext
from ..extensions import limiter
from .auth import require_admin

router = APIRouter(
    prefix="/users",
    tags=["users"]
)

bcrypt_context = CryptContext(schemes=["bcrypt"], 
                              deprecated="auto")

db_dependency = Annotated[Session, Depends(get_db)]

@router.get("", response_model=list[UserResponse], status_code=status.HTTP_200_OK, dependencies=[Depends(require_admin)])
@limiter.limit("30/minute")
async def read_users(request: Request, 
                     db: db_dependency):
    users = db.query(User).all()
    
    return [UserResponse.model_validate(u) for u in users]

@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def create_user(request: Request,
                      db: db_dependency,
                      create_user_request: CreateUserRequest):

    username = create_user_request.username.strip()

    user_model = db.query(User).filter(User.username == username).first()
    if user_model is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already exists")

    create_user_model = User(
        username=username,
        hashed_password=bcrypt_context.hash(create_user_request.password),
        role="customer",
        is_active=True
    )

    db.add(create_user_model)
    db.commit()
    db.refresh(create_user_model)

    return UserResponse.model_validate(create_user_model)

