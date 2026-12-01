from fastapi import APIRouter, status
from ..core.dependencies import Service
from ..schemas.ui02_signup_schema import SignupRequest
from ..schemas.common_auth_schema import UserResponse

router = APIRouter(prefix='/auth', tags=['인증'])


@router.post('/signup', response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def signup(data: SignupRequest, service: Service):
    return service.signup(data)
