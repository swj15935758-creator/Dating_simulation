"""연애 시뮬레이션 대화 엔진

흐름: 캐릭터·언어 선택 → EP 시작 시 NPC가 먼저 인사 → 사용자 발화 5회(매번 NPC 응답) → 다음 EP → EP3 종료 후 엔딩
- LLM 1회 호출로 NPC 답변 + 호감도/신뢰도 변화량 + 사용자 취향을 JSON으로 받는다.
- API 키가 없으면 mock 모드(템플릿 답변, 키워드 점수)로 동작해 UI·흐름을 테스트할 수 있다.
- 오류(LLM 실패·형식 오류)는 턴·점수에 반영하지 않고 안전 문장으로 대체한다.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import asdict, dataclass, field

from backend.services.voice.characters import variants
from backend.core.voice_config import settings

from tools.voice.sim.personas import ENDINGS, EPISODES, TYPES, ending_of

TURNS_PER_EPISODE = 5
LAST_EPISODE = 3
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")


@dataclass
class Line:
    episode: int
    speaker: str            # "npc" | "user"
    text: str
    mode: str = "text"      # user: "voice" | "text"
    affinity: int = 0       # 이 줄 이후 누적 점수
    trust: int = 0
    d_aff: int = 0
    d_trust: int = 0
    reason: str = ""
    keywords: list = field(default_factory=list)   # npc: 이 대사에서 밝힌 핵심 단어 / user: 기억해 낸 단어
    ts: float = field(default_factory=time.time)


@dataclass
class GameState:
    variant_id: str
    lang: str = "ko"
    episode: int = 1
    user_turns: int = 0      # 현재 에피소드의 사용자 발화 수
    affinity: int = 0
    trust: int = 0
    prefs: dict = field(default_factory=dict)   # 캐릭터가 기억한 사용자 취향 (예: movie_genre) → EP2 예매 등에 사용
    npc_facts: list = field(default_factory=list)  # 캐릭터가 말한 핵심 단어: {kw, episode, line, recalled} → 사용자가 기억하면 신뢰도↑
    log: list[Line] = field(default_factory=list)
    ending: str | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def type_key(self) -> str:
        return self.variant_id[0]

    @property
    def name(self) -> str:
        v = variants()[self.variant_id]
        return v.name if self.lang == "ko" else _name_en(self.variant_id)

    @property
    def episode_done(self) -> bool:
        return self.user_turns >= TURNS_PER_EPISODE

    @property
    def game_done(self) -> bool:
        return self.ending is not None

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=2)


def _name_en(vid: str) -> str:
    from backend.services.voice.characters import load_characters
    for t in load_characters()["types"]:
        for v in t["variants"]:
            if v["variant_id"] == vid:
                return v.get("name_en", v["name"])
    return vid


# ---------------------------------------------------------------- 프롬프트
def system_prompt(st: GameState) -> str:
    p, ep = TYPES[st.type_key], EPISODES[st.episode]
    v = variants()[st.variant_id]
    lang_rule = ("반드시 한국어로만 말한다." if st.lang == "ko"
                 else "Always speak ONLY in natural English. Never use Korean characters.")
    speech = p["speech"] if st.lang == "ko" else p["speech_en"]
    prefs = f"상대가 1화에서 말한 취향: {json.dumps(st.prefs, ensure_ascii=False)}" if st.prefs else "상대 취향: 아직 모름"
    return f"""너는 연애 시뮬레이션 게임의 등장인물 '{st.name}'({'여성' if v.gender == 'female' else '남성'}, {p['age']}세, {p['job']})이다.
유형: {p['type_name']} ({p['mbti']}) — "{p['motto']}"
성격: {p['personality']}
연애관: {p['love_view']}
말투: {speech}
취미: {', '.join(p['hobbies'])} / 영화 취향: {p['movies']}
선호: {', '.join(p['likes'])} / 비선호: {', '.join(p['dislikes'])}
호감도가 오르는 경우: {p['affinity_up']}
신뢰도가 오르는 경우: {p['trust_up']}
공략 특징: {p['strategy']}
약점: {p['weakness']} / 갈등 시: {p['conflict']}
호감도가 높을 때: {p['high_affinity']} / 신뢰도가 높을 때: {p['high_trust']}

