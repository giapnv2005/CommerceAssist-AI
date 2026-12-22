from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, field_validator, model_validator
import re


class CreateUserRequest(BaseModel):
    username: str
    password: str
    confirm_password: str

    model_config = {
        "json_schema_extra": {
            "example": {
                "username": "username",
                "password": "password",
                "confirm_password": "password"
            }
        }
    }

    @field_validator("username")
    @classmethod
    def username_valid(cls, v: str) -> str:
        if v is None:
            raise ValueError("This field is required.")
        username = v.strip()
        if username == "":
            raise ValueError("This field is required.")
        if not re.match(r"^[a-zA-Z0-9_]{3,20}$", username):
            raise ValueError("Username must be 3–20 chars: letters, numbers, or _.")
        return username

    @field_validator("password")
    @classmethod
    def password_valid(cls, v: str) -> str:
        if v is None or v == "":
            raise ValueError("This field is required.")
        if len(v) < 8:
            raise ValueError("Password must be ≥ 8 characters.")
        return v

    @model_validator(mode="after")
    def check_confirm(self) -> "CreateUserRequest":
        if self.password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        return self


class UserResponse(BaseModel):
    id: UUID
    username: str
    email: Optional[str] = None
    is_active: bool
    role: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}