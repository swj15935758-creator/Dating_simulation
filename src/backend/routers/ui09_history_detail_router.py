from uuid import UUID
from fastapi import APIRouter
from ..core.dependencies import CurrentUser, Service
from ..core.request_key import RequestKey, validate_request_key
from ..schemas.common_game_schema import TurnResponse, GameResponse

router = APIRouter(prefix='/games', tags=['플레이 이력'])


@router.get('/{game_id}/turns', response_model=list[TurnResponse])
def get_turns(game_id: UUID, user_id: CurrentUser, service: Service):
    return service.get_turns(user_id, game_id)


@router.post('/{game_id}/analysis', response_model=GameResponse)
def analyze_game(game_id: UUID, user_id: CurrentUser, service: Service, key: RequestKey):
    validate_request_key(key, f'{game_id}:analysis')
    return service.analyze_game(user_id, game_id, key)
