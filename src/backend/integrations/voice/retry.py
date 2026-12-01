"""외부 API 공통 재시도. 상한이 있는 지수 백오프만 허용한다(무한 재시도 금지, D09-5)."""
from __future__ import annotations

import time
from typing import Callable, TypeVar

T = TypeVar("T")


class NonRetryable(Exception):
    """인증 실패·할당량 초과처럼 재시도해도 소용없는 오류."""


def call_with_retry(fn: Callable[[], T], max_retries: int = 2, base_delay: float = 0.8,
                    sleep: Callable[[float], None] = time.sleep) -> T:
    last: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return fn()
        except NonRetryable:
            raise
        except Exception as e:  # noqa: BLE001 - 외부 SDK 예외 형태가 제각각
            last = e
            if attempt < max_retries:
                sleep(base_delay * (2 ** attempt))
    assert last is not None
    raise last
