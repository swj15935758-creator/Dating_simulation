"""CHAR-009 / MEDIA-008: variant_id → 이름·호칭·목소리·이미지. 성격·점수 규칙은 type_id만 참조한다."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from backend.core.config.voice_config import settings


@dataclass(frozen=True)
class Variant:
    variant_id: str
    type_id: str
    gender: str
    name: str
    voice: str
    tts_instructions: str
    portrait: str
    user_call: dict
    pitch_semitones: float = 0.0  # TTS 결과 음높이 보정(반음). 속도는 유지
    typecast_voice_id: str = ""   # 타입캐스트 커스텀 보이스(uc_...) 또는 기본 보이스(tc_...). 비어 있으면 OpenAI
    typecast_tempo: float = 0.0   # 타입캐스트 말 속도 직접 지정(0이면 유형 기본값)


@lru_cache
def load_characters(path: str | None = None) -> dict:
    p = Path(path) if path else settings.data_dir / "characters.json"
    return json.loads(p.read_text(encoding="utf-8"))


@lru_cache
def variants() -> dict[str, Variant]:
    out = {}
    for t in load_characters()["types"]:
        for v in t["variants"]:
            out[v["variant_id"]] = Variant(
                v["variant_id"], t["type_id"], v["gender"], v["name"], v["openai_voice"],
                v.get("tts_instructions", t["tts_instructions"]),  # 버전별 말투 지시가 있으면 우선
                v["portrait"], v["user_call"],
                float(v.get("pitch_semitones") or 0),
                v.get("typecast_voice_id") or "",
                float(v.get("typecast_tempo") or 0),
            )
    return out


def get_variant(variant_id: str) -> Variant:
    try:
        return variants()[variant_id]
    except KeyError as e:
        raise ValueError(f"unknown variant_id: {variant_id}") from e


def list_by_gender(gender: str) -> list[Variant]:
    return [v for v in variants().values() if v.gender == gender]


def user_call(variant_id: str, nickname: str, close: bool = False) -> str:
    """NPC가 사용자를 부르는 호칭. 호감도 단계에 따라 early/close 전환(기준값은 박세정 확정)."""
    tpl = get_variant(variant_id).user_call["close" if close else "early"]
    return tpl.format(nickname=nickname)
