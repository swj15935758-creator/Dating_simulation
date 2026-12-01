from .common import RequestSchema, ResponseSchema, TurnNumber


class TTSRequest(RequestSchema):
    turn_number: TurnNumber


class STTResponse(ResponseSchema):
    text: str
