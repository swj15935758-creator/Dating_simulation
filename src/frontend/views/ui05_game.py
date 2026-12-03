import os
import streamlit as st
from uuid import uuid4
from session import S, go, apply, clear_play
from ui_actions import act, call, gamepath
from game_state import load_game
from css.ui00_design import T
from components.ui00_header import header
from components.ui08_score import scores
from components.ui06_scene import scene, portrait, media
from components.ui07_dialogue import dialog, records
from components.ui07_audio import bgm, conversation_audio_and_input


def render_game():
    g, n, ckey = load_game('play')

    with st.container(key="game_top"):
        header(f"EP{n} · {g['episode_name']}")

        with st.container(key='game_scores'):
            scores(g)

        with st.container(key='game_progress'):
            st.progress((g['current_turn'] - (n - 1) * 5) / 5)

    with st.container(key="game_scene"):

        # 현재 호감도
        affection = g["affection"]

        # # 미리보기 모드 전용 테스트
        # if os.getenv("UI_PREVIEW_MODE") == "1":
        #     affection = st.slider(
        #         "표정 변경 테스트",
        #         min_value=0,
        #         max_value=100,
        #         value=int(affection),
        #         key="test_affection"
        #     )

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
            label=g["character_name"]
        )

        # # 개발용 화면 이동
        # if os.getenv("UI_PREVIEW_MODE") == "1":
        #
        #     with st.sidebar:
        #
        #         st.subheader("UI 개발 테스트")
        #
        #         target = st.selectbox(
        #             "이동할 화면",
        #             [
        #                 "EP1 게임 플레이",
        #                 "EP1 완료 화면",
        #                 "EP2 게임 플레이",
        #                 "EP2 완료 화면",
        #                 "EP3 게임 플레이",
        #                 "연인 엔딩",
        #                 "썸 엔딩",
        #                 "친구 엔딩",
        #                 "남남 엔딩"
        #             ],
        #             key="preview_target"
        #         )
        #
        #         targets = {
        #             "EP1 게임 플레이": (1, 0, None, 20),
        #             "EP1 완료 화면": (1, 5, None, 45),
        #             "EP2 게임 플레이": (2, 5, None, 45),
        #             "EP2 완료 화면": (2, 10, None, 70),
        #             "EP3 게임 플레이": (3, 10, None, 70),
        #             "연인 엔딩": (3, 15, "연인 엔딩", 95),
        #             "썸 엔딩": (3, 15, "썸 엔딩", 85),
        #             "친구 엔딩": (3, 15, "친구 엔딩", 75),
        #             "남남 엔딩": (3, 15, "남남 엔딩", 50)
        #         }
        #
        #         if st.button(
        #                 "선택한 화면으로 이동",
        #                 key="preview_jump"
        #         ):
        #             from ui_preview import scene as preview_scene
        #
        #             episode, turn, ending, score = targets[target]
        #
        #             game = S["_preview_games"][g["game_id"]]
        #
        #             game.update({
        #                 "current_episode": episode,
        #                 "current_turn": turn,
        #                 "affection": score,
        #                 "trust": score,
        #                 "status": "completed" if ending else "playing",
        #                 "ending_type": ending,
        #                 "turns": [],
        #                 "user_type": None,
        #                 "user_feedback": None
        #             })
        #
        #             preview_scene(game)
        #             S.pop("test_affection", None)
        #             apply(game)

        st.caption(g['scene_description'])
        bgm(n)

    # ==========================================
    # 현재 에피소드 대화 조회
    # ==========================================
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

    # ==========================================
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
                    payload={'expected_episode': n},
                    key=f"{g['game_id']}:opening-auto:{n}"
                )
            )
            if ok_open and isinstance(new_g, dict) and new_g.get('opening_dialogue'):
                st.rerun()

        st.warning(
            '오프닝 대사를 생성하지 못했습니다. '
            '대화 시작 전 다시 시도해 주세요.'
        )

        if st.button('오프닝 재시도'):
            ok_open, _ = act(
                lambda: call(
                    'POST',
                    gamepath(g) + '/opening',
                    payload={'expected_episode': n},
                    key=f"{g['game_id']}:opening:{n}"
                )
            )

            if ok_open:
                st.rerun()

        st.stop()

    # ==========================================
    # 캐릭터 대사 출력
    # ==========================================
    with st.container(key="game_dialogue"):
        dialog(g['character_name'], reply)

    # 이전 대화 출력
    with st.container(key="game_records"):
        with st.expander('이전 대화'):
            records(rows)

    # 플레이 이력 이동
    if st.button('플레이 이력'):
        S.turn.pop('tts', None)
        S.history = {'return': 'play'}
        go('history')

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
                    '모든 대화가 완료되었습니다.'
                )

                if st.button(
                    '결과 보기',
                    key='show_ending',
                    type='primary',
                    width='stretch'
                ):
                    S.turn = {}
                    go('ending')

            # EP1 또는 EP2 완료
            else:

                st.success(
                    f'EP{n} 대화가 완료되었습니다.'
                )

                if st.button(
                    '다음 에피소드',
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
                    '대화는 1자 이상 200자 이하로 입력해 주세요.'
                )

            else:

                # 신규 대화 요청 생성
                if not pending:

                    pending = {
                        'user_utterance': text,
                        'expected_turn': g['current_turn'] + 1,
                        'request_id': str(uuid4())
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
