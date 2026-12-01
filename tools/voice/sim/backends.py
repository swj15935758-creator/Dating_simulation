"""대화·점수 백엔드 어댑터

sim_app(화면·음성·자막)은 그대로 두고, 호감도·신뢰도 산출은 팀 점수 코드(HEARTLINE)를 사용한다.

- HeartlineBackend : 팀 코드(config.characters, core.game_manager, core.episode_manager, core.conversation_manager) 연결
                     → 실제 점수. 팀 코드 폴더 기본값: src/backend/score (.env 의 HEARTLINE_ROOT 로 변경 가능)
- SampleBackend    : 팀 코드를 못 찾을 때만 쓰는 예시 점수(tools.voice.sim.engine). 화면에 '예시 점수'로 표시

대화별 점수는 process_user_turn 전후의 state['affection'], state['trust'] 차이로 계산한다
(팀 코드가 결과에 변화량을 따로 주면 그 값을 우선 사용).
"""
from __future__ import annotations

import importlib
import os
import re
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "src"
TEST_SERVER = ROOT / "backend" / "score"   # 팀 점수 코드(박세정): config/core/services/prompts

# sim_app의 캐릭터(variant) ↔ 팀 코드의 캐릭터 ID
TO_HEARTLINE = {"A_M": "A_MALE", "A_F": "A_FEMALE", "B_M": "B_MALE", "B_F": "B_FEMALE"}


@dataclass
class TurnRow:
    """화면 자막·점수표·내보내기에 쓰는 한 줄"""
    episode: int
    speaker: str                 # "npc" | "user"
    text: str
    mode: str = "text"           # user: "voice" | "text"
    turn: int = 0                # 에피소드 내 사용자 턴 번호(1~5)
    d_aff: float = 0.0
    d_trust: float = 0.0
    affinity: float = 0.0        # 이 줄 이후 누적
    trust: float = 0.0
    reason: str = ""
    ts: float = field(default_factory=time.time)


@dataclass
class Status:
    episode: int
    turn: int
    total_turn: int
    affinity: float
    trust: float
    can_transition: bool
    finished: bool


# ------------------------------------------------------------------ 팀 코드(HEARTLINE)
def _candidate_roots() -> list[Path]:
    env = os.getenv("HEARTLINE_ROOT")
    cands = [Path(env)] if env else []
    cands.append(TEST_SERVER)
    for base in (ROOT, ROOT.parent, ROOT.parent.parent):
        cands.append(base)
        cands += [p for p in base.glob("*") if p.is_dir() and (p / "core" / "conversation_manager.py").exists()]
    return cands


def find_heartline_root() -> Path | None:
    for c in _candidate_roots():
        if (c / "core" / "conversation_manager.py").exists() and (c / "config" / "characters.py").exists():
            return c
    return None


_HANGUL = re.compile(r"[\uac00-\ud7a3]")


def ensure_language(text: str, lang: str) -> str:
    """English 모드에서 캐릭터 대사에 한글이 섞여 나오면 같은 말투의 자연스러운 영어로 번역(마지막 안전장치).
    번역 실패 시 원문 유지(게임은 계속)."""
    if lang != "en" or not text or not _HANGUL.search(text):
        return text
    try:
        from openai import OpenAI

        from backend.core.voice_config import settings
        if settings.use_mock:
            return text
        client = OpenAI(api_key=settings.openai_api_key, timeout=20)
        r = client.chat.completions.create(
            model=os.getenv("OPENAI_MODEL", "gpt-4.1-mini"), temperature=0.3,
            messages=[{"role": "system", "content":
                       "Translate the dating-sim character's line into natural, casual spoken English. "
                       "Keep the tone, emotion and any question. Romanize Korean names (e.g., 서준→Seo-jun, 하린→Ha-rin). "
                       "Output only the translated line."},
                      {"role": "user", "content": text}])
        out = (r.choices[0].message.content or "").strip()
        return out if out and not _HANGUL.search(out) else text
    except Exception:  # noqa: BLE001
        return text


def _first(d, *keys, default=None):
    if isinstance(d, dict):
        for k in keys:
            if k in d and d[k] is not None:
                return d[k]
    return default


