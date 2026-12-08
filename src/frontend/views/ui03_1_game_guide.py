from pathlib import Path
import re

import streamlit as st
from session import go

FRONTEND_DIR = Path(__file__).resolve().parents[1]


def render():
    try:
        document = (FRONTEND_DIR / "assets" / "03_1_game-guide-final.html").read_text(encoding="utf-8")
        parts = dict(re.findall(
            r"<!-- DG:(header|intro|play|tips) -->\s*(.*?)\s*<!-- /DG:\1 -->",
            document, flags=re.S
        ))
        if set(parts) != {"header", "intro", "play", "tips"}:
            raise ValueError("설명서 영역이 누락되었습니다.")
    except (OSError, ValueError) as error:
        st.error(f"게임 설명서를 불러올 수 없습니다: {error}")
        return

    # CSS는 기존 ui00_design.py의 PAGE_FILES에서 로드한다.
    with st.container(key="heartline_guide"):
        st.html(parts["header"])
        intro, play, tips = st.tabs(["게임 소개", "플레이 방법", "대화 가이드"])
        for tab, key in ((intro, "intro"), (play, "play"), (tips, "tips")):
            with tab:
                st.html(parts[key])

        if st.button("캐릭터 선택하기 →", type="primary",
                     use_container_width=True, key="guide_start"):
            go("characters")
