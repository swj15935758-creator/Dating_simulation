from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from ..core.dependencies import CurrentUser
from ..schemas.common_score_schema import ScoreRequest, ScoreResponse
from ..services.score_service import predict_raw_score, models_loaded

from ..services.empathy_service import empathy_model_loaded

router = APIRouter(tags=["점수"])


@router.get("/health/score")
def score_health():
    ready = models_loaded() and empathy_model_loaded()
    return JSONResponse(status_code=200 if ready else 503,
                        content={"status": "ok" if ready else "unavailable", "models_loaded": models_loaded(), "empathy_loaded": empathy_model_loaded()})


@router.post("/score", response_model=ScoreResponse)
def score_endpoint(data: ScoreRequest, user_id: CurrentUser):
    try:
        return predict_raw_score(data.personality_type, data.features)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, "점수 모델 실행 실패") from exc
