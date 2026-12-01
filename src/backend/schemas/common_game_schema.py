from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID
from pydantic import Field, field_validator
from .common import (RequestSchema, ResponseSchema, Language, PersonalityType,
                     Sex, Score, TurnNumber, EpisodeNumber, Utterance)


class EpisodeRequest(RequestSchema):
    expected_episode: EpisodeNumber


class TurnResponse(ResponseSchema):
    turn_number: TurnNumber
    user_utterance: Utterance
    ai_response: Annotated[str, Field(min_length=1, max_length=300)]
    current_affection: Score
    current_trust: Score


class GameSummaryResponse(ResponseSchema):
    game_id: UUID
    character_id: UUID
    character_name: str
    personality_type: PersonalityType
    sex: Sex
    current_episode: EpisodeNumber
    current_turn: Annotated[int, Field(strict=True, ge=0, le=15)]
    affection: Score
    trust: Score
    status: Literal['playing', 'completed']
    ending_type: Literal['연인 엔딩', '썸 엔딩', '친구 엔딩', '남남 엔딩'] | None = None
    started_at: datetime
    completed_at: datetime | None = None
    user_type: str | None = None

    @field_validator('ending_type', mode='before')
    @classmethod
    def map_ending(cls, value):
        labels = {
            'lover': '연인 엔딩',
            'flirting': '썸 엔딩',
            'friend': '친구 엔딩',
            'stranger': '남남 엔딩',
        }
        return labels.get(value, value) if isinstance(value, str) else value


class GameResponse(GameSummaryResponse):
    language: Language
    episode_name: str
    scene_description: str
    opening_dialogue: str | None = None
    next_scene_description: str
    turns: list[TurnResponse]
