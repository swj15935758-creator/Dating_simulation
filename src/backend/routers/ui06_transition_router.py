from uuid import UUID
from fastapi import APIRouter
from ..core.dependencies import CurrentUser, Service
from ..core.request_key import RequestKey, validate_request_key
from ..schemas.common_game_schema import EpisodeRequest, GameResponse

router = APIRouter(prefix='/games', tags=['게임 진행'])


@router.post('/{game_id}/advance', response_model=GameResponse)
def advance_episode(game_id: UUID, data: EpisodeRequest, user_id: CurrentUser, service: Service, key: RequestKey):
    validate_request_key(key, f'{game_id}:episode:{data.expected_episode}')
    return service.advance_episode(user_id, game_id, data, key)
