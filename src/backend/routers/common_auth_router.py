import os
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from secrets import token_urlsafe
from threading import Lock
from time import monotonic
from backend.database.db import Database


router = APIRouter(prefix='/auth')
db = Database()


bearer = HTTPBearer(auto_error=False)
tokens = {}
token_lock = Lock()
TOKEN_TTL = 8 * 60 * 60


def issue_token(user_id):
    token = token_urlsafe(32)
    now = monotonic()
    with token_lock:
        expired = [key for key, value in tokens.items() if value[1] <= now]
        for key in expired:
            tokens.pop(key, None)
        tokens[token] = (user_id, now + TOKEN_TTL)
    return token


def current_user(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
    if credentials is None:
        raise HTTPException(401, '로그인이 필요합니다.')
    with token_lock:
        entry = tokens.get(credentials.credentials)
        if entry and entry[1] > monotonic():
            return entry[0]
        tokens.pop(credentials.credentials, None)
    raise HTTPException(401, '로그인 세션이 만료되었습니다.')


def revoke_token(token):
    with token_lock:
        tokens.pop(token, None)


def check_development_mode():
    if os.getenv('HEARTLINE_ALLOW_PLAINTEXT_PASSWORDS') != '1':
        raise HTTPException(503, '개발용 로그인 설정이 필요합니다.')


@router.post('/signup', status_code=201)
def signup(data: dict):
    check_development_mode()
    if not data.get('privacy_agreed') or not data.get('terms_agreed'):
        raise HTTPException(400, '약관 동의가 필요합니다.')
    with db.transaction() as connection:
        user = db.insert_user(
            connection, data['login_id'].strip(), data['password'],
            data['name'].strip(), data['age']
        )
        if user is None:
            raise HTTPException(409, '이미 등록된 아이디입니다.')
    return user


@router.post('/login')
def login(data: dict):
    check_development_mode()
    with db.transaction() as connection:
        user = db.login_user(connection, data['login_id'].strip(), data['password'])
    if user is None:
        raise HTTPException(401, '아이디 또는 비밀번호가 올바르지 않습니다.')
    return {'user': user, 'access_token': issue_token(user['user_id']), 'token_type': 'bearer'}


@router.post('/logout')
def logout(credentials=Depends(bearer), user_id=Depends(current_user)):
    revoke_token(credentials.credentials)
    return {'ok': True}
