from datetime import datetime
from typing import Annotated
from uuid import UUID
from pydantic import Field, SecretStr, StringConstraints
from .common import RequestSchema, ResponseSchema


class LoginRequest(RequestSchema):
    login_id: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=64)]


class UserResponse(ResponseSchema):
    user_id: UUID
    login_id: str
    name: str
    age: int | None = None
    created_at: datetime | None = None


class LoginResponse(ResponseSchema):
    user: UserResponse
    access_token: Annotated[str, Field(min_length=1)]
