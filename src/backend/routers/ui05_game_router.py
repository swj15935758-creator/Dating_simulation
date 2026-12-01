from uuid import UUID
from fastapi import APIRouter
from ..core.dependencies import CurrentUser, Service
from ..core.request_key import RequestKey, validate_request_key
from ..schemas.ui05_game_schema import TurnRequest
from ..schemas.common_game_schema import EpisodeRequest, GameResponse

router = APIRouter(prefix='/games', tags=['게임 진행'])


@router.post('/{game_id}/turns', response_model=GameResponse)
def process_turn(game_id: UUID, data: TurnRequest, user_id: CurrentUser, service: Service, key: RequestKey):
    validate_request_key(key, str(data.request_id))
    return service.process_turn(user_id, game_id, data, key)


@router.post('/{game_id}/opening', response_model=GameResponse)
def generate_opening(game_id: UUID, data: EpisodeRequest, user_id: CurrentUser, service: Service, key: RequestKey):
    validate_request_key(key, f'{game_id}:opening:{data.expected_episode}')
    return service.generate_opening(user_id, game_id, data, key)
