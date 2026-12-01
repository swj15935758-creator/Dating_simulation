from uuid import UUID
from .common import RequestSchema, Utterance, TurnNumber


class TurnRequest(RequestSchema):
    user_utterance: Utterance
    expected_turn: TurnNumber
    request_id: UUID
