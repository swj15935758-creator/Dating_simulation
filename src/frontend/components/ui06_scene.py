from ui_language import tr
import html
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
