from ui_language import tr
import html
import re
from pathlib import Path
import streamlit as st

from css.ui00_design import T, asset, uri


def scene(background, character=None, label=None, dialogue=None):
    label = label if label is not None else tr("이미지 준비 영역")
    bg = uri(background)
    ch = uri(character)

    if bg:
        style = f"background-image:url({bg})"
    else:
        style = f'background:linear-gradient(135deg,{T["primary"]},{T["accent"]})'

    if ch:
        body = f'<img src="{ch}" alt="{tr("캐릭터")}">'
    else:
        body = f'<span class="hl-placeholder">{html.escape(label)}</span>'

    if isinstance(dialogue, str) and dialogue.strip():
        body += (
            '<div class="hl-scene-dialogue">'
            f'<div class="hl-scene-speaker">{html.escape(str(label))}</div>'
            f'<div class="hl-scene-reply" tabindex="0">{html.escape(dialogue)}</div>'
            '</div>'
        )

    st.markdown(
        f'<div class="hl-scene" style="{style}">{body}</div>',
        unsafe_allow_html=True
    )


def profile(cid):
    return T["profiles"].get(cid)


def portrait(cid, emotion="neutral"):
    original = T["characters"][cid]

    p = Path(original)
    stem = p.stem.removesuffix("_default")
    variant = str(p.with_name(f"{stem}_{emotion}{p.suffix}"))

    if asset(variant).is_file():
        return variant

    return original


def media(path):
    p = asset(path)

    if p and p.is_file():
        if p.suffix.lower() in {".mp4", ".webm"}:
            st.video(str(p))
        else:
            st.image(str(p), use_container_width=True)
    else:
        st.caption(tr('미디어 파일 준비 영역'))


def scenario_lines(description):
    """Format scenario text for display without changing the game data."""
    text = str(description or "").strip()
    return [line.strip() for line in re.split(r"(?<=[.!?])\s+|\n+", text) if line.strip()]


def scenario_markup(description):
    return "<br>".join(html.escape(line) for line in scenario_lines(description))


def scenario_box(description):
    content = scenario_markup(description)
    if not content:
        return
    st.html(f"""
        <style>
        .game-scenario-box {{
            width:100%; box-sizing:border-box;
            margin:12px auto 16px; padding:16px 24px;
            background:#ffffff; border:1px solid #e7d5dc;
            border-radius:18px; text-align:center;
        }}
        .game-scenario-title {{
            display:flex; justify-content:center; align-items:center;
            gap:14px; margin-bottom:8px; color:#963c58;
            font-size:14px; font-weight:700; letter-spacing:3px;
        }}
        .game-scenario-title::before, .game-scenario-title::after {{
            content:""; width:35px; height:1px; background:#d5a4b5;
        }}
        .game-scenario-text {{
            color:#64535c; font-size:16px; line-height:1.4 !important;
            text-align:center; overflow-wrap:anywhere;
        }}
        </style>
        <div class="game-scenario-box">
            <div class="game-scenario-title">SCENARIO</div>
            <div class="game-scenario-text">{content}</div>
        </div>
    """)
