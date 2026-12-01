"""대화 시뮬레이터 엔진: 흐름(NPC 선인사 → 5턴 × 3에피소드 → 엔딩), 점수, 기억, 오류 처리"""
import json
from types import SimpleNamespace as NS

import pytest

from tools.voice.sim.engine import LLM, Game, GameState, to_srt, to_text
from tools.voice.sim.personas import ending_of


def test_mock_full_flow():
    g, st = Game(LLM()), GameState("B_F", "ko")
    assert g.llm.mock
    first = g.start_episode(st)
    assert first.speaker == "npc" and "영화" in first.text          # EP1: NPC가 먼저, 영화 이야기
    for ep in (1, 2, 3):
        for i in range(5):
            g.user_says(st, "저는 공포 영화 좋아해요! 여행도 재밌고요" if i == 0 else "새로운 게임 해 보고 싶어요")
        assert st.episode_done
        if ep < 3:
            g.next_episode(st)
    assert st.game_done and st.ending in ("lover", "friend", "stranger")
    assert st.prefs.get("movie_genre") == "horror"
    assert sum(1 for ln in st.log if ln.speaker == "user") == 15
    assert "EP3" in to_srt(st) and "결과" in to_text(st)
    with pytest.raises(RuntimeError):
        g.user_says(st, "더 말해도 돼요?")


def test_llm_json_and_memory_in_prompt():
    seen = []

    def create(**kw):
        seen.append(kw)
        content = {"reply": "Hi. Do you like movies?"} if len(seen) == 1 else {
            "reply": "Horror? I'll remember that.", "affinity_delta": 7, "trust_delta": 2, "reason": "공감",
            "user_prefs": {"movie_genre": "horror", "other": ["coffee"]}, "recalled": False}
        return NS(choices=[NS(message=NS(content=json.dumps(content)))])

    client = NS(chat=NS(completions=NS(create=create)))
    g, st = Game(LLM(client)), GameState("A_M", "en")
    g.start_episode(st)
    g.user_says(st, "I love horror movies")
    assert st.affinity == 7 and st.trust == 2 and st.prefs["movie_genre"] == "horror"
    sys_prompt = seen[-1]["messages"][0]["content"]
    assert "English" in sys_prompt and "안정형" in sys_prompt
    assert seen[-1]["messages"][-2]["content"].startswith("[EP1] Hi.")   # 이전 대사가 대화 기록으로 전달


def test_llm_failure_not_counted():
    def create(**kw):
        raise TimeoutError("down")

    g, st = Game(LLM(NS(chat=NS(completions=NS(create=create))))), GameState("A_F", "ko")
    g.start_episode(st)
    g.user_says(st, "안녕하세요")
    assert st.user_turns == 0 and st.affinity == 0           # 오류는 턴·점수 미반영
    assert st.log[-1].reason == "오류 대체 문장"


def test_ending_rule():
    assert ending_of(75, 72, "A") == "lover"
    assert ending_of(75, 72, "B") == "friend"                # 즉흥형은 신뢰 80 필요
    assert ending_of(20, 30, "A") == "stranger"
    assert ending_of(80, 20, "A") == "friend"


def test_user_recall_raises_trust():
    """캐릭터가 '이전에' 말한 핵심 단어를 사용자가 기억해 말하면 신뢰도 +3 (1회만, 직전 대사 단어는 제외)"""
    g, st = Game(LLM()), GameState("A_F", "ko")
    g.start_episode(st)                                   # 핵심 단어: 미스터리 스릴러
    assert st.npc_facts[0]["kw"] == "미스터리 스릴러"
    g.user_says(st, "반가워요")                            # 캐릭터 답변에서 '출판사' 추가
    base = st.trust
    g.user_says(st, "아까 미스터리 스릴러 좋아하신다고 했죠?")
    assert st.log[-2].keywords == ["미스터리 스릴러"] and st.trust - base == 1 + 3
    t2 = st.trust
    g.user_says(st, "미스터리스릴러 얘기 더 해 주세요")       # 같은 단어 반복: 가산 없음
    assert st.trust - t2 == 1
    last_kw = st.log[-1].keywords[0]                      # 방금 나온 단어를 바로 되받기: 가산 없음
    t3 = st.trust
    g.user_says(st, f"{last_kw} 좋네요")
    assert st.trust - t3 == 1
    assert sum(f["recalled"] for f in st.npc_facts) == 1
