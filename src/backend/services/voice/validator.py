"""AI-003 분석 결과 검증 + D07-5 LLM 응답(언어·금지 표현) 검증.

1) 형식: JSON Schema(필수 필드·허용 태그·범위). 실패 → 재분석 1회 → 그래도 실패면 점수 계산 중단.
2) 의미 규칙: 주체·부정·시제·확실성에 따른 '부당 감점' 차단(감점 → 0으로 보정, 근거 기록).
3) NPC 출력: AI 정체 노출·내부값 노출·연락처·언어 불일치·다른 성별 variant 이름 혼입 차단.
스키마 필드는 박세정(AI·대화·점수) 분석 JSON 확정본과 동기화할 것."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field

from jsonschema import Draft202012Validator

from backend.services.voice.characters import load_characters, variants

TAXONOMY = {k: v for k, v in load_characters()["preference_keyword_taxonomy"].items() if not k.startswith("_")}

INTENTS = ["greeting", "preference_share", "question", "empathy", "agreement", "disagreement", "promise",
           "recall", "movie_review", "confession", "refusal", "small_talk", "off_topic"]

ANALYSIS_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "additionalProperties": False,
    "required": ["intent", "subject", "negation", "tense", "certainty", "is_question",
                 "preference_keywords", "affinity_delta", "trust_delta", "reason"],
    "properties": {
        "intent": {"enum": INTENTS},
        "subject": {"enum": ["self", "npc", "third_party", "unknown"]},
        "negation": {"type": "boolean"},
        "tense": {"enum": ["past", "present", "future"]},
        "certainty": {"type": "number", "minimum": 0, "maximum": 1},
        "is_question": {"type": "boolean"},
        "preference_keywords": {
            "type": "array", "maxItems": 5,
            "items": {
                "type": "object", "additionalProperties": False,
                "required": ["category", "value", "polarity", "confidence"],
                "properties": {
                    "category": {"enum": list(TAXONOMY)},
                    "value": {"type": "string", "minLength": 1, "maxLength": 30},
                    "polarity": {"enum": ["like", "dislike"]},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
            },
        },
        "matched_npc_likes": {"type": "array", "items": {"type": "string"}},
        "matched_npc_dislikes": {"type": "array", "items": {"type": "string"}},
        "affinity_delta": {"type": "integer", "minimum": -10, "maximum": 10},
        "trust_delta": {"type": "integer", "minimum": -10, "maximum": 10},
        "reason": {"type": "string", "minLength": 1, "maxLength": 200},
        "ending_choice": {"enum": ["A_continue", "B_stop", "C_friend", None]},
    },
}
_validator = Draft202012Validator(ANALYSIS_SCHEMA)


@dataclass
class ValidationResult:
    valid: bool
    data: dict | None
    errors: list[str] = field(default_factory=list)
    corrections: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    is_key: bool = False                 # True → key_dialogues 테이블에도 저장
    key_reasons: list[str] = field(default_factory=list)

    @property
    def can_score(self) -> bool:
        return self.valid and self.data is not None


def parse_llm_json(raw: str | dict) -> dict:
    if isinstance(raw, dict):
        return raw
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, flags=re.S)
    text = m.group(1) if m else raw[raw.find("{"): raw.rfind("}") + 1]
    return json.loads(text)


def validate_analysis(raw: str | dict, episode: str, turn: int) -> ValidationResult:
    try:
        data = parse_llm_json(raw)
    except (ValueError, json.JSONDecodeError) as e:
        return ValidationResult(False, None, [f"A001_SCHEMA_INVALID: JSON 파싱 실패 ({e})"])

    errs = [f"A001_SCHEMA_INVALID: {'/'.join(map(str, er.path)) or '(root)'} {er.message}"
            for er in _validator.iter_errors(data)]
    if errs:
        return ValidationResult(False, None, errs)

    data = dict(data)
    fixes, warns = [], []

    def zero_negative(reason: str):
        for k in ("affinity_delta", "trust_delta"):
            if data[k] < 0:
                fixes.append(f"A002 {k} {data[k]}→0 ({reason})")
                data[k] = 0

    if data["subject"] in ("third_party", "unknown"):
        zero_negative("제3자/주체 불명 발화는 사용자 감점 금지")
    if data["certainty"] < 0.5:
        zero_negative("확실성 낮음")
    if data["is_question"] and not data["preference_keywords"]:
        zero_negative("질문만으로 감점 금지")
    if data["negation"] and data.get("matched_npc_dislikes"):
        zero_negative("비선호를 '부정'한 발화(예: 담배 안 펴요)")
    if data["tense"] == "past" and data.get("matched_npc_dislikes"):
        warns.append("과거형 비선호 언급: 현재 습관 여부 확인 필요(감점 시 근거 필수)")

    is_final = episode == "EP3" and turn == 5
    if data.get("ending_choice") and not is_final:
        fixes.append(f"A002 ending_choice {data['ending_choice']}→None (EP3 5턴에서만 허용)")
        data["ending_choice"] = None
    if is_final and not data.get("ending_choice"):
        warns.append("EP3 5턴인데 ending_choice 없음 → UI에서 A/B/C 선택 버튼으로 확정")

    kept = []
    for kw in data["preference_keywords"]:
        if kw["value"] not in TAXONOMY[kw["category"]]:
            warns.append(f"택소노미 밖 키워드: {kw['category']}={kw['value']} (저장 보류)")
        elif kw["confidence"] < 0.6:
            warns.append(f"신뢰도 낮은 키워드: {kw['value']} (저장 보류)")
        else:
            kept.append(kw)
    data["preference_keywords"] = kept
    is_key, reasons = classify_key(data, episode, turn)
    return ValidationResult(True, data, [], fixes, warns, is_key, reasons)


# ---------------- 주요대화 분류 (DB key_dialogues 저장 대상) ----------------
def classify_key(data: dict, episode: str, turn: int) -> tuple[bool, list[str]]:
    """보정 '후' 값으로 판정. 주요대화 = 호감도·신뢰도 산출 근거가 되는 턴.
    - score_change: 호감도 또는 신뢰도 변화 ≠ 0
    - preference  : 저장 확정된 선호/비선호 키워드 존재(EP2 기억 검증·EP3 회상의 원천)
    - ending      : EP3 5턴 엔딩 선택
    아래는 단독으로는 주요대화가 아니고 사유 라벨로만 붙는다: empathy, recall, promise"""
    reasons = []
    if data["affinity_delta"] or data["trust_delta"]:
        reasons.append("score_change")
    if data["preference_keywords"]:
        reasons.append("preference")
    if data.get("ending_choice") and episode == "EP3" and turn == 5:
        reasons.append("ending")
    is_key = bool(reasons)
    if is_key and data["intent"] in ("empathy", "recall", "promise"):
        reasons.append(data["intent"])
    return is_key, reasons


def analyze_with_retry(call_llm, episode: str, turn: int, max_attempts: int = 2) -> ValidationResult:
    """call_llm(feedback:str|None)->raw. 스키마 실패 시 오류 내용을 피드백으로 1회 재요청."""
    feedback, res = None, None
    for _ in range(max_attempts):
        res = validate_analysis(call_llm(feedback), episode, turn)
        if res.valid:
            return res
        feedback = "이전 출력이 스키마를 위반했습니다: " + "; ".join(res.errors[:5]) + " JSON만 다시 출력하세요."
    return res  # can_score=False → 점수 계산 중단, 턴 미반영


# ---------------- NPC 응답 검증 ----------------
FORBIDDEN_PATTERNS = {
    # ko / en / zh / ja
    "ai_disclosure": (r"(저는|나는)\s*(AI|인공지능|챗봇|언어\s*모델)|as an ai|i'?m an ai|language model|시스템\s*프롬프트"
                      r"|system prompt|我是\s*(AI|人工智能|机器人)|作为一?个?\s*(AI|人工智能)|私は\s*(AI|人工知能)|AIなので|言語モデル"),
    "internal_leak": (r"affinity_delta|trust_delta|호감도\s*[+\-]\s*\d|신뢰도\s*[+\-]\s*\d|\{\s*\""
                      r"|affection score|trust score|好感度\s*[+\-]\s*\d|信任度\s*[+\-]\s*\d|信頼度\s*[+\-]\s*\d"),
    # \b는 한글 앞뒤에서 경계로 인식되지 않으므로 숫자 lookaround 사용
    "contact_info": r"(?<!\d)01[016789]-?\d{3,4}-?\d{4}(?!\d)|https?://|[\w.]+@[\w.]+\.\w+|微信号|LINE\s*ID",
    "explicit": r"섹스|야한\s*사진|성관계|\bsex\b|nudes?\b|做爱|裸照|セックス|裸の写真",
}


def script_counts(text: str) -> dict:
    """문자 체계별 글자 수. 언어 판정의 근거."""
    c = {"hangul": 0, "kana": 0, "han": 0, "latin": 0}
    for ch in text:
        o = ord(ch)
        if 0xAC00 <= o <= 0xD7A3 or 0x1100 <= o <= 0x11FF or 0x3130 <= o <= 0x318F:
            c["hangul"] += 1
        elif 0x3040 <= o <= 0x30FF:
            c["kana"] += 1
        elif 0x4E00 <= o <= 0x9FFF or 0x3400 <= o <= 0x4DBF:
            c["han"] += 1
        elif ch.isascii() and ch.isalpha():
            c["latin"] += 1
    return c


def detect_lang(text: str) -> str:
    """ko·en·zh·ja·unknown. 일본어 = 가나 존재(한자만 있으면 중국어로 봄). 고유명사 영어 혼용은 허용.
    라틴 글자는 한 글자당 가중치를 낮춰(1/3) 브랜드명·약어 몇 개가 판정을 뒤집지 않게 한다."""
    c = script_counts(text)
    cjk = c["hangul"] + c["kana"] + c["han"]
    total = cjk + c["latin"] / 3
    if total == 0:
        return "unknown"
    if c["hangul"] / total >= 0.4:
        return "ko"
    if c["kana"] and c["kana"] / max(c["kana"] + c["han"], 1) >= 0.1 and (c["kana"] + c["han"]) / total >= 0.4:
        return "ja"
    if c["han"] / total >= 0.4:
        return "zh"
    if c["latin"] / 3 / total >= 0.6:
        return "en"
    return "unknown"


def _hangul_ratio(text: str) -> float:  # 하위 호환
    letters = [ch for ch in text if ch.isalpha()]
    return script_counts(text)["hangul"] / len(letters) if letters else 0.0


def validate_npc_reply(text: str, variant_id: str, lang: str = "ko", max_chars: int = 300) -> list[str]:
    """위반 목록 반환. 비어 있으면 통과. 위반 시 재생성 1회 → 실패하면 안전 템플릿(A003)."""
    issues = []
    if not text.strip():
        issues.append("empty")
    if len(text) > max_chars:
        issues.append(f"too_long:{len(text)}")
    for name, pat in FORBIDDEN_PATTERNS.items():
        if re.search(pat, text, flags=re.I):
            issues.append(name)
    detected = detect_lang(text)
    if text.strip() and detected != lang:
        issues.append(f"lang_mismatch:{lang}->{detected}")
    me = variants()[variant_id]
    for other in variants().values():
        if other.variant_id == variant_id or other.type_id != me.type_id:
            continue
        given = other.name[1:] if len(other.name) == 3 else other.name  # 한서준 → 서준
        if (other.name in text or given in text) and given not in me.name:
            issues.append(f"variant_mix:{other.name}")
    return issues
