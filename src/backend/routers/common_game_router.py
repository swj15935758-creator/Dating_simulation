from uuid import UUID
from fastapi import APIRouter
from ..core.dependencies import CurrentUser, Service
from ..schemas.common_game_schema import GameResponse

router = APIRouter(prefix='/games', tags=['게임 진행'])


@router.get('/{game_id}', response_model=GameResponse)
def get_game(game_id: UUID, user_id: CurrentUser, service: Service):
    return service.get_game(user_id, game_id)
