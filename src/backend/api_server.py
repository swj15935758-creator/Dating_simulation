import logging
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from backend.routers.common_auth_router import current_user
from backend.database.db import Database, DatabaseUnavailable
from backend.routers.common_auth_router import router as auth_router
from backend.routers.common_game_router import router as game_router
from backend.routers.voice import speech_router
from backend.score.score_server import load_models, health_check
from backend.services.empathy_service import load_empathy_model


@asynccontextmanager
async def lifespan(app):
    load_models()
    load_empathy_model()
    yield


app = FastAPI(title='HEARTLINE', lifespan=lifespan)
app.include_router(auth_router)
app.include_router(game_router)
app.include_router(speech_router, dependencies=[Depends(current_user)])


@app.exception_handler(DatabaseUnavailable)
async def database_error(request: Request, exc: DatabaseUnavailable):
    return JSONResponse(status_code=503, content={'detail': 'DB 연결 또는 실행에 실패했습니다.'})


@app.exception_handler(KeyError)
@app.exception_handler(ValueError)
async def data_error(request: Request, exc: Exception):
    return JSONResponse(status_code=400, content={'detail': '요청 또는 처리 데이터가 올바르지 않습니다.'})


@app.exception_handler(RuntimeError)
async def runtime_error(request: Request, exc: RuntimeError):
    logging.getLogger(__name__).warning('서비스 실행 실패: %s', type(exc).__name__)
    return JSONResponse(status_code=503, content={'detail': '서비스 실행에 실패했습니다.'})


@app.get('/health')
def health():
    return {'status': 'ok'}


@app.get('/health/score')
def score_health():
    return health_check()


@app.get('/health/db')
def db_health():
    return {'status': 'ok' if Database().ping() else 'error'}