[현재 장면] 에피소드 {st.episode}/3 — {ep['place']}
[장면 목표] {ep['goal']}
[현재 관계] 호감도 {st.affinity}/100, 신뢰도 {st.trust}/100 (점수는 절대 말로 드러내지 말 것. 말투와 태도로만 반영)
[기억] {prefs}
[네가 지금까지 말한 핵심 단어] {', '.join(f['kw'] for f in st.npc_facts) or '없음'}

[규칙]
- {lang_rule}
- 한 번에 1~3문장, 150자 이내. 자연스러운 대화체. 지문·괄호·이모지 금지.
- 자신이 AI라고 말하지 않는다. 점수·게임 규칙을 언급하지 않는다. 연락처·URL을 말하지 않는다.
- 사용자를 존중한다. 선정적이거나 강요하는 말(특히 술 강요)은 하지 않는다.
- 신뢰도는 특히 상대가 네가 예전에 했던 말(핵심 단어)을 기억해서 다시 꺼낼 때 오른다. 네가 한 말을 잊거나 틀리게 말하면 신뢰도가 내려간다.
- 대화마다 너 자신에 대한 구체적인 정보(좋아하는 것·경험·일·계획)를 자연스럽게 하나씩 드러내라. 상대가 나중에 기억할 수 있도록.
- 제3자 이야기, 누구 이야기인지 불분명한 말, 질문만 한 경우, 비선호를 부정하는 말("담배 안 펴요")에는 감점하지 않는다."""


def opening_instruction(st: GameState) -> str:
    extra = ""
    if st.episode == 2:
        g = st.prefs.get("movie_genre")
        extra = (f" 상대가 좋아한다고 한 '{g}' 장르 영화를 예매해서 방금 같이 보고 나왔다는 것을 자연스럽게 언급하라."
                 if g else " 상대 취향을 정확히 몰라 무난한 영화를 골랐다고 말하고 어땠는지 물어라.")
    return (f"에피소드 {st.episode}의 첫 대사를 네가 먼저 시작하라. 인사와 함께 장면({EPISODES[st.episode]['place']})에 맞는 말을 건네라.{extra} "
            'JSON으로만 답하라: {"reply": "대사", "npc_keywords": ["이 대사에서 네가 자신에 대해 밝힌 핵심 단어 1~3개"]}')


def turn_instruction(st: GameState, user_text: str) -> str:
    last = st.user_turns + 1 >= TURNS_PER_EPISODE
    wrap = (" 이번이 이 에피소드의 마지막 대화다. 자연스럽게 마무리하고 다음 만남을 암시하라." if last and st.episode < LAST_EPISODE
            else " 이번이 마지막 만남의 마지막 대화다. 지금까지의 마음을 조심스럽게 표현하라." if last else "")
    return f"""상대의 말: "{user_text}"
