import html
from pathlib import Path
import streamlit as st
from css.design import T, asset, uri

def scene(background, character=None, label='이미지 준비 영역'):
    bg, ch = uri(background), uri(character)
    style = f'background-image:url({bg})' if bg else f'background:linear-gradient(135deg,{T["primary"]},{T["accent"]})'
    body = f'<img src="{ch}" alt="캐릭터">' if ch else f'<span class="hl-placeholder">{html.escape(label)}</span>'
    st.markdown(f'<div class="hl-scene" style="{style}">{body}</div>',unsafe_allow_html=True)


def profile(cid):
    return T['profiles'][cid]


def portrait(cid, emotion='neutral'):
    original = T['characters'][cid]
    p = Path(original)
    stem = p.stem.removesuffix('_default')
    variant = str(p.with_name(f'{stem}_{emotion}{p.suffix}'))
    return variant if asset(variant).is_file() else original


def media(path):
    p = asset(path)
    if p and p.is_file():
        if p.suffix.lower() in {'.mp4','.webm'}: st.video(str(p))
        else: st.image(str(p),use_container_width=True)
    else: st.caption('미디어 파일 준비 영역')

