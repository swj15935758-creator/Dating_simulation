"""sim_app ↔ 팀 점수 코드(HEARTLINE) 어댑터: 가짜 팀 코드로 인터페이스·대화별 점수 산출 확인"""
import sys
import textwrap

import pytest

FAKE = {
    "config/__init__.py": "",
    "config/characters.py": """
        def get_character(cid):
            return {"character_id": cid, "character_name": {"A_MALE": "서준", "B_FEMALE": "하린"}.get(cid, "X"), "mbti": "ISTJ"}
    """,
    "core/__init__.py": "",
    "core/game_manager.py": """
        def create_game_state(persona):
            return {"persona": persona, "affection": 0, "trust": 0, "current_episode": 1, "current_turn": 0,
                    "total_turn": 0, "conversation_history": [], "is_finished": False, "can_transition": False}
        def transition_episode(s):
            s["current_episode"] += 1; s["current_turn"] = 0; s["can_transition"] = False
        def get_ending(s):
            return "연인" if s["affection"] >= 60 and s["trust"] >= 40 else "친구"
    """,
    "core/episode_manager.py": """
        def start_episode(state, movie_info=None):
            ep = state["current_episode"]
            title = (movie_info or {}).get("title") or "영화"
            return {"episode_number": ep, "episode_name": ["카페", "청계천", "펍"][ep - 1], "location": "서울",
                    "time": "저녁", "scene_description": "장면", "opening_dialogue": f"EP{ep} 인사 {title if ep == 2 else ''}".strip()}
    """,
    "core/conversation_manager.py": """
        def process_user_turn(state, msg):
            gain = 7 if "영화" in msg else 2
            state["affection"] += gain; state["trust"] += 3
            state["current_turn"] += 1; state["total_turn"] += 1
            reply = f"응답:{msg}"
            state["conversation_history"].append({"user_message": msg, "character_message": reply})
            if state["current_turn"] >= 5:
                if state["current_episode"] >= 3: state["is_finished"] = True
                else: state["can_transition"] = True
            return {"character_message": reply}
    """,
}


@pytest.fixture
def heartline(tmp_path, monkeypatch):
    for rel, code in FAKE.items():
        p = tmp_path / "heartline" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(code), encoding="utf-8")
    monkeypatch.setenv("HEARTLINE_ROOT", str(tmp_path / "heartline"))
    yield tmp_path / "heartline"
    for m in [m for m in sys.modules if m == "config" or m.startswith(("config.", "core"))]:
        sys.modules.pop(m)
    sys.path[:] = [p for p in sys.path if "heartline" not in p]


def test_heartline_backend_scores_per_turn(heartline):
    from tools.voice.sim.backends import HeartlineBackend, make_backend
    b, note = make_backend()
    assert isinstance(b, HeartlineBackend) and "연결됨" in note
    assert b.start("A_M", "ko", {"title": "인터스텔라"}) == "EP1 인사"
    assert b.character_name() == "서준"
    reply, da, dt, _ = b.user_turn("저는 영화 좋아해요")
    assert reply == "응답:저는 영화 좋아해요" and (da, dt) == (7, 3)
    for _ in range(4):
        b.user_turn("안녕")
    assert b.status().can_transition
    assert "인터스텔라" in b.next_episode()                 # EP2 영화 정보 전달
    for _ in range(10):
        if b.status().can_transition:
            b.next_episode()
        b.user_turn("영화 또 봐요")
    s = b.status()
    assert s.finished and s.total_turn == 15 and b.ending() in ("연인", "친구")


def test_fallback_sample_backend(monkeypatch, tmp_path):
    monkeypatch.setenv("HEARTLINE_ROOT", str(tmp_path / "none"))
    import tools.voice.sim.backends as bk
    monkeypatch.setattr(bk, "find_heartline_root", lambda: None)
    b, note = bk.make_backend()
    assert b.is_sample and "HEARTLINE_ROOT" in note
    assert b.start("B_F", "ko", {})
    reply, da, dt, _ = b.user_turn("여행 좋아해요")
    assert reply and b.status().turn == 1


def test_exports():
    from tools.voice.sim.backends import TurnRow, to_csv, to_srt, to_text
    rows = [TurnRow(1, "npc", "안녕하세요"), TurnRow(1, "user", "반가워요", "voice", 1, 7, 3, 7, 3), TurnRow(1, "npc", "저도요")]
    csv = to_csv(rows)
    assert "반가워요" in csv and "저도요" in csv and "7" in csv
    assert "00:00:00,000" in to_srt(rows, "서준") and "호감 +7" in to_text(rows, "서준")


def test_language_passed_to_team_persona(heartline):
    from tools.voice.sim.backends import make_backend
    b, _ = make_backend()
    b.start("B_F", "en", {})
    assert b.state["persona"]["language"] == "en"


def test_english_guard(monkeypatch, heartline):
    """영어 모드에서 팀 코드가 한국어로 답하면 번역본으로 교체(대화 기록도 교체)"""
    import tools.voice.sim.backends as bk
    monkeypatch.setattr(bk, "ensure_language", lambda t, lang: "Hello there!" if lang == "en" and t.startswith(("EP", "응답")) else t)
    b, _ = bk.make_backend()
    assert b.start("A_M", "en", {}) == "Hello there!"
    reply, *_ = b.user_turn("Hi")
    assert reply == "Hello there!" and b.state["conversation_history"][-1]["character_message"] == "Hello there!"
    assert bk.ensure_language.__name__ == "<lambda>"