class HeartlineBackend:
    name = "팀 점수 코드(HEARTLINE)"
    is_sample = False

    def __init__(self, root: Path):
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        self.root = root
        # 명시한 외부 테스트 코드 경로를 사용하고, 기본은 통합 패키지를 사용한다.
        if root.resolve() == TEST_SERVER.resolve():
            prefix = "backend.score."
        else:
            sys.path.insert(0, str(root.resolve()))
            prefix = ""
        self.chars = importlib.import_module(prefix + "config.characters")
        self.gm = importlib.import_module(prefix + "core.game_manager")
        self.em = importlib.import_module(prefix + "core.episode_manager")
        self.cm = importlib.import_module(prefix + "core.conversation_manager")
        self.state: dict | None = None
        self.episode: dict | None = None
        self.movie_info: dict = {}
        self.lang = "ko"

    # 시작 → EP1 오프닝(캐릭터가 먼저 인사)
    def start(self, variant_id: str, lang: str, movie_info: dict) -> str:
        self.lang = lang
        persona = dict(self.chars.get_character(TO_HEARTLINE[variant_id]))
        persona["language"] = lang          # 팀 프롬프트(prompt_builder.build_language_rule)가 이 값으로 영어/한국어 결정
        self.state = self.gm.create_game_state(persona)
        self.state.setdefault("persona", persona)["language"] = lang
        self.movie_info = movie_info
        self.episode = self.em.start_episode(self.state)
        return self.opening()

    def opening(self) -> str:
        text = str(_first(self.episode, "opening_dialogue", "opening", default=""))
        fixed = ensure_language(text, self.lang)
        if fixed != text:  # 팀 코드 캐시·에피소드 정보도 영어로 맞춰 다음 대화 문맥이 섞이지 않게
            self.episode["opening_dialogue"] = fixed
            cache = self.state.get("episode_openings", {})
            for k, v in list(cache.items()):
                if v == text:
                    cache[k] = fixed
        return fixed

    def scene(self) -> dict:
        e = self.episode or {}
        return {"name": e.get("episode_name", ""), "location": e.get("location", ""), "time": e.get("time", ""),
                "description": e.get("scene_description", "")}

    def character_name(self) -> str:
        p = (self.state or {}).get("persona", {})
        return p.get("character_name", "캐릭터")

    def status(self) -> Status:
        s = self.state
        return Status(int(s.get("current_episode", 1)), int(s.get("current_turn", 0)), int(s.get("total_turn", 0)),
                      float(s.get("affection", 0)), float(s.get("trust", 0)),
                      bool(s.get("can_transition", False)), bool(s.get("is_finished", False)))

    # 사용자 한 턴 → 캐릭터 응답 + 대화별 점수
    def user_turn(self, text: str) -> tuple[str, float, float, str]:
        before_a, before_t = float(self.state.get("affection", 0)), float(self.state.get("trust", 0))
        n_hist = len(self.state.get("conversation_history", []))
        result = self.cm.process_user_turn(self.state, text)
        after_a, after_t = float(self.state.get("affection", 0)), float(self.state.get("trust", 0))
        hist = self.state.get("conversation_history", [])
        reply = _first(result, "character_message", "reply", "response", "npc_reply")
        if reply is None and len(hist) > n_hist:
            reply = hist[-1].get("character_message", "")
        fixed = ensure_language(str(reply or ""), self.lang)
        if fixed != reply:  # 영어 모드인데 한국어로 나온 경우: 번역본으로 교체하고 대화 기록도 맞춤
            if len(hist) > n_hist and hist[-1].get("character_message") == reply:
                hist[-1]["character_message"] = fixed
            reply = fixed
        d_a = _first(result, "affection_delta", "affection_change", "delta_affection")
        d_t = _first(result, "trust_delta", "trust_change", "delta_trust")
        reason = _first(result, "reason", "evaluation_reason", "analysis", default="")
        return (str(reply or ""),
                float(d_a) if d_a is not None else round(after_a - before_a, 2),
                float(d_t) if d_t is not None else round(after_t - before_t, 2),
                str(reason) if not isinstance(reason, (dict, list)) else str(reason)[:200])

    def next_episode(self) -> str:
        self.gm.transition_episode(self.state)
        self.episode = self.em.start_episode(self.state, movie_info=self.movie_info)
        return self.opening()

    def ending(self) -> str:
        return str(self.gm.get_ending(self.state))


