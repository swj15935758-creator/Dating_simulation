from fastapi import APIRouter
from ..core.dependencies import CurrentUser, Service
from ..schemas.common_game_schema import GameSummaryResponse

router = APIRouter(prefix='/games', tags=['플레이 이력'])


@router.get('', response_model=list[GameSummaryResponse])
def get_games(user_id: CurrentUser, service: Service):
    return service.get_games(user_id)