캐릭터로서 답하고, 이 발화가 너의 호감도·신뢰도에 준 영향을 평가하라.{wrap}
JSON으로만 답하라:
{{"reply": "대사",
 "affinity_delta": 정수(-10~10, 유형별 변화폭 준수),
 "trust_delta": 정수(-10~10),
 "reason": "점수 판단 근거 한 줄(한국어)",
 "user_prefs": {{"movie_genre": "상대가 좋아한다고 밝힌 영화 장르 또는 null", "other": ["상대가 밝힌 취향 키워드"]}},
 "npc_keywords": ["이번 대사에서 네가 자신에 대해 새로 밝힌 핵심 단어 1~3개"],
 "recalled_keywords": ["[네가 지금까지 말한 핵심 단어] 중 상대가 이번 발화에서 기억해 정확히(또는 같은 뜻으로) 언급한 것"]}}"""


def history_messages(st: GameState) -> list[dict]:
    msgs = []
    for ln in st.log:
        tag = f"[EP{ln.episode}] "
        msgs.append({"role": "assistant" if ln.speaker == "npc" else "user", "content": tag + ln.text})
    return msgs


# ---------------------------------------------------------------- LLM
class LLM:
    def __init__(self, client=None):
        self._client = client
        self.mock = client is None and settings.use_mock

    @property
    def client(self):
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI(api_key=settings.openai_api_key, timeout=30)
        return self._client

    def json(self, st: GameState, instruction: str) -> dict:
        msgs = [{"role": "system", "content": system_prompt(st)}, *history_messages(st),
                {"role": "user", "content": "[진행 지시] " + instruction}]
        r = self.client.chat.completions.create(model=LLM_MODEL, messages=msgs, temperature=0.8,
                                                response_format={"type": "json_object"})
        return json.loads(r.choices[0].message.content)


# ---------------------------------------------------------------- mock (키 없이 테스트)
_MOCK_OPEN = {
    1: {"ko": {"A": "안녕하세요. 먼저 와 계셨네요. 여기 조용해서 좋죠. 혹시 영화 좋아하세요? 저는 잔잔한 드라마를 자주 봐요.",
               "B": "안녕하세요! 와, 사진보다 실물이 낫네요. 영화 좋아해요? 저는 액션이나 공포 보면서 소리 지르는 게 낙이에요!"},
        "en": {"A": "Hi. You got here first. It's quiet here, which I like. Do you like movies? I often watch calm dramas.",
               "B": "Hi! You look even better than your photo. Do you like movies? I love screaming through action and horror!"}},
    2: {"ko": {"A": "영화 어떠셨어요? 지난번에 말씀하신 취향이 생각나서 골라 봤어요.",
               "B": "어때요, 내 선택 괜찮았죠? 지난번에 좋아한다고 한 장르로 예매했거든요!"},
        "en": {"A": "How was the movie? I remembered what you said you like, so I picked it.",
               "B": "So, good pick, right? I booked the genre you said you liked!"}},
    3: {"ko": {"A": "오늘은 한 잔 하면서 조금 더 이야기해 보고 싶었어요.", "B": "짠! 오늘은 좀 더 솔직한 얘기 해 봐요!"},
        "en": {"A": "I wanted to talk a bit more over a drink tonight.", "B": "Cheers! Let's get a little more honest tonight!"}},
}
_MOCK_REPLY = {"ko": {"A": "그렇군요. 말씀해 주셔서 고마워요. 조금 더 듣고 싶어요.", "B": "오, 진짜요? 완전 재밌는데요! 더 얘기해 줘요."},
               "en": {"A": "I see. Thank you for telling me. I'd like to hear more.", "B": "Oh, really? That's so fun! Tell me more."}}


def _genre_of(text: str) -> str | None:
    try:
        from pathlib import Path
        syn = json.loads((Path(settings.data_dir) / "keyword_synonyms.json").read_text(encoding="utf-8"))
        for code, langs in syn.get("movie_genre", {}).items():
            if any(w.lower() in text.lower() for lang in ("ko", "en") for w in langs.get(lang, [])):
                return code
    except Exception:  # noqa: BLE001
        pass
    return None


def _mock_facts(st: GameState) -> list[str]:
    facts = TYPES[st.type_key]["facts"][st.lang]
    n = len([ln for ln in st.log if ln.speaker == "npc"])
    return [facts[n % len(facts)]]


def _mock_open(st: GameState) -> dict:
    kw = _mock_facts(st)
    tail = (f" 요즘은 {kw[0]}에 빠져 있어요." if st.lang == "ko" else f" Lately I'm into {kw[0]}.")
    return {"reply": _MOCK_OPEN[st.episode][st.lang][st.type_key] + tail, "npc_keywords": kw}


def _mock_turn(st: GameState, text: str) -> dict:
    p = TYPES[st.type_key]
    low = text.lower()
    like = sum(k.lower() in low for k in p["kw_like"])
    dislike = sum(k.lower() in low for k in p["kw_dislike"])
    scale = 4 if st.type_key == "A" else 6
    g = _genre_of(text)
    kw = _mock_facts(st)
    tail = (f" 참, 저 {kw[0]} 좋아해요." if st.lang == "ko" else f" By the way, I like {kw[0]}.")
    return {"reply": _MOCK_REPLY[st.lang][st.type_key] + tail, "npc_keywords": kw, "recalled_keywords": [],
            "affinity_delta": max(-10, min(10, scale * like - scale * dislike + (2 if len(text) > 15 else 0))),
            "trust_delta": 1,
            "reason": f"mock: 선호 키워드 {like}개, 비선호 {dislike}개",
            "user_prefs": {"movie_genre": g, "other": []}}


# ---------------------------------------------------------------- 게임 진행
SAFE_LINE = {"ko": {"A": "아, 잠깐 다른 생각을 했네요. 방금 하신 말씀 다시 해 주실래요?",
                    "B": "앗, 잠깐 딴생각했어요! 다시 한 번 말해 줄래요?"},
             "en": {"A": "Sorry, my mind wandered for a second. Could you say that again?",
                    "B": "Oops, I zoned out for a sec! Say that again?"}}


class Game:
    def __init__(self, llm: LLM | None = None):
        self.llm = llm or LLM()

    # 내부: 답변 검증(금지 표현·언어) → 1회 재생성 → 실패 시 안전 문장
    def _ask(self, st: GameState, instruction: str, mock_fn) -> tuple[dict, bool]:
        from backend.services.voice.validator import validate_npc_reply
        if self.llm.mock:
            return mock_fn(), True
        for _ in range(2):
            try:
                data = self.llm.json(st, instruction)
                issues = validate_npc_reply(str(data.get("reply", "")), st.variant_id, st.lang)
                if not issues:
                    return data, True
                st.warnings.append(f"응답 재생성: {issues}")
            except Exception as e:  # noqa: BLE001
                st.warnings.append(f"LLM 오류: {type(e).__name__}: {str(e)[:120]}")
        return {"reply": SAFE_LINE[st.lang][st.type_key]}, False

    def start_episode(self, st: GameState) -> Line:
        data, _ = self._ask(st, opening_instruction(st), lambda: _mock_open(st))
        ln = Line(st.episode, "npc", str(data["reply"]).strip(), affinity=st.affinity, trust=st.trust)
        st.log.append(ln)
        _add_facts(st, data.get("npc_keywords"), len(st.log) - 1)
        return ln

    def user_says(self, st: GameState, text: str, mode: str = "text") -> Line:
        if st.episode_done or st.game_done:
            raise RuntimeError("이 에피소드의 대화는 끝났습니다. 다음 에피소드로 넘어가세요.")
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            raise ValueError("빈 발화")
        data, ok = self._ask(st, turn_instruction(st, text), lambda: _mock_turn(st, text))
        if not ok:  # 오류는 턴·점수 미반영: 사용자 발화도 기록하지 않음
            ln = Line(st.episode, "npc", data["reply"], affinity=st.affinity, trust=st.trust, reason="오류 대체 문장")
            st.log.append(ln)
            return ln
        da = _clip(data.get("affinity_delta", 0))
        dt = _clip(data.get("trust_delta", 0))
        recalled = recall_check(st, text, data.get("recalled_keywords"))
        bonus = min(RECALL_BONUS_MAX, RECALL_BONUS * len(recalled))
        dt = min(10 + RECALL_BONUS_MAX, dt + bonus)
        for f in st.npc_facts:
            if f["kw"] in recalled:
                f["recalled"] = True
        st.affinity = max(0, min(100, st.affinity + da))
        st.trust = max(0, min(100, st.trust + dt))
        st.user_turns += 1
        prefs = data.get("user_prefs") or {}
        if prefs.get("movie_genre") and str(prefs["movie_genre"]).lower() not in ("null", "none", ""):
            st.prefs.setdefault("movie_genre", prefs["movie_genre"])
        if prefs.get("other"):
            st.prefs.setdefault("other", [])
            st.prefs["other"] = list(dict.fromkeys(st.prefs["other"] + [str(x) for x in prefs["other"]]))[:10]
        reason = str(data.get("reason", "")) + (f" · 기억: {', '.join(recalled)} (+{bonus})" if recalled else "")
        st.log.append(Line(st.episode, "user", text, mode, st.affinity, st.trust, da, dt, reason, recalled))
        ln = Line(st.episode, "npc", str(data["reply"]).strip(), affinity=st.affinity, trust=st.trust)
        st.log.append(ln)
        _add_facts(st, data.get("npc_keywords"), len(st.log) - 1)
        if st.episode_done and st.episode == LAST_EPISODE:
            st.ending = ending_of(st.affinity, st.trust, st.type_key)
        return ln

    def next_episode(self, st: GameState) -> Line:
        if not st.episode_done or st.episode >= LAST_EPISODE:
            raise RuntimeError("다음 에피소드로 넘어갈 수 없습니다.")
        st.episode += 1
        st.user_turns = 0
        return self.start_episode(st)


RECALL_BONUS = 3       # 기억해 낸 핵심 단어 1개당 신뢰도 가산
RECALL_BONUS_MAX = 6   # 한 턴 최대 가산


def _norm(x: str) -> str:
    return re.sub(r"[\s\-·.,!?'\"]", "", str(x).lower())


def _add_facts(st: GameState, kws, line_idx: int) -> None:
    known = {_norm(f["kw"]) for f in st.npc_facts}
    added = []
    for k in (kws or [])[:3]:
        k = str(k).strip()
        if k and _norm(k) not in known and len(_norm(k)) >= 2:
            st.npc_facts.append({"kw": k, "episode": st.log[line_idx].episode, "line": line_idx, "recalled": False})
            known.add(_norm(k))
            added.append(k)
    st.log[line_idx].keywords = added


def recall_check(st: GameState, user_text: str, llm_recalled=None) -> list[str]:
    """사용자가 '이전에' 캐릭터가 말한 핵심 단어를 기억해 언급했는지.
    - 직전 캐릭터 대사에서 나온 단어는 제외(바로 되받는 것은 기억이 아님)
    - 이미 인정된 단어는 다시 점수 주지 않음
    - 글자 일치(띄어쓰기·기호 무시) 또는 LLM이 같은 뜻이라고 판단한 것"""
    last_npc = max((i for i, ln in enumerate(st.log) if ln.speaker == "npc"), default=-1)
    llm = {_norm(k) for k in (llm_recalled or [])}
    u = _norm(user_text)
    hits = []
    for f in st.npc_facts:
        if f["recalled"] or f["line"] >= last_npc:
            continue
        n = _norm(f["kw"])
        if n in u or n in llm:
            hits.append(f["kw"])
    return hits


def _clip(x) -> int:
    try:
        return max(-10, min(10, int(round(float(x)))))
    except (TypeError, ValueError):
        return 0


def ending_label(st: GameState) -> str:
    return ENDINGS[st.ending][st.lang] if st.ending else ""


# ---------------------------------------------------------------- 자막(대화록) 내보내기
def to_srt(st: GameState, durations: dict[int, float] | None = None) -> str:
    """대화 전체를 자막(.srt)으로. durations: 줄 번호 → 음성 길이(초). 없으면 글자 수로 추정"""
    def ts(sec: float) -> str:
        h, rem = divmod(int(sec * 1000), 3600_000)
        m, rem = divmod(rem, 60_000)
        s, ms = divmod(rem, 1000)
        return f"{h:02}:{m:02}:{s:02},{ms:03}"
    out, t = [], 0.0
    for i, ln in enumerate(st.log):
        d = (durations or {}).get(i) or max(1.5, len(ln.text) / (7 if st.lang == "ko" else 14))
        who = st.name if ln.speaker == "npc" else ("나" if st.lang == "ko" else "Me")
        out.append(f"{i + 1}\n{ts(t)} --> {ts(t + d)}\n[EP{ln.episode}] {who}: {ln.text}\n")
        t += d + 0.5
    return "\n".join(out)


def to_text(st: GameState) -> str:
    rows, ep = [], 0
    for ln in st.log:
        if ln.episode != ep:
            ep = ln.episode
            rows.append(f"\n=== EP{ep} {EPISODES[ep]['place']} ===")
        who = st.name if ln.speaker == "npc" else ("나" if st.lang == "ko" else "Me")
        score = f"  (호감 {ln.d_aff:+d} / 신뢰 {ln.d_trust:+d})" if ln.speaker == "user" else ""
        rows.append(f"{who}: {ln.text}{score}")
    if st.ending:
        rows.append(f"\n결과: {ending_label(st)} · 호감도 {st.affinity} · 신뢰도 {st.trust}")
    return "\n".join(rows).strip() + "\n"