# ------------------------------------------------------------------ 예시 점수(팀 코드 미연결 시)
class SampleBackend:
    name = "예시 점수(팀 코드 미연결)"
    is_sample = True

    def __init__(self):
        from tools.voice.sim.engine import Game, GameState  # noqa: F401
        self._Game, self._GameState = Game, GameState
        self.game = Game()
        self.gs = None

    def start(self, variant_id: str, lang: str, movie_info: dict) -> str:
        self.gs = self._GameState(variant_id, lang)
        return self.game.start_episode(self.gs).text

    def scene(self) -> dict:
        from tools.voice.sim.personas import EPISODES
        e = EPISODES[self.gs.episode]
        return {"name": e["place"], "location": e["place"], "time": "", "description": e["goal"]}

    def character_name(self) -> str:
        return self.gs.name

    def status(self) -> Status:
        g = self.gs
        return Status(g.episode, g.user_turns, (g.episode - 1) * 5 + g.user_turns, g.affinity, g.trust,
                      g.episode_done and not g.game_done, g.game_done)

    def user_turn(self, text: str) -> tuple[str, float, float, str]:
        ln = self.game.user_says(self.gs, text)
        u = next((x for x in reversed(self.gs.log[:-1]) if x.speaker == "user"), None)
        return ln.text, (u.d_aff if u else 0), (u.d_trust if u else 0), (u.reason if u else "")

    def next_episode(self) -> str:
        return self.game.next_episode(self.gs).text

    def ending(self) -> str:
        from tools.voice.sim.engine import ending_label
        return ending_label(self.gs)


def make_backend():
    """팀 코드가 있으면 HeartlineBackend, 없으면 SampleBackend. (backend, 안내 문구)"""
    root = find_heartline_root()
    if root:
        try:
            return HeartlineBackend(root), f"점수: 팀 코드 연결됨 ({root})"
        except Exception as e:  # noqa: BLE001
            return SampleBackend(), f"팀 코드를 불러오지 못해 예시 점수로 실행합니다: {type(e).__name__}: {e}"
    return SampleBackend(), ("팀 점수 코드(core/, config/)를 찾지 못해 예시 점수로 실행합니다. "
                             ".env에 HEARTLINE_ROOT=<팀 코드 폴더 경로>를 넣으세요.")


# ------------------------------------------------------------------ 내보내기(자막·대화록·점수표)
def to_srt(rows: list[TurnRow], name: str, lang: str = "ko") -> str:
    def ts(sec: float) -> str:
        h, rem = divmod(int(sec * 1000), 3600_000)
        m, rem = divmod(rem, 60_000)
        s, ms = divmod(rem, 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"
    out, t = [], 0.0
    for i, r in enumerate(rows):
        d = max(1.5, len(r.text) / (7 if lang == "ko" else 14))
        who = name if r.speaker == "npc" else ("나" if lang == "ko" else "Me")
        out.append(f"{i + 1}\n{ts(t)} --> {ts(t + d)}\n[EP{r.episode}] {who}: {r.text}\n")
        t += d + 0.5
    return "\n".join(out)


def to_text(rows: list[TurnRow], name: str, ending: str = "") -> str:
    lines, ep = [], 0
    for r in rows:
        if r.episode != ep:
            ep = r.episode
            lines.append(f"\n=== EP{ep} ===")
        who = name if r.speaker == "npc" else "나"
        sc = f"  (턴 {r.turn} · 호감 {r.d_aff:+g} · 신뢰 {r.d_trust:+g} → {r.affinity:g}/{r.trust:g})" if r.speaker == "user" else ""
        lines.append(f"{who}: {r.text}{sc}")
    if ending:
        lines.append(f"\n결과: {ending}")
    return "\n".join(lines).strip() + "\n"


def to_csv(rows: list[TurnRow]) -> str:
    import csv
    import io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["에피소드", "턴", "입력", "사용자 발화", "캐릭터 응답", "호감도 변화", "신뢰도 변화", "누적 호감도", "누적 신뢰도", "근거"])
    for i, r in enumerate(rows):
        if r.speaker != "user":
            continue
        reply = rows[i + 1].text if i + 1 < len(rows) and rows[i + 1].speaker == "npc" else ""
        w.writerow([r.episode, r.turn, r.mode, r.text, reply, r.d_aff, r.d_trust, r.affinity, r.trust, r.reason])
    return "﻿" + buf.getvalue()   # 엑셀에서 한글이 깨지지 않도록 BOM


def rows_to_json(rows: list[TurnRow]) -> list[dict]:
    return [asdict(r) for r in rows]
