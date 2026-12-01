"""AI-011 / SCORE-011 / D08-5 성별 버전 일관성 검증.
같은 type의 남/여 variant에 같은 발화를 넣었을 때 분석 태그와 (보정 후) 점수 변화가 같아야 한다."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from backend.services.voice.characters import load_characters
from backend.services.voice.validator import validate_analysis

COMPARE_KEYS = ("intent", "subject", "negation", "tense", "is_question", "affinity_delta", "trust_delta")


@dataclass
class PairReport:
    type_id: str
    utterance: str
    episode: str
    turn: int
    match: bool
    diffs: dict = field(default_factory=dict)


def type_pairs() -> dict[str, tuple[str, str]]:
    out = {}
    for t in load_characters()["types"]:
        f = next(v["variant_id"] for v in t["variants"] if v["gender"] == "female")
        m = next(v["variant_id"] for v in t["variants"] if v["gender"] == "male")
        out[t["type_id"]] = (f, m)
    return out


def check_pair(analyze: Callable[[str, str, str, int], dict | str], type_id: str, utterance: str,
               episode: str = "EP1", turn: int = 1) -> PairReport:
    """analyze(variant_id, utterance, episode, turn) → 분석 JSON(박세정 모듈 호출부를 주입)."""
    f, m = type_pairs()[type_id]
    rf = validate_analysis(analyze(f, utterance, episode, turn), episode, turn)
    rm = validate_analysis(analyze(m, utterance, episode, turn), episode, turn)
    if not (rf.valid and rm.valid):
        return PairReport(type_id, utterance, episode, turn, False,
                          {"schema": {"F": rf.errors[:2], "M": rm.errors[:2]}})
    diffs = {k: {"F": rf.data.get(k), "M": rm.data.get(k)}
             for k in COMPARE_KEYS if rf.data.get(k) != rm.data.get(k)}
    kf = sorted((k["category"], k["value"], k["polarity"]) for k in rf.data["preference_keywords"])
    km = sorted((k["category"], k["value"], k["polarity"]) for k in rm.data["preference_keywords"])
    if kf != km:
        diffs["preference_keywords"] = {"F": kf, "M": km}
    return PairReport(type_id, utterance, episode, turn, not diffs, diffs)


def run_suite(analyze, cases_path: Path) -> dict:
    cases = json.loads(cases_path.read_text(encoding="utf-8"))["consistency_cases"]
    reports = [check_pair(analyze, t, c["text"], c.get("episode", "EP1"), c.get("turn", 1))
               for c in cases for t in type_pairs()]
    return {"total": len(reports), "mismatch": sum(not r.match for r in reports),
            "details": [r.__dict__ for r in reports if not r.match]}
