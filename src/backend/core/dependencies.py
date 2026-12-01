from typing import Annotated, Any, Protocol
from uuid import UUID
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from ..schemas.common_auth_schema import LoginRequest
from ..schemas.ui02_signup_schema import SignupRequest
from ..schemas.ui04_character_schema import GameStartRequest
from ..schemas.ui05_game_schema import TurnRequest
from ..schemas.common_game_schema import EpisodeRequest


class APIService(Protocol):
    # 실제 Service 구현 시 이 함수 계약에 맞춰 연결한다.
    def signup(self, data: SignupRequest) -> dict: ...
    def login(self, data: LoginRequest) -> dict: ...
    def authenticate(self, token: str) -> UUID | None: ...
    def logout(self, user_id: UUID, token: str) -> None: ...
    def get_characters(self, user_id: UUID) -> list[dict]: ...
    def start_game(self, user_id: UUID, data: GameStartRequest, key: str) -> dict: ...
    def get_games(self, user_id: UUID) -> list[dict]: ...
    def get_game(self, user_id: UUID, game_id: UUID) -> dict: ...
    def get_turns(self, user_id: UUID, game_id: UUID) -> list[dict]: ...
    def process_turn(self, user_id: UUID, game_id: UUID, data: TurnRequest, key: str) -> dict: ...
    def generate_opening(self, user_id: UUID, game_id: UUID, data: EpisodeRequest, key: str) -> dict: ...
    def advance_episode(self, user_id: UUID, game_id: UUID, data: EpisodeRequest, key: str) -> dict: ...
    def analyze_game(self, user_id: UUID, game_id: UUID, key: str) -> dict: ...
    def transcribe_audio(self, user_id: UUID, audio: bytes, language: str) -> dict: ...
    def generate_speech(self, user_id: UUID, game_id: UUID, turn_number: int) -> bytes: ...
    def generate_opening_speech(self, user_id: UUID, game_id: UUID, episode: int) -> bytes: ...


def get_service(request: Request) -> APIService:
    service = request.app.state.service
    if service is None:
        raise HTTPException(status_code=501, detail='아직 Service가 연결되지 않았습니다.')
    return service


Service = Annotated[Any, Depends(get_service)]
security = HTTPBearer(auto_error=False)


def get_token(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)]) -> str:
    if credentials is None or credentials.scheme.lower() != 'bearer' or not credentials.credentials.strip():
        raise HTTPException(status_code=401, detail='로그인이 필요합니다.', headers={'WWW-Authenticate': 'Bearer'})
    return credentials.credentials


Token = Annotated[str, Depends(get_token)]


def get_current_user(token: Token, service: Service) -> UUID:
    user_id = service.authenticate(token)
    if user_id is None:
        raise HTTPException(status_code=401, detail='유효하지 않은 인증 토큰입니다.', headers={'WWW-Authenticate': 'Bearer'})
    return user_id


CurrentUser = Annotated[UUID, Depends(get_current_user)]
