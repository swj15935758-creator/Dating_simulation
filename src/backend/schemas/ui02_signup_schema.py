from typing import Annotated
from pydantic import Field, SecretStr, StrictBool, StringConstraints, field_validator
from .common import RequestSchema


class SignupRequest(RequestSchema):
    login_id: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r'^[A-Za-z0-9]{4,20}$')]
    password: Annotated[SecretStr, Field(min_length=8, max_length=64)]
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    age: Annotated[int, Field(strict=True, ge=1, le=100)]
    privacy_agreed: StrictBool
    terms_agreed: StrictBool

    @field_validator('password')
    @classmethod
    def validate_password(cls, value):
        if not value.get_secret_value().strip():
            raise ValueError('비밀번호는 공백만으로 구성할 수 없습니다.')
        return value

    @field_validator('privacy_agreed', 'terms_agreed')
    @classmethod
    def validate_agreement(cls, value):
        if not value:
            raise ValueError('필수 약관에 동의해야 합니다.')
        return value
