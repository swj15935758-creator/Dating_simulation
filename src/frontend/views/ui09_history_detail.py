
import re
import streamlit as st
import pandas as pd
import altair as alt

from session import S, go
from ui_actions import act, call, gamepath
from components.ui00_header import header
from components.ui07_dialogue import records
from components.ui11_history_visuals import avatar, esc
from views.ui08_history import date_label, character_label
from history_metrics import score_points, extremes, score_label, composite_score


# ==========================================
# 1. 대화 유형 분석 결과 분리
# ==========================================

def split_analysis(value):

    text = str(value).strip()

    text = re.sub(
        r'^\[UI 테스트\]\s*',
        '',
        text
    )

    # 명시적인 유형 제목이 존재하는 경우에만 분리
    match = re.match(
        r'^([^\n.!?]{1,35}?(?:유형|소통가|대화가))'
        r'(?=\s*[:：·\-\n.]|$)'
        r'\s*[:：·\-.]?\s*(.*)$',
        text,
        re.S
    )

    if match:

        title, body = match.groups()

        if not title.endswith('유형'):
            title += ' 유형'

        return (
            title,
            body or '별도로 저장된 분석 설명이 없습니다.'
        )

    return '대화 유형 분석', text


# ==========================================
# 2. 플레이 상세 상단 요약 카드
# ==========================================

def render_detail_summary(g):

    name = character_label(g)

    date = date_label(
        g.get('completed_at') or g.get('started_at'),
        True
    )

    ending = g.get('ending_type') or '진행 중'


    st.html(
        f"""
        <div class="history-detail-panel">

            <div class="history-detail-hero">

                <div class="history-detail-profile">
                    {avatar(g)}
                </div>

                <div class="history-detail-info">

                    <div class="history-detail-name">
                        {esc(name)}와의 플레이
                    </div>

                    <div class="history-detail-meta">
                        {esc(date)}
                        · {esc(g.get('current_turn', '—'))}턴
                        · {esc({"ko":"한국어","en":"영어"}.get(g.get("language"),"미확인"))}
                    </div>

                    <div class="history-detail-ending">
                        {esc(ending)}
                    </div>

                </div>

                <div class="history-detail-scores">

                    <div class="history-detail-score affection">

                        <span>최종 호감도</span>

                        <strong>{esc(score_label(g.get("affection")))}</strong>

                    </div>

                    <div class="history-detail-score trust">

                        <span>최종 신뢰도</span>

                        <strong>{esc(score_label(g.get("trust")))}</strong>

                    </div>

                    <div class="history-detail-score composite">
                        <span>최종 종합점수</span>
                        <strong>{esc(score_label(composite_score(g.get("affection"),g.get("trust"))))}</strong>
                    </div>

                </div>

            </div>

        </div>
        """
    )


# ==========================================
# 3. 턴별 점수 변화 그래프
# ==========================================

