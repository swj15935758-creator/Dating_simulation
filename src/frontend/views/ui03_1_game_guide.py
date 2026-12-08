from pathlib import Path
import html
import re

import streamlit as st
from session import S, go
from css.ui00_design import T, uri

FRONTEND_DIR = Path(__file__).resolve().parents[1]


TEXT = {
    "ko": {"welcome": "{name}님 환영합니다!", "guest": "사용자",
           "intro": "게임 소개", "close": "소개 닫기", "start": "게임 시작",
           "play": "플레이 방법", "tips": "대화 가이드",
           "error": "게임 설명서를 불러올 수 없습니다"},
    "en": {"welcome": "Welcome, {name}!", "guest": "Player",
           "intro": "Game Guide", "close": "Close Guide", "start": "Start Game",
           "play": "How to Play", "tips": "Conversation Tips",
           "error": "Unable to load the game guide"},
}


def render():
    language = S.get("language", "ko")
    locked = bool(S.get("start_request") or (S.game and S.game.get("status") == "playing"))

    with st.container(key="heartline_guide"):
        with st.container(key="guide_language"):
            # 세션의 기존 게임 언어를 그대로 사용
            selected = st.radio(
                "Language", ["ko", "en"],
                index=1 if language == "en" else 0,
                format_func=lambda value: "한국어" if value == "ko" else "English",
                horizontal=True, label_visibility="collapsed",
                key="guide_language_choice", disabled=locked,
            )
            if not locked and selected != language:
                S.language = selected
                st.rerun()

        labels = TEXT.get(language, TEXT["ko"])
        user_name = html.escape(str((S.get("user") or {}).get("name") or labels["guest"]))
        logo_src = uri(T.get("logo") or "assets/logo.png")
        is_open = S.get("guide_intro_open", False)

        with st.container(key="guide_welcome"):
            if logo_src:
                st.html(f'<div class="guide-logo"><img src="{logo_src}" alt="HEARTLINE"></div>')
            else:
                st.html('<div class="guide-logo-text">HEARTLINE</div>')

            welcome = labels["welcome"].format(name=user_name)
            st.html(f'<div class="guide-welcome-title">{welcome}</div>')

            with st.container(key="guide_menu"):
                left, right = st.columns([1, 1])
                with left:
                    if st.button(labels["close"] if is_open else labels["intro"],
                                 key="guide_intro_btn", use_container_width=True):
                        S["guide_intro_open"] = not is_open
                        st.rerun()
                with right:
                    if st.button(labels["start"], key="guide_start",
                                 type="primary", use_container_width=True):
                        S.pop("guide_intro_open", None)
                        go("characters")

        if not is_open:
            return

        filename = ("03_1_game-guide-final_en.html" if language == "en"
                    else "03_1_game-guide-final.html")
        try:
            document = (FRONTEND_DIR / "assets" / filename).read_text(encoding="utf-8")
            parts = dict(re.findall(
                r'<!-- DG:(header|intro|play|tips) -->\s*(.*?)\s*<!-- /DG:\1 -->',
                document, flags=re.S
            ))
            if set(parts) != {"header", "intro", "play", "tips"}:
                raise ValueError("Missing guide sections")
        except (OSError, ValueError) as error:
            st.error(f'{labels["error"]}: {error}')
            return

        with st.container(key="guide_details"):
            st.html(parts["header"])
            intro, play, tips = st.tabs([labels["intro"], labels["play"], labels["tips"]])
            for tab, key in ((intro, "intro"), (play, "play"), (tips, "tips")):
                with tab:
                    st.html(parts[key])
