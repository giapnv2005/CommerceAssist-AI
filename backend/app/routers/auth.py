from datetime import datetime, timedelta, timezone
import hashlib
import os
import secrets
from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from ..database import get_db
from ..models.user import User
from ..models.refresh_token import RefreshToken
from ..schemas.users import CreateUserRequest, UserResponse
from passlib.context import CryptContext
from starlette import status
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer
from jose import jwt, JWTError
from ..extensions import limiter

router = APIRouter(prefix="/auth", tags=["auth"])

SECRET_KEY = os.getenv("SECRET_KEY", "")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY environment variable must be set")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
REFRESH_EXPIRE_DAYS = int(os.getenv("REFRESH_EXPIRE_DAYS", "30"))

env_cookie_secure = os.getenv("COOKIE_SECURE", None)
if env_cookie_secure is None:
    is_production = os.getenv("ENV", "development").lower() == "production"
    COOKIE_SECURE = is_production
else:
    COOKIE_SECURE = env_cookie_secure.lower() in ("1", "true", "yes")

COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax")

bcrypt_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_bearer = OAuth2PasswordBearer(tokenUrl="/auth/token")


class Token(BaseModel):
    access_token: str
    token_type: str


class TokenWithUser(Token):
    user: Optional[UserResponse] = None


db_dependency = Annotated[Session, Depends(get_db)]


def authenticate_user(username: str, password: str, db: Session):
    user = db.query(User).filter(User.username == username).first()
    if not user or not user.is_active:
        return False
    if not bcrypt_context.verify(password, user.hashed_password):
        return False
    return user


def create_access_token(username: str, user_id: str, role: str, expires_delta: timedelta):
    encode = {"sub": username, "id": str(user_id), "role": role}
    expires = datetime.now(timezone.utc) + expires_delta
    encode.update({"exp": expires})
    return jwt.encode(encode, SECRET_KEY, algorithm=ALGORITHM)


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def issue_refresh_token(user: User, db: Session, response: Response) -> None:
    raw_token = secrets.token_urlsafe(64)
    token_hash = _hash_token(raw_token)
    expires_at = datetime.now(timezone.utc) + timedelta(days=REFRESH_EXPIRE_DAYS)

    db_token = RefreshToken(
        token_hash=token_hash,
        user_id=user.id,
        expires_at=expires_at,
        revoked=False,
    )
    db.add(db_token)
    db.commit()

    response.set_cookie(
        key="refresh_token",
        value=raw_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite=COOKIE_SAMESITE,
        path="/",
        max_age=REFRESH_EXPIRE_DAYS * 24 * 3600,
    )


async def get_current_user(token: Annotated[str, Depends(oauth2_bearer)], db: db_dependency):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        user_id = payload.get("id")
        if username is None or user_id is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")

        user = db.query(User).filter(User.username == username).first()
        if user is None or not user.is_active or str(user.id) != user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
        return user
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")

def require_admin(user: Annotated[User, Depends(get_current_user)]):
    if not getattr(user, "role", None) == "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admins only")
    return user


@router.post("/register", response_model=Token)
@limiter.limit("10/minute")
async def register(request: Request, create_user_request: CreateUserRequest, db: db_dependency, response: Response):
    existing = db.query(User).filter(User.username == create_user_request.username).first()
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already exists")

    user_model = User(
        username=create_user_request.username,
        hashed_password=bcrypt_context.hash(create_user_request.password),
        is_active=True,
    )
    db.add(user_model)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already exists")
    db.refresh(user_model)

    access = create_access_token(user_model.username, user_model.id, user_model.role, timedelta(minutes=20))
    issue_refresh_token(user_model, db, response)
    return {"access_token": access, "token_type": "bearer"}


@router.post("/token", response_model=Token)
@limiter.limit("10/minute")
async def login_for_access_token(request: Request, form_data: Annotated[OAuth2PasswordRequestForm, Depends()], db: db_dependency, response: Response):
    user = authenticate_user(form_data.username, form_data.password, db)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")

    access = create_access_token(user.username, user.id, user.role, timedelta(minutes=20))
    issue_refresh_token(user, db, response)
    return {"access_token": access, "token_type": "bearer"}


@router.post("/refresh", response_model=TokenWithUser)
@limiter.limit("100/minute")
async def refresh_token(request: Request, db: db_dependency, response: Response):
    raw_token = request.cookies.get("refresh_token")
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token")

    token_hash = _hash_token(raw_token)
    db_token = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
    if db_token is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    if db_token.revoked:
        try:
            if db_token.user_id:
                db.query(RefreshToken).filter(RefreshToken.user_id == db_token.user_id).update({"revoked": True})
                db.commit()
        except Exception:
            db.rollback()
        response.delete_cookie("refresh_token")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")

    if db_token.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Expired refresh token")

    user = db.query(User).filter(User.id == db_token.user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")

    db_token.revoked = True
    db.commit()

    new_access = create_access_token(user.username, user.id, user.role, timedelta(minutes=20))
    issue_refresh_token(user, db, response)
    return {"access_token": new_access, "token_type": "bearer", "user": user}


@router.post("/logout")
@limiter.limit("10/minute")
async def logout(request: Request, db: db_dependency, response: Response):
    raw_token = request.cookies.get("refresh_token")
    if raw_token:
        token_hash = _hash_token(raw_token)
        db_token = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash).first()
        if db_token:
            db_token.revoked = True
            db.commit()

    response.delete_cookie("refresh_token")
    return {"msg": "logged out"}


@router.get("/me", response_model=UserResponse)
@limiter.limit("30/minute")
async def read_current_user(request: Request, current_user: Annotated[User, Depends(get_current_user)]):
    return current_user


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str


@router.post("/change-password")
@limiter.limit("10/minute")
async def change_password(
    request: Request,
    payload: ChangePasswordRequest,
    response: Response,
    current_user: Annotated[User, Depends(get_current_user)],
    db: db_dependency,
):
    if len(payload.new_password) < 8:
        raise HTTPException(status_code=422, detail="Mật khẩu mới phải có ít nhất 8 ký tự")
    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=422, detail="Mật khẩu xác nhận không khớp")
    if not bcrypt_context.verify(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Mật khẩu hiện tại không đúng")
    current_user.hashed_password = bcrypt_context.hash(payload.new_password)
    db.query(RefreshToken).filter(RefreshToken.user_id == current_user.id).update({"revoked": True})
    db.commit()
    issue_refresh_token(current_user, db, response)
    return {"msg": "Đã đổi mật khẩu thành công"}
