from fastapi import APIRouter
from ..core.dependencies import CurrentUser, Service
from ..core.request_key import RequestKey, validate_request_key
from ..schemas.ui04_character_schema import CharacterResponse, GameStartRequest
from ..schemas.common_game_schema import GameResponse

router = APIRouter()


@router.get('/characters', response_model=list[CharacterResponse], tags=['캐릭터'])
def get_characters(user_id: CurrentUser, service: Service):
    return service.get_characters(user_id)


@router.post('/games', response_model=GameResponse, tags=['게임 진행'])
def start_game(data: GameStartRequest, user_id: CurrentUser, service: Service, key: RequestKey):
    validate_request_key(key, str(data.game_id))
    return service.start_game(user_id, data, key)
