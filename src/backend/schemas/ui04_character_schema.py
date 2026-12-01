from uuid import UUID
from .common import PersonalityType, ResponseSchema, Sex, RequestSchema, Language


class CharacterResponse(ResponseSchema):
    character_id: UUID
    personality_type: PersonalityType
    name: str
    sex: Sex
    description: str | None = None


class GameStartRequest(RequestSchema):
    game_id: UUID
    character_id: UUID
    language: Language = 'ko'
