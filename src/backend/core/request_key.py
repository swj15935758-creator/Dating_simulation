from typing import Annotated
from fastapi import Header, HTTPException


RequestKey = Annotated[str, Header(alias='Idempotency-Key', min_length=1, max_length=200)]


def validate_request_key(key: str, expected: str) -> None:
    if key != expected:
        raise HTTPException(status_code=422, detail='요청 식별자가 일치하지 않습니다.')
