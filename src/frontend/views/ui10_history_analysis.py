
import math
import hashlib
import streamlit as st

from session import S
from ui_actions import act, call
from components.ui00_header import header
from components.ui10_history_nav import history_nav
from components.ui11_history_visuals import avatar, esc, fmt
from history_metrics import AXES, character_stats, completed_games


# ==========================================
# 1. 대화 성향 레이더 차트
# ==========================================

def radar_svg(values):

    def point(i, r):
        angle = math.pi * 2 * i / 6 - math.pi / 2

        return (
            250 + math.cos(angle) * r,
            200 + math.sin(angle) * r
        )

    def poly(radii):
        return ' '.join(
            f'{x:.1f},{y:.1f}'
            for i, r in enumerate(radii)
            for x, y in [point(i, r)]
        )

    # SVG 크기를 명시하여 이미지 렌더링 오류 방지
    items = [
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'viewBox="0 0 500 400" '
        'width="500" height="400" '
        'role="img" aria-label="대화 성향 레이더 차트">'
    ]

    # 배경 눈금
    for level in (25, 50, 75, 100):

        items.append(
            f'<polygon points="{poly([level * 1.4] * 6)}" '
            f'fill="none" stroke="#dfd0d9" stroke-width="1.2"/>'
        )

    # 지표별 축
    for i, (_, label) in enumerate(AXES):

        x, y = point(i, 140)
        lx, ly = point(i, 177)

        items.append(
            f'<line x1="250" y1="200" '
            f'x2="{x}" y2="{y}" '
            f'stroke="#dfd0d9"/>'
        )

        items.append(
            f'<text x="{lx}" y="{ly}" '
            f'text-anchor="middle" '
            f'font-family="Pretendard, Malgun Gothic, sans-serif" '
            f'font-size="16" font-weight="700" '
            f'fill="#913653">'
            f'{esc(label)} {values[i]:.0f}'
            f'</text>'
        )

    # 실제 대화 성향 점수
    items.append(
        f'<polygon points="{poly([v * 1.4 for v in values])}" '
        f'fill="#d45d91" fill-opacity=".22" '
        f'stroke="#913653" stroke-width="2.5"/>'
    )

    # 지표별 점 표시
    for i, v in enumerate(values):

        x, y = point(i, v * 1.4)

        items.append(
            f'<circle cx="{x}" cy="{y}" '
            f'r="4" fill="#913653"/>'
        )

    return ''.join(items) + '</svg>'


# ==========================================
# 2. AI 대화 분석 화면
# ==========================================

