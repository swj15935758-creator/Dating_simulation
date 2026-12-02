"""HEARTLINE unified API: run from repository root with --app-dir src."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, Request
from fastapi.responses import JSONResponse
from backend.database.db import Database, DatabaseUnavailable
from backend.routers.game import router as game_router, current_user
from backend.routers.voice import router as voice_router, speech_router
from backend.score import score_server
from backend.services.empathy_service import load_empathy_model

@asynccontextmanager
async def lifespan(app):
    score_server.load_models()
    load_empathy_model()
    yield

app=FastAPI(title='HEARTLINE', lifespan=lifespan)
app.include_router(game_router)
app.include_router(speech_router, dependencies=[Depends(current_user)])
# Expose only game media routes; arbitrary local file dubbing is not exposed publicly.
from fastapi import APIRouter
media=APIRouter()
media.routes.extend(r for r in voice_router.routes if not r.path.startswith('/perso/'))
app.include_router(media, dependencies=[Depends(current_user)])

@app.exception_handler(DatabaseUnavailable)
async def db_error(request,exc):
    return JSONResponse(status_code=503,content={'detail':'DB 연결 또는 실행 오류'})

@app.exception_handler(Exception)
async def unexpected(request,exc):
    logging.getLogger(__name__).error('Request failed: %s',type(exc).__name__)
    return JSONResponse(status_code=500,content={'detail':'서버 처리 오류'})

@app.get('/health')
def health():
    try: db_ok=Database().ping()
    except DatabaseUnavailable: db_ok=False
    models=score_server.health_check()
    return {'status':'ok' if db_ok and models['models_loaded'] else 'degraded','database':db_ok,**{k:v for k,v in models.items() if k!='status'}}
