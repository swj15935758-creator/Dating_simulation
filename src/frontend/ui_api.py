"""HTTP adapter; local UI preview only when explicitly enabled."""

import os
import requests
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).resolve().parents[1] / '.env')
load_dotenv(Path(__file__).resolve().parents[2] / '.env')

BASE = os.getenv(
    'HEARTLINE_API_URL',
    'http://127.0.0.1:8000'
).rstrip('/')


class APIError(Exception):
    pass


class Unauthorized(APIError):
    pass


def request(
    method,
    path,
    token=None,
    payload=None,
    files=None,
    data=None,
    key=None,
    audio=False
):

    if os.getenv('UI_PREVIEW_MODE') == '1':
        from ui_preview import preview_request

        return preview_request(
            method,
            path,
            token=token,
            payload=payload,
            files=files,
            data=data,
            key=key,
            audio=audio
        )

    if token and token.startswith('local-preview:'):
        raise Unauthorized(
            '미리보기 세션입니다. 로그아웃 후 실제 계정으로 로그인하세요.'
        )

    headers = {'Authorization': f'Bearer {token}'} if token else {}

    if key:
        headers['Idempotency-Key'] = key

    try:
        r = requests.request(
            method,
            BASE + path,
            headers=headers,
            json=payload,
            files=files,
            data=data,
            timeout=(5, 120),
            allow_redirects=False
        )

    except requests.RequestException as e:
        raise APIError(
            '서버 연결 또는 응답 시간 오류입니다. 같은 요청을 다시 시도해 주세요.'
        ) from e

    if r.status_code == 401:
        raise Unauthorized(
            '로그인 정보를 확인해 주세요.'
        )

    if r.status_code == 409:
        raise APIError(
            '중복 또는 상태 충돌입니다. 서버 상태를 확인해 주세요.'
        )

    # ==========================================
    # 서버 오류 및 음성 인식 상세 오류 처리
    # ==========================================
    if not 200 <= r.status_code < 300:

        try:
            body = r.json()
        except ValueError:
            body = {}

        if isinstance(body, dict):

            error = body.get("error", {})

            # 음성 인식 오류 메시지 처리
            if isinstance(error, dict) and error.get("message"):

                code = error.get("code", "")
                message = error["message"]

                print(f"[API ERROR] {method} {path}")
                print(f"[HTTP STATUS] {r.status_code}")
                print(f"[ERROR CODE] {code}")
                print(f"[ERROR MESSAGE] {message}")

                raise APIError(
                    f"{message} ({code})" if code else message
                )

            # 게임 API 등이 보낸 안내 문구(detail)
            detail = body.get("detail")
            if isinstance(detail, str) and detail:
                raise APIError(detail)

        # 기타 서버 오류
        print(f"[API ERROR] {method} {path}")
        print(f"[HTTP STATUS] {r.status_code}")

        raise APIError(
            f"서버 요청 실패 (HTTP {r.status_code})"
        )

    # ==========================================
    # 음성 응답 처리
    # ==========================================
    if audio:

        if not r.headers.get('Content-Type', '').startswith('audio/'):
            raise APIError('음성 응답 형식 오류')

        return r.content

    if r.status_code == 204:
        return None

    try:
        return r.json()

    except ValueError as e:
        raise APIError(
            '서버 JSON 응답 형식 오류'
        ) from e