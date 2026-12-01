"""음성·미디어 오류 코드. 코드·사용자 안내 문구·재시도 가능 여부·점수 반영 여부를 한 곳에서 관리한다.
UI(정유아)와 라우터(신의진)는 code만 보고 분기한다. 오류는 절대 턴/점수에 반영하지 않는다(EP-004, VOICE-002)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ErrorSpec:
    code: str
    user_message: str
    retryable: bool
    fallback: str  # 대체 동작


ERRORS: dict[str, ErrorSpec] = {e.code: e for e in [
    ErrorSpec("V001_EMPTY_AUDIO", "녹음된 소리가 없어요. 다시 녹음하거나 텍스트로 입력해 주세요.", True, "재녹음 또는 텍스트 입력"),
    ErrorSpec("V002_TOO_SHORT", "말이 너무 짧아요. 조금 더 길게 말해 주세요.", True, "재녹음"),
    ErrorSpec("V003_TOO_LONG", "30초 안으로 말해 주세요.", True, "재녹음"),
    ErrorSpec("V004_SILENCE", "목소리가 잘 들리지 않아요. 마이크 가까이에서 다시 말해 주세요.", True, "재녹음 또는 텍스트 입력"),
    ErrorSpec("V005_BAD_FORMAT", "지원하지 않는 음성 형식이에요.", False, "텍스트 입력"),
    ErrorSpec("V006_STT_LOW_CONFIDENCE", "잘 알아듣지 못했어요. 인식된 문장을 확인하고 고쳐 주세요.", True, "STT 결과 수정 화면"),
    ErrorSpec("V007_STT_HALLUCINATION", "주변 소음만 인식됐어요. 다시 말해 주세요.", True, "재녹음"),
    ErrorSpec("V008_STT_API_FAIL", "음성 인식 서버가 응답하지 않아요. 텍스트로 입력해 주세요.", True, "텍스트 입력"),
    ErrorSpec("V009_LANG_UNSUPPORTED", "지원 언어는 한국어·영어예요. 한국어로 진행합니다.", False, "ko로 대체"),
    ErrorSpec("V010_UTTERANCE_TOO_LONG", "발화가 너무 길어요. 200자 이내로 줄여 주세요.", True, "수정 요청"),
    ErrorSpec("T001_TTS_API_FAIL", "", True, "텍스트 대사만 표시"),
    ErrorSpec("T002_TTS_EMPTY_TEXT", "", False, "TTS 생략"),
    ErrorSpec("M001_MEDIA_MISSING", "", False, "기본 이미지/레이어 생략"),
    ErrorSpec("P001_PERSO_AUTH", "", False, "기존 ko 미디어 사용"),
    ErrorSpec("P002_PERSO_QUOTA", "", False, "기존 ko 미디어 사용"),
    ErrorSpec("P003_PERSO_FAILED", "", True, "기존 ko 미디어 사용"),
    ErrorSpec("P004_PERSO_TIMEOUT", "", True, "기존 ko 미디어 사용, 중복 요청 금지"),
    ErrorSpec("A001_SCHEMA_INVALID", "", True, "1회 재분석 후 점수 계산 중단"),
    ErrorSpec("A002_RULE_VIOLATION", "", False, "위반 필드 보정(감점→0)"),
    ErrorSpec("A003_FORBIDDEN_OUTPUT", "", True, "NPC 응답 재생성, 실패 시 안전 템플릿"),
]}


class VoiceMediaError(Exception):
    def __init__(self, code: str, detail: str = ""):
        self.code = code
        self.spec = ERRORS[code]
        self.detail = detail
        super().__init__(f"{code}: {detail}")

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "message": self.spec.user_message,
            "retryable": self.spec.retryable,
            "fallback": self.spec.fallback,
            "count_turn": False,
            "apply_score": False,
        }
