from fastapi import APIRouter, Response, status
from ..core.dependencies import CurrentUser, Service, Token
from ..schemas.common_auth_schema import LoginRequest, LoginResponse

router = APIRouter(prefix='/auth', tags=['인증'])


@router.post('/login', response_model=LoginResponse)
def login(data: LoginRequest, service: Service):
    return service.login(data)


@router.post('/logout', status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def logout(user_id: CurrentUser, token: Token, service: Service):
    service.logout(user_id, token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
