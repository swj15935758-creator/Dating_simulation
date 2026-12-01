from pydantic import BaseModel, StrictFloat, StrictInt
from typing import Literal


class ScoreRequest(BaseModel):
    personality_type: Literal["A", "B"]
    features: dict[str, StrictFloat | StrictInt]


class ScoreResponse(BaseModel):
    personality_type: Literal["A", "B"]
    affection_change: float
    trust_change: float
