
from ui_language import english, character_name, tr, display_score as score_label

import math
import hashlib
import textwrap
import streamlit as st

from session import S
from ui_actions import act, call
from components.ui00_header import header
from components.ui10_history_nav import history_nav
from components.ui11_history_visuals import avatar, esc, fmt
from history_metrics import AXES, character_stats, completed_games, game_points
from urllib.parse import urlencode

import altair as alt
import pandas as pd


# ==========================================
# 1. 대화 성향 레이더 차트
# ==========================================

def radar_svg(values):

    is_english = english()

    # 영어 항목의 좌우 잘림 방지
    width = 640 if is_english else 500
    height = 420 if is_english else 400

    center_x = width / 2
    center_y = height / 2

    radius = 140

    def point(i, r):

        angle = math.pi * 2 * i / 6 - math.pi / 2

        return (
            center_x + math.cos(angle) * r,
            center_y + math.sin(angle) * r
        )

    def poly(radii):

        return ' '.join(
            f'{x:.1f},{y:.1f}'
            for i, r in enumerate(radii)
            for x, y in [point(i, r)]
        )

    items = [
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" '
        f'role="img" '
        f'aria-label="{esc(tr("대화 성향 레이더 차트", "Conversation style radar chart"))}">'
    ]

    # ======================================
    # 배경 눈금
    # ======================================

    for level in (25, 50, 75, 100):

        items.append(
            f'<polygon points="{poly([level * 1.4] * 6)}" '
            f'fill="none" '
            f'stroke="#dfd0d9" '
            f'stroke-width="1.2"/>'
        )

    # ======================================
    # 지표별 축 및 항목명
    # ======================================

    for i, (_, label) in enumerate(AXES):

        x, y = point(i, radius)

        items.append(
            f'<line x1="{center_x}" y1="{center_y}" '
            f'x2="{x}" y2="{y}" '
            f'stroke="#dfd0d9"/>'
        )

        label_text = tr(label)
        score_text = str(score_label(values[i]))

        # ----------------------------------
        # 영어 모드
        # ----------------------------------

        if is_english:

            # 영문 항목명 자동 줄바꿈
            lines = textwrap.wrap(
                label_text,
                width=16,
                break_long_words=True,
                break_on_hyphens=False,
            ) or [label_text]

            # 상단 항목
            if i == 0:

                lx = center_x
                ly = 24
                anchor = "middle"

            # 하단 항목
            elif i == 3:

                lx = center_x
                ly = 373
                anchor = "middle"

            # 오른쪽 항목
            elif i in (1, 2):

                lx = x + 15
                ly = y - len(lines) * 8
                anchor = "start"

            # 왼쪽 항목
            else:

                lx = x - 15
                ly = y - len(lines) * 8
                anchor = "end"

            items.append(
                f'<text x="{lx:.1f}" y="{ly:.1f}" '
                f'text-anchor="{anchor}" '
                f'font-family="Pretendard, Arial, sans-serif" '
                f'font-size="15" '
                f'font-weight="700" '
                f'fill="#913653">'
            )

            # 영문 항목명 여러 줄 표시
            for line_index, line in enumerate(lines):

                dy = 0 if line_index == 0 else 17

                items.append(
                    f'<tspan x="{lx:.1f}" dy="{dy}">'
                    f'{esc(line)}'
                    f'</tspan>'
                )

            # 점수는 마지막 줄에 별도로 표시
            items.append(
                f'<tspan x="{lx:.1f}" dy="18" '
                f'font-size="15" font-weight="700">'
                f'{esc(score_text)}'
                f'</tspan>'
            )

            items.append('</text>')

        # ----------------------------------
        # 한국어 모드 - 기존 방식 유지
        # ----------------------------------

        else:

            lx, ly = point(i, 177)

            items.append(
                f'<text x="{lx}" y="{ly}" '
                f'text-anchor="middle" '
                f'font-family="Pretendard, Malgun Gothic, sans-serif" '
                f'font-size="16" '
                f'font-weight="700" '
                f'fill="#913653">'
                f'{esc(label_text)} {esc(score_text)}'
                f'</text>'
            )

    # ======================================
    # 실제 대화 성향 점수
    # ======================================

    items.append(
        f'<polygon points="{poly([v * 1.4 for v in values])}" '
        f'fill="#d45d91" '
        f'fill-opacity=".22" '
        f'stroke="#913653" '
        f'stroke-width="2.5"/>'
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
# 2. 게임별 호감도·신뢰도 변화
# ==========================================

def render_game_chart(games):
    """Each completed game contributes exactly one final score pair."""

    points = game_points(games)

    if not points:
        return

    frame = pd.DataFrame(points).rename(
        columns={
            k: tr(k)
            for k in ('회차', '호감도', '신뢰도')
        }
    ).melt(
        id_vars=tr('회차'),
        var_name=tr('지표'),
        value_name=tr('점수')
    )

    chart = alt.Chart(frame).mark_line(
        point=True,
        strokeWidth=3
    ).encode(
        x=alt.X(
            tr('회차') + ':Q',
            title=tr('플레이 회차'),
            axis=alt.Axis(
                tickMinStep=1,
                format='d'
            )
        ),
        y=alt.Y(
            tr('점수') + ':Q',
            title=tr('점수 (100점 만점)'),
            scale=alt.Scale(domain=[0, 100])
        ),
        color=alt.Color(
            tr('지표') + ':N',
            scale=alt.Scale(
                domain=[
                    tr('호감도'),
                    tr('신뢰도')
                ],
                range=[
                    '#D45D91',
                    '#7666AE'
                ]
            ),
            legend=alt.Legend(
                orient='top',
                title=None
            )
        ),
        tooltip=[
            tr('회차') + ':Q',
            tr('지표') + ':N',
            tr('점수') + ':Q'
        ]
    ).properties(
        height=300
    ).configure_view(
        stroke=None
    )

    with st.container(
        key='character_game_chart',
        border=True
    ):

        st.subheader(
            tr('게임별 호감도·신뢰도 변화')
        )

        st.caption(
            tr('오래된 게임부터 · 각 게임의 최종 점수')
        )

        st.altair_chart(
            chart,
            use_container_width=True
        )


# ==========================================
# 3. 캐릭터별 전적
# ==========================================

def render_character_table(games, selected):

    st.subheader(tr('캐릭터별 전적'))

    widths = [2.1, 1, 1.1, 1.5, 1.2]

    with st.container(
        key='character_stats_table',
        border=True
    ):

        with st.container(
            key='character_stats_header'
        ):

            for col, label in zip(
                st.columns(widths),
                [
                    tr(label)
                    for label in [
                        '캐릭터',
                        '플레이 수',
                        '연인 비율',
                        '평균 종합점수',
                        '분석'
                    ]
                ]
            ):

                with col:

                    st.html(
                        '<div class="history-heading">'
                        + esc(label)
                        + '</div>'
                    )

        for i, row in enumerate(character_stats(games)):

            cid = str(row['character_id'])

            with st.container(
                key=f'character_stats_row_{i%2}_{i}'
            ):

                cols = st.columns(
                    widths,
                    vertical_alignment='center'
                )

                with cols[0]:

                    st.html(
                        '<div class="history-character-cell">'
                        + avatar(row['latest'], True)
                        + '<strong>'
                        + esc(character_name(row['latest']))
                        + '</strong></div>'
                    )

                for col, value in zip(
                    cols[1:4],
                    [
                        f"{row['count']}{tr('회')}",
                        fmt(row['lover_rate'], '%'),
                        score_label(row['composite'])
                    ]
                ):

                    with col:

                        st.html(
                            '<div class="history-cell">'
                            + esc(value)
                            + '</div>'
                        )

                with cols[-1]:

                    if st.button(
                        tr('분석 보기'),
                        key=f'character_analysis_{cid}',
                        type='primary' if selected == cid else 'secondary',
                        disabled=selected == cid,
                        use_container_width=True
                    ):

                        S.history['analysis_character_id'] = cid

                        st.rerun()


# ==========================================
# 4. AI 대화 분석 메인 화면
# ==========================================

def render_history_analysis():

    header(tr('AI 대화 분석'))

    history_nav('history_analysis')

    ok, games = act(
        lambda: call('GET', '/games')
    )

    if not ok:
        return

    games = completed_games(games)

    if not games:

        st.info(tr('완료 게임이 없습니다.'))

        return

    selected = S.history.get(
        'analysis_character_id'
    )

    scoped = [
        g
        for g in games
        if str(g.get('character_id')) == selected
    ] if selected else games

    if not scoped:

        selected = None

        S.history.pop(
            'analysis_character_id',
            None
        )

        scoped = games

    name = (
        character_name(scoped[0])
        if selected else None
    )

    if selected:

        left, right = st.columns([2, 1])

        with left:

            st.subheader(
                tr(
                    f'{name} 전체 플레이 분석',
                    f'All Games with {name}'
                )
            )

        with right:

            if st.button(
                tr('전체 분석으로 돌아가기'),
                use_container_width=True,
                key='history_analysis_reset'
            ):

                S.history.pop(
                    'analysis_character_id',
                    None
                )

                st.rerun()

    path = '/games/history/analysis' + (
        '?' + urlencode({
            'character_id': selected
        })
        if selected else ''
    )

    ok, data = act(
        lambda: call('GET', path)
    )

    if (
        ok
        and data.get('turn_count')
        and all(
            data.get(k) is not None
            for k, _ in AXES
        )
    ):

        values = [
            max(
                0,
                min(100, float(data[k]) * 100)
            )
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

        good = (
            '상대의 취향을 잘 반영해요.',
            '상대의 감정에 잘 공감해요.',
            '상대에게 관심을 잘 표현해요.',
            '자신의 생각을 솔직하게 표현해요.',
            '대화 흐름을 잘 이어가요.',
            '상대가 불편한 주제를 존중해요.'
        )

        tips = (
            '상대 취향에 관해 질문해 보세요.',
            '상대의 말에 공감하거나 확인해 보세요.',
            '후속 질문으로 관심을 표현해 보세요.',
            '자신의 생각을 솔직히 전달해 보세요.',
            '직전 대화의 주제를 이어 가 보세요.',
            '상대가 불편해하는 주제를 존중해 보세요.'
        )

        # ==================================
        # 레이더 차트 및 분석 피드백
        # ==================================

        with st.container(
            key='analysis_main_card',
            border=True
        ):

            left, right = st.columns(
                [1.1, 1],
                gap='large',
                vertical_alignment='center'
            )

            with left:

                st.subheader(
                    tr('대화 성향 분석')
                )

                st.image(
                    radar_svg(values),
                    use_container_width=True
                )

            with right:

                st.html(
                    f'<div class="analysis-feedback">'
                    f'<div class="analysis-tip good">'
                    f'<h3>{tr("잘한 대화")}</h3>'
                    f'<strong>'
                    f'{esc(tr(AXES[high][1]))} · '
                    f'{score_label(values[high])}'
                    f'</strong>'
                    f'<p>{esc(tr(good[high]))}</p>'
                    f'</div>'
                    f'<div class="analysis-tip improve">'
                    f'<h3>{tr("개선할 대화")}</h3>'
                    f'<strong>'
                    f'{esc(tr(AXES[low][1]))} · '
                    f'{score_label(values[low])}'
                    f'</strong>'
                    f'<p>{esc(tr(tips[low]))}</p>'
                    f'</div>'
                    f'<small>'
                    f'{tr("게임 내 상대적인 평가이며 실제 성격 진단이 아닙니다.")}'
                    f'</small></div>'
                )

        # ==================================
        # 종합 분석 캐시
        # ==================================

        fingerprint = hashlib.sha256(
            repr((scoped, data)).encode()
        ).hexdigest()

        cache_key = (
            (S.user or {}).get('user_id'),
            selected,
            fingerprint,
            S.get('language', 'ko')
        )

        cache = S.get(
            'history_scoped_cache_v2',
            {}
        )

        with st.container(
            key='overall_analysis_card',
            border=True
        ):

            st.markdown(
                '### ' + (
                    tr(
                        f'{name} 전체 플레이 종합 분석',
                        f'Overall Analysis with {name}'
                    )
                    if selected
                    else tr('전체 플레이 종합 분석')
                )
            )

            st.caption(
                tr(
                    f"완료 게임 {len(scoped)}회 · 총 {data['turn_count']}턴 기준",
                    f"{len(scoped)} completed games · {data['turn_count']} total turns"
                )
            )

            refresh = st.button(
                tr('종합 분석 다시 생성')
                if cache.get(cache_key)
                else tr('종합 분석 생성'),
                key='overall_analysis_refresh'
            )

            if refresh or cache_key not in cache:

                analysis_path = (
                    path
                    + ('&' if '?' in path else '?')
                    + urlencode({
                        'language': S.get(
                            'language',
                            'ko'
                        )
                    })
                )

                success, result = act(
                    lambda: call(
                        'POST',
                        analysis_path
                    )
                )

                cache[cache_key] = (
                    result if success else None
                )

                S.history_scoped_cache_v2 = cache

            result = cache.get(cache_key)

            if result:

                st.html(
                    '<div style="'
                    'background:#FBF6F8;'
                    'border-radius:12px;'
                    'padding:20px;'
                    'font-size:17px;'
                    'line-height:1.9;'
                    'white-space:pre-wrap;'
                    'overflow-wrap:anywhere;">'
                    + esc(result['summary'])
                    + '</div>'
                )

            else:

                st.info(
                    tr(
                        '종합 분석 결과가 없습니다. 다시 생성할 수 있습니다.'
                    )
                )

    elif ok:

        st.info(
            tr('저장된 대화 분석 데이터가 부족합니다.')
        )

    # 캐릭터별 게임 점수 변화
    if selected:

        render_game_chart(scoped)

    # 캐릭터별 전적
    render_character_table(games, selected)
