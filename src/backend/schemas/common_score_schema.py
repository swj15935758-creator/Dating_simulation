from pydantic import BaseModel
from typing import Literal


class ScoreRequest(BaseModel):
    personality_type: Literal["A", "B"]
    features: dict[str, float]


class ScoreResponse(BaseModel):
    personality_type: Literal["A", "B"]
    affection_change: float
    trust_change: float
