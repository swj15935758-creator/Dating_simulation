from ui_language import character_name, scene_text, tr
import streamlit as st
from uuid import uuid4
from session import S, go, apply
from ui_actions import act, call, gamepath
from game_state import load_game
from css.ui00_design import T
from components.ui00_header import header
from components.ui08_score import scores
from components.ui06_scene import scene, portrait, scenario_box
from components.ui07_dialogue import records
from components.ui07_audio import bgm, conversation_audio_and_input
def render_game():
    g, n, ckey = load_game('play')
    with st.container(key="game_top"):
        header(f"EP{n} · {scene_text(g, 'episode_name')}")
        with st.container(key='game_scores'):
            scores(g, native=True)
        with st.container(key='game_progress'):
            completed = max(0, min(5, g['current_turn'] - (n - 1) * 5))
            progress_col, count_col = st.columns([9, 1], vertical_alignment="center")
            with progress_col:
                st.progress(completed / 5)
            with count_col:
                st.markdown(f'<div class="hl-turn-count">{completed} / 5</div>', unsafe_allow_html=True)
    # 현재 에피소드 대화 조회
    rows = g['turns']
    current = [
        r for r in rows
        if (r['turn_number'] - 1) // 5 + 1 == n
    ]
    # 최근 AI 응답 또는 오프닝 대사
    reply = (
        current[-1]['ai_response']
        if current
        else g.get('opening_dialogue')
    )
    with st.container(key="game_scene"):
        # 현재 호감도
        affection = g["affection"]
        # 표정 변경 조건
        if affection >= 70:
            emotion = "like"
        elif affection <= 19:
            emotion = "dislike"
        else:
            emotion = "default"
        # 게임 배경 및 캐릭터 이미지 출력
        scene(
            T["backgrounds"][str(n)],
            portrait(ckey, emotion=emotion),
            label=character_name(g),
            dialogue=reply if isinstance(reply, str) else None
        )
        scenario_box(scene_text(g, 'scene_description'))
        bgm(n)

    # 오프닝 대사 생성 실패 처리
    # ==========================================
    if not isinstance(reply, str) or not reply.strip():

        # 에피소드 시작 대사가 없으면 한 번 자동으로 다시 요청 → 캐릭터가 먼저 말을 걸도록
        if not current and S.turn.get('opening_auto_retry') != n:
            S.turn['opening_auto_retry'] = n
            ok_open, new_g = act(
                lambda: call(
                    'POST',
                    gamepath(g) + '/opening',
                    payload={'expected_episode': n, 'language': S.language},
                    key=f"{g['game_id']}:opening-auto:{n}"
                )
            )
            if ok_open and isinstance(new_g, dict) and new_g.get('opening_dialogue'):
                st.rerun()

        st.warning(
            tr('오프닝 대사를 생성하지 못했습니다. 대화 시작 전 다시 시도해 주세요.')
        )
        if st.button(tr('오프닝 재시도')):
            ok_open, _ = act(
                lambda: call(
                    'POST',
                    gamepath(g) + '/opening',
                    payload={'expected_episode': n, 'language': S.language},
                    key=f"{g['game_id']}:opening:{n}"
                )
            )
            if ok_open:
                st.rerun()
        st.stop()

    # 이전 대화 출력
    with st.container(key="game_records"):
        with st.expander(tr('이전 대화')):
            records(rows)
    # ==========================================
    # 사용자 입력 및 대화 전송
    # ==========================================
    with st.container(key="game_input"):
        # 전체 게임 종료 여부
        is_game_finished = (
            g['status'] == 'completed'
        )
        # 현재 에피소드 종료 여부
        is_episode_finished = (
            g['status'] == 'playing'
            and g['current_turn'] == n * 5
        )
        # 에피소드 또는 전체 게임 종료 상태
        is_finished = (
            is_game_finished
            or is_episode_finished
        )
        # 마지막 턴에서는 사용자 입력을 숨기고
        # NPC 음성 재생 기능만 유지
        text, pending, submitted = conversation_audio_and_input(
            g,
            current,
            allow_input=not is_finished
        )
        # ==========================================
        # 마지막 캐릭터 응답 확인 후 화면 이동
        # ==========================================
        if is_finished:
            # 전체 15턴 완료
            if is_game_finished:
                st.success(
                    tr('모든 대화가 완료되었습니다.')
                )
                if st.button(
                    tr('결과 보기'),
                    key='show_ending',
                    type='primary',
                    width='stretch'
                ):
                    S.turn = {}
                    go('ending')
            # EP1 또는 EP2 완료
            else:
                st.success(
                    tr(f'EP{n} 대화가 완료되었습니다.', f'Episode {n} complete.')
                )
                if st.button(
                    tr('다음 에피소드'),
                    key=f'next_episode_{n}',
                    type='primary',
                    width='stretch'
                ):
                    S.turn = {}
                    go('result')
            # 종료 상태에서는 추가 대화 전송 방지
            return
        # ==========================================
        # 확인 / 전송 또는 재시도 버튼 클릭
        # ==========================================
        if submitted:
            text = text.strip()
            # 입력값 검증
            if not 1 <= len(text) <= 200:
                st.error(
                    tr('대화는 1자 이상 200자 이하로 입력해 주세요.')
                )
            else:
                # 신규 대화 요청 생성
                if not pending:
                    pending = {
                        'user_utterance': text,
                        'expected_turn': g['current_turn'] + 1,
                        'request_id': str(uuid4()),
                        'language': S.language
                    }
                    # 요청 실패 시 동일 요청으로 재시도
                    S.turn['pending'] = pending
                # FastAPI 대화 처리 요청
                ok, new = act(
                    lambda: call(
                        'POST',
                        gamepath(g) + '/turns',
                        payload=pending,
                        key=pending['request_id']
                    )
                )
                # 전송 성공 시 게임 상태 반영
                # 마지막 턴이어도 현재 게임 화면 유지
                if ok:
                    apply(new, stay_on_play=True)
