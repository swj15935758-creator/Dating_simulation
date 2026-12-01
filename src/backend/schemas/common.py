from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class RequestSchema(BaseModel):
    model_config = ConfigDict(extra='forbid')


class ResponseSchema(BaseModel):
    model_config = ConfigDict(extra='ignore', from_attributes=True)


Language = Literal['ko', 'en']
PersonalityType = Literal['A', 'B']
Sex = Literal['male', 'female']
Score = Annotated[int, Field(strict=True, ge=0, le=100)]
TurnNumber = Annotated[int, Field(strict=True, ge=1, le=15)]
EpisodeNumber = Annotated[int, Field(strict=True, ge=1, le=3)]
Utterance = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