def render_score_chart(points):

    frame = pd.DataFrame(points).melt(
        id_vars='turn',
        var_name='지표',
        value_name='점수'
    )

    # 에피소드별 그래프 배경색
    episodes = pd.DataFrame([
        {
            'episode': 'EP1',
            'start': 0,
            'end': 5,
            'bottom': 0,
            'top': 100,
            'color': '#F9E4EE'
        },
        {
            'episode': 'EP2',
            'start': 5,
            'end': 10,
            'bottom': 0,
            'top': 100,
            'color': '#EEE7FA'
        },
        {
            'episode': 'EP3',
            'start': 10,
            'end': 15,
            'bottom': 0,
            'top': 100,
            'color': '#F9E4EE'
        }
    ])

    # 에피소드 배경 영역
    background = alt.Chart(episodes).mark_rect(
        opacity=0.65
    ).encode(

        x=alt.X(
            'start:Q',
            scale=alt.Scale(domain=[0, 15])
        ),

        x2='end:Q',

        y=alt.Y(
            'bottom:Q',
            scale=alt.Scale(domain=[0, 100])
        ),

        y2='top:Q',

        color=alt.Color(
            'color:N',
            scale=None,
            legend=None
        )
    )

    # 에피소드 제목 위치
    episode_labels = pd.DataFrame([
        {'episode': 'EP1', 'turn': 2.5, 'score': 95},
        {'episode': 'EP2', 'turn': 7.5, 'score': 95},
        {'episode': 'EP3', 'turn': 12.5, 'score': 95}
    ])

    labels = alt.Chart(episode_labels).mark_text(
        fontSize=15,
        fontWeight='bold',
        color='#806774'
    ).encode(

        x=alt.X(
            'turn:Q',
            scale=alt.Scale(domain=[0, 15])
        ),

        y=alt.Y(
            'score:Q',
            scale=alt.Scale(domain=[0, 100])
        ),

        text='episode:N'
    )

    # 실제 호감도 및 신뢰도 변화
    lines = alt.Chart(frame).mark_line(
        point=alt.OverlayMarkDef(
            filled=True,
            size=65
        ),
        strokeWidth=3
    ).encode(

        x=alt.X(
            'turn:Q',
            title='턴',
            scale=alt.Scale(domain=[0, 15]),
            axis=alt.Axis(
                values=list(range(16)),
                labelFontSize=13,
                titleFontSize=14
            )
        ),

        y=alt.Y(
            '점수:Q',
            title='점수',
            scale=alt.Scale(domain=[0, 100]),
            axis=alt.Axis(
                values=[0, 20, 40, 60, 80, 100],
                labelFontSize=13,
                titleFontSize=14
            )
        ),

        color=alt.Color(
            '지표:N',
            scale=alt.Scale(
                domain=['호감도', '신뢰도'],
                range=['#D45D91', '#7666AE']
            ),
            legend=alt.Legend(
                orient='top',
                title=None,
                labelFontSize=14
            )
        ),

        tooltip=[
            alt.Tooltip(
                'turn:Q',
                title='턴'
            ),
            alt.Tooltip(
                '지표:N',
                title='지표'
            ),
            alt.Tooltip(
                '점수:Q',
                title='점수'
            )
        ]
    )

    # 에피소드 배경 + 제목 + 점수 그래프
    chart = alt.layer(
        background,
        labels,
        lines
    ).resolve_scale(
        color='independent'
    ).properties(
        height=350
    ).configure_view(
        stroke=None
    ).configure(
        background='transparent'
    )

    st.altair_chart(
        chart,
        use_container_width=True
    )


# ==========================================
# 4. 최고 상승 및 최대 하락
# ==========================================

def render_extreme_cards(points):

    up, down = extremes(points)

    def get_value(value):

        if value is None:
            return '없음', '해당 기록이 없습니다.'

        change, turn, metric = value

        return (
            f'{change:+d}점',
            f'{turn}턴 · {metric}'
        )

    up_score, up_text = get_value(up)
    down_score, down_text = get_value(down)

    st.html(
        f"""
        <div class="history-extreme-grid">

            <div class="history-extreme-card up">

                <span>↗ 최고 상승 턴</span>

                <strong>{esc(up_score)}</strong>

                <small>{esc(up_text)}</small>

            </div>

            <div class="history-extreme-card down">

                <span>↘ 최대 하락 턴</span>

                <strong>{esc(down_score)}</strong>

                <small>{esc(down_text)}</small>

            </div>

        </div>
        """
    )


# ==========================================
# 5. 나의 대화 유형
# ==========================================

def render_user_analysis(g, game_id, path):

    with st.container(
        key='detail_user_analysis',
        border=True
    ):

        if g.get('status') != 'completed':

            st.caption(
                '미완료 게임 · 분석 미제공'
            )

        elif g.get('user_type'):

            title, body = split_analysis(
                g['user_type']
            )

            st.html(
                f"""
                <div class="history-user-analysis">

                    <h3>{esc(title)}</h3>

                    <div class="history-analysis-body">
                        {esc(body)}
                    </div>

                    <small>
                        해당 게임에서 관찰된 대화 패턴이며
                        실제 성격 진단이 아닙니다.
                    </small>

                </div>
                """
            )

        else:

            attempted = S.history.setdefault(
                'analysis_attempts',
                {}
            )

            retry = (
                attempted.get(str(game_id))
                and st.button(
                    '분석 재시도',
                    key=f'retry_analysis_{game_id}'
                )
            )

            # 기존 저장 분석이 없을 때만 LLM 호출
            if (
                not attempted.get(str(game_id))
                or retry
            ):

                attempted[str(game_id)] = True

                ok_retry, _ = act(
                    lambda: call(
                        'POST',
                        path + '/analysis',
                        key=f'{game_id}:analysis'
                    )
                )

                if ok_retry:
                    st.rerun()

            st.info(
                '분석 결과가 없습니다. '
                '재시도할 수 있습니다.'
            )