def render_history_analysis():

    header('AI 대화 분석')
    history_nav('history_analysis')

    # 전체 완료 게임 분석 특징값 조회
    ok, data = act(
        lambda: call('GET', '/games/history/analysis')
    )

    if not ok:
        return

    if not data.get('turn_count'):
        st.info('완료 게임이 없습니다.')
        return

    if any(data.get(k) is None for k, _ in AXES):
        st.info('분석 특징값이 저장된 게임이 부족합니다.')
        return

    # 전체 플레이 기록 조회
    ok, games = act(
        lambda: call('GET', '/games')
    )

    if not ok:
        return

    games = completed_games(games)

    # 분석값 0~100점 환산
    values = [
        max(0, min(100, float(data[k]) * 100))
        for k, _ in AXES
    ]

    high = max(
        range(6),
        key=values.__getitem__
    )

    low = min(
        range(6),
        key=values.__getitem__
    )

    tips = (
        '상대 취향에 관해 질문해 보세요.',
        '상대의 말에 공감하거나 확인해 보세요.',
        '후속 질문으로 관심을 표현해 보세요.',
        '자신의 생각을 솔직히 전달해 보세요.',
        '직전 대화의 주제를 이어 가 보세요.',
        '상대가 불편해하는 주제를 존중해 보세요.'
    )

    # ==========================================
    # 3. 대화 성향 및 피드백 카드
    # ==========================================

    with st.container(
        key='analysis_main_card',
        border=True
    ):

        left, right = st.columns(
            [1.1, 1],
            gap='large',
            vertical_alignment='center'
        )

        # 왼쪽: 레이더 차트
        with left:

            st.subheader('대화 성향 분석')

            # st.html 내부에 SVG를 넣지 않고
            # st.image를 사용하여 직접 렌더링
            st.image(
                radar_svg(values),
                use_container_width=True
            )

        # 오른쪽: 대화 분석 피드백
        with right:

            st.html(
                f"""
                <div class="analysis-feedback">

                    <div class="analysis-tip good">

                        <h3>잘한 대화</h3>

                        <strong>
                            {esc(AXES[high][1])}
                            · {values[high]:.0f}점
                        </strong>

                        <p>
                            전체 완료 게임에서
                            상대적으로 높게 평가된 지표입니다.
                        </p>

                    </div>

                    <div class="analysis-tip improve">

                        <h3>개선할 대화</h3>

                        <strong>
                            {esc(AXES[low][1])}
                            · {values[low]:.0f}점
                        </strong>

                        <p>
                            {esc(tips[low])}
                        </p>

                    </div>

                    <small>
                        게임 내 분석 지표이며
                        실제 성격 진단이 아닙니다.
                    </small>

                </div>
                """
            )

    # ==========================================
    # 4. 전체 플레이 종합 분석 (LLM)
    # ==========================================

    # 완료 게임 및 저장된 분석이 변경되면
    # 기존 종합 분석 캐시를 갱신
    fingerprint = hashlib.sha256(
        repr([
            (
                g.get('game_id'),
                g.get('user_type'),
                g.get('completed_at')
            )
            for g in games
        ]).encode()
    ).hexdigest()

    cache_key = (
        (S.user or {}).get('user_id'),
        fingerprint
    )

    cache = S.get(
        'history_overall_cache',
        {}
    )

    with st.container(
        key='overall_analysis_card',
        border=True
    ):

        st.markdown(
            '### 전체 플레이 종합 분석 (LLM)'
        )

        st.caption(
            f"완료 게임 {len(games)}회"
            f" · 총 {data['turn_count']}턴 기준"
        )

        refresh = st.button(
            '종합 분석 다시 생성'
            if cache.get('key') == cache_key
            and cache.get('result')
            else '전체 플레이 종합 분석 생성',
            key='overall_analysis_refresh'
        )

        # 기존 결과가 없거나 완료 게임이 달라진 경우 재분석
        if refresh or cache.get('key') != cache_key:

            ok, result = act(
                lambda: call(
                    'POST',
                    '/games/history/analysis'
                )
            )

            cache = {
                'key': cache_key,
                'result': result if ok else None
            }

            S.history_overall_cache = cache

        result = cache.get('result')

        if result:

            st.caption(
                f"분석 시점: 완료 게임 "
                f"{result['game_count']}회"
                f" · 총 {result['turn_count']}턴"
            )

            # 기존 st.text 대신 일반 텍스트 카드로 표시
            # 전체 문장이 자연스럽게 줄바꿈되도록 처리
            st.html(
                f"""
                <div style="
                    background: #FBF6F8;
                    border-radius: 12px;
                    padding: 20px;
                    font-family: Pretendard, Malgun Gothic, sans-serif;
                    font-size: 17px;
                    line-height: 1.9;
                    color: #402C35;
                    white-space: pre-wrap;
                    overflow-wrap: anywhere;
                ">{esc(result['summary'])}</div>
                """
            )

            st.caption(
                f"전체 특징값 평균 및 저장된 개별 분석 "
                f"{result.get('used_summary_count', 0)}건을 "
                f"사용했습니다."
            )

            if (
                result.get('saved_summary_count', 0)
                > result.get('used_summary_count', 0)
            ):

                st.caption(
                    '개별 분석 문구는 최근 50건까지 반영하며, '
                    '지표 자체는 전체 완료 게임을 집계합니다.'
                )

        else:

            st.info(
                '종합 분석 결과가 없습니다. '
                '다시 생성할 수 있습니다.'
            )

    # ==========================================
    # 5. 캐릭터별 전적
    # ==========================================

    st.subheader('캐릭터별 전적')

    with st.container(
        key='character_stats_table',
        border=True
    ):

        widths = [2.2, 1, 1.1, 1.2, 1.2]

        # 테이블 헤더
        with st.container(
            key='character_stats_header'
        ):

            labels = [
                '캐릭터',
                '플레이 수',
                '연인 비율',
                '평균 호감도',
                '평균 신뢰도'
            ]

            for col, label in zip(
                st.columns(widths),
                labels
            ):

                with col:

                    st.html(
                        '<div class="history-heading">'
                        + esc(label)
                        + '</div>'
                    )

        # 캐릭터별 통계
        for i, r in enumerate(character_stats(games)):

            with st.container(
                key=f'character_stats_row_{i % 2}_{i}'
            ):

                cols = st.columns(
                    widths,
                    vertical_alignment='center'
                )

                # 캐릭터 사진 및 이름
                with cols[0]:

                    st.html(
                        '<div class="history-character-cell">'
                        + avatar(r['latest'] or {}, True)
                        + '<strong>'
                        + esc(r['character'])
                        + '</strong></div>'
                    )

                # 캐릭터별 누적 플레이 지표
                row_values = [
                    r['count'],
                    fmt(r['lover_rate'], '%'),
                    fmt(r['affection'], '점'),
                    fmt(r['trust'], '점')
                ]

                for col, value in zip(
                    cols[1:],
                    row_values
                ):

                    with col:

                        st.html(
                            '<div class="history-cell">'
                            + esc(value)
                            + '</div>'
                        )
