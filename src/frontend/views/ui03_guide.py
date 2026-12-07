"""Game guide view for the existing Streamlit app."""

from collections.abc import Callable
from pathlib import Path

import streamlit as st


def render_game_guide(on_start: Callable[[], None]) -> None:
    """Show the guide and call the app's navigation action when Start is clicked."""
    frontend_dir = Path(__file__).resolve().parents[1]
    guide_path = frontend_dir / "assets" / "ui03_guide" / "game-guide-final.html"
    style_dir = frontend_dir / "css"

    try:
        document = guide_path.read_text(encoding="utf-8")
        guide_css = (style_dir / "game-guide-detailed.css").read_text(encoding="utf-8")
        button_css = (style_dir / "game-guide-start.css").read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        st.error(f"게임 설명서 파일을 읽을 수 없어요. 파일 위치와 인코딩을 확인해 주세요. ({error})")
        return

    _, opening_tag, body = document.partition("<body>")
    guide, closing_tag, _ = body.partition("</body>")
    if not opening_tag or not closing_tag:
        st.error("게임 설명서 HTML의 body 영역을 찾을 수 없어요.")
        return

    st.html(f"<style>{guide_css}\n{button_css}</style>\n{guide}")
    st.button("게임 시작", key="guide_start", on_click=on_start)
