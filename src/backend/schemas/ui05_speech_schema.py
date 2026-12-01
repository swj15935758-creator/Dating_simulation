from pydantic import model_validator
from .common import RequestSchema, ResponseSchema, TurnNumber, EpisodeNumber


class TTSRequest(RequestSchema):
    turn_number: TurnNumber | None = None
    opening_episode: EpisodeNumber | None = None

    @model_validator(mode="after")
    def exactly_one_target(self):
        if (self.turn_number is None) == (self.opening_episode is None):
            raise ValueError("turn_number 또는 opening_episode 중 하나만 지정하세요.")
        return self


class STTResponse(ResponseSchema):
    text: str