# ==========================================
# 6. 플레이 상세 메인 화면
# ==========================================

def render_history_detail():

    with st.container(key='detail_title'):

        header('플레이 상세')

    game_id = S.history.get(
        'selected_game_id'
    )

    if game_id is None:

        go('history')
        return

    path = gamepath({
        'game_id': game_id
    })

    # 해당 게임 상세 조회
    ok, detail = act(
        lambda: call('GET', path)
    )

    if ok:

        # 기존 목록에 저장된 캐릭터 정보 보완
        listed = next(
            (
                g for g in S.history.get('list', [])
                if str(g['game_id']) == str(game_id)
            ),
            {}
        )

        g = {
            **listed,
            **detail
        }

        # 상세 API의 턴 기록 재사용
        rows = detail.get('turns')

        if rows is None:

            ok_rows, rows = act(
                lambda: call(
                    'GET',
                    path + '/turns'
                )
            )

            if not ok_rows:
                rows = None

        # ----------------------------------
        # 상단 캐릭터 및 최종 점수
        # ----------------------------------

        render_detail_summary(g)

        # ----------------------------------
        # 턴별 점수 변화
        # ----------------------------------

        if rows:

            points = score_points(rows)

            with st.container(
                key='detail_chart_panel',
                border=True
            ):

                st.subheader(
                    '턴별 호감도·신뢰도 변화'
                )

                render_score_chart(points)

                st.caption(
                    'EP1: 1~5턴 / '
                    'EP2: 6~10턴 / '
                    'EP3: 11~15턴'
                )

            render_extreme_cards(points)

        else:

            st.info(
                '대화 기록을 불러올 수 없거나 '
                '저장된 턴이 없습니다.'
            )

        # ----------------------------------
        # 게임별 펼치기 / 닫기 상태 관리
        # ----------------------------------

        toggles = S.history.setdefault(
            'toggles',
            {}
        )

        toggles = toggles.setdefault(
            str(game_id),
            {
                'analysis': False,
                'records': False
            }
        )

        # ----------------------------------
        # 나의 대화 유형
        # ----------------------------------

        if st.button(
            '나의 대화 유형 닫기'
            if toggles['analysis']
            else '나의 대화 유형 보기',
            key=f'analysis_toggle_{game_id}',
            type='primary',
            use_container_width=True
        ):

            toggles['analysis'] = (
                not toggles['analysis']
            )

            st.rerun()

        if toggles['analysis']:

            render_user_analysis(
                g,
                game_id,
                path
            )

        # ----------------------------------
        # 전체 대화 기록
        # ----------------------------------

        if st.button(
            '전체 대화 기록 닫기'
            if toggles['records']
            else '전체 대화 기록 보기',
            key=f'records_toggle_{game_id}',
            type='primary',
            use_container_width=True
        ):

            toggles['records'] = (
                not toggles['records']
            )

            st.rerun()

        if toggles['records']:

            with st.container(
                key='detail_records',
                border=True
            ):

                st.subheader('전체 대화 기록')

                st.caption(
                    f'저장된 대화 {len(rows or [])}턴'
                )

                with st.container(
                    height=500,
                    border=False
                ):

                    records(
                        sorted(
                            rows or [],
                            key=lambda r: r['turn_number']
                        )
                    )

    # --------------------------------------
    # 이전 화면 복귀
    # --------------------------------------

    if st.button(
        '돌아가기',
        key='detail_return',
        type='primary'
    ):

        target = S.history.get(
            'detail_return',
            'history'
        )

        S.history.pop('toggles', None)

        S.history.pop(
            'analysis_attempts',
            None
        )

        if target == 'characters':

            from session import clear_play

            clear_play()

        go(target)
