from ui_language import scene_text, tr
import html
import streamlit as st
from uuid import uuid4
from session import S, go, apply, clear_play
from ui_actions import act, call, gamepath
from game_state import load_game
from css.ui00_design import T, uri
from components.ui00_header import header
from components.ui08_score import scores
from components.ui06_scene import scene, portrait, media, scenario_markup
from components.ui07_dialogue import dialog, records
from components.ui07_audio import bgm


def render_transition():
    g, n, ckey = load_game('result')

    # 에피소드 완료 제목 및 점수
    with st.container(key="transition_top"):
        header(tr(f'EP{n} 완료', f'Episode {n} Complete'))
        scores(g)

    # 다음 에피소드 배경 및 설명
    with st.container(key="transition_scene"):

        bg_path = T["backgrounds"][str(n+1)]
        bg_uri = uri(bg_path)

        scene_desc = scenario_markup(scene_text(g, 'next_scene_description'))

        st.html(f"""
            <style>
            .transition-hero-text {{ width:90%; line-height:1.75; font-size:clamp(14px, 1.8vw, 24px); }}
            </style>
            <div class="transition-hero">
                <img src="{bg_uri}" alt="{tr('에피소드 배경', 'Episode background')}">
                <div class="transition-hero-dim"></div>
                <div class="transition-hero-text">
                    {scene_desc}
                </div>
            </div>
        """)

    # 다음 에피소드 이동 버튼
    with st.container(key="transition_buttons"):
        st.html("""
        <style>
        .st-key-transition_buttons button,
        .st-key-next_episode_ui button {
            width:100% !important; min-height:64px !important;
            height:auto !important; border-radius:16px !important;
            margin:0 auto !important;
        }
        .st-key-transition_buttons button p,
        .st-key-next_episode_ui button p {
            font-size:22px !important; font-weight:700 !important;
        }
        </style>
        """)
        _, center, _ = st.columns([1, 1.2, 1])
        with center:
            next_clicked = st.button(tr('다음 EP 보기'), type='primary',
                                     key='next_episode_ui', use_container_width=True)
        if next_clicked:

            key = f"{g['game_id']}:episode:{n}"

            ok, new = act(lambda: call(
                'POST',
                gamepath(g) + '/advance',
                payload={'expected_episode': n, 'language': S.language},
                key=key
            ))

            if ok:
                apply(new)