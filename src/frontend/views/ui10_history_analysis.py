from ui_language import english, character_name, tr, display_score as score_label

import math
import hashlib
import streamlit as st

from session import S
from ui_actions import act, call
from components.ui00_header import header
from components.ui10_history_nav import history_nav
from components.ui11_history_visuals import avatar, esc, fmt
<<<<<<< HEAD
from history_metrics import AXES, character_stats, completed_games, score_label, game_points
=======
from history_metrics import AXES, character_stats, completed_games, game_points
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
from urllib.parse import urlencode
import altair as alt
import pandas as pd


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
        f'role="img" aria-label="{esc(tr("대화 성향 레이더 차트", "Conversation style radar chart"))}">'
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
<<<<<<< HEAD
            f'{esc(label)} {score_label(values[i])}'
=======
            f'{esc(tr(label))} {score_label(values[i])}'
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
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



def render_game_chart(games):
    """Each completed game contributes exactly one final score pair."""
    points = game_points(games)
    if not points:
        return
<<<<<<< HEAD
    frame = pd.DataFrame(points).melt(id_vars='회차', var_name='지표', value_name='점수')
    chart = alt.Chart(frame).mark_line(point=True, strokeWidth=3).encode(
        x=alt.X('회차:Q', title='플레이 회차', axis=alt.Axis(tickMinStep=1, format='d')),
        y=alt.Y('점수:Q', title='점수 (100점 만점)', scale=alt.Scale(domain=[0, 100])),
        color=alt.Color('지표:N', scale=alt.Scale(domain=['호감도', '신뢰도'],
                                                range=['#D45D91', '#7666AE']),
                        legend=alt.Legend(orient='top', title=None)),
        tooltip=['회차:Q', '지표:N', '점수:Q']
    ).properties(height=300).configure_view(stroke=None)
    with st.container(key='character_game_chart', border=True):
        st.subheader('게임별 호감도·신뢰도 변화')
        st.caption('오래된 게임부터 · 각 게임의 최종 점수')
=======
    frame = pd.DataFrame(points).rename(columns={k: tr(k) for k in ('회차', '호감도', '신뢰도')}).melt(id_vars=tr('회차'), var_name=tr('지표'), value_name=tr('점수'))
    chart = alt.Chart(frame).mark_line(point=True, strokeWidth=3).encode(
        x=alt.X(tr('회차') + ':Q', title=tr('플레이 회차'), axis=alt.Axis(tickMinStep=1, format='d')),
        y=alt.Y(tr('점수') + ':Q', title=tr('점수 (100점 만점)'), scale=alt.Scale(domain=[0, 100])),
        color=alt.Color(tr('지표') + ':N', scale=alt.Scale(domain=[tr('호감도'), tr('신뢰도')],
                                                range=['#D45D91', '#7666AE']),
                        legend=alt.Legend(orient='top', title=None)),
        tooltip=[tr('회차') + ':Q', tr('지표') + ':N', tr('점수') + ':Q']
    ).properties(height=300).configure_view(stroke=None)
    with st.container(key='character_game_chart', border=True):
        st.subheader(tr('게임별 호감도·신뢰도 변화'))
        st.caption(tr('오래된 게임부터 · 각 게임의 최종 점수'))
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
        st.altair_chart(chart, use_container_width=True)


def render_character_table(games, selected):
<<<<<<< HEAD
    st.subheader('캐릭터별 전적')
    widths = [2.1, 1, 1.1, 1.5, 1.2]
    with st.container(key='character_stats_table', border=True):
        with st.container(key='character_stats_header'):
            for col, label in zip(st.columns(widths), ['캐릭터', '플레이 수', '연인 비율', '평균 종합점수', '분석']):
=======
    st.subheader(tr('캐릭터별 전적'))
    widths = [2.1, 1, 1.1, 1.5, 1.2]
    with st.container(key='character_stats_table', border=True):
        with st.container(key='character_stats_header'):
            for col, label in zip(st.columns(widths), [tr(label) for label in ['캐릭터', '플레이 수', '연인 비율', '평균 종합점수', '분석']]):
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
                with col:
                    st.html('<div class="history-heading">'+esc(label)+'</div>')
        for i, row in enumerate(character_stats(games)):
            cid = str(row['character_id'])
            with st.container(key=f'character_stats_row_{i%2}_{i}'):
                cols = st.columns(widths, vertical_alignment='center')
                with cols[0]:
                    st.html('<div class="history-character-cell">'+avatar(row['latest'],True)
<<<<<<< HEAD
                            +'<strong>'+esc(row['character'])+'</strong></div>')
                for col,value in zip(cols[1:4], [f"{row['count']}회", fmt(row['lover_rate'],'%'), score_label(row['composite'])]):
                    with col:
                        st.html('<div class="history-cell">'+esc(value)+'</div>')
                with cols[-1]:
                    if st.button('분석 보기', key=f'character_analysis_{cid}',
=======
                            +'<strong>'+esc(character_name(row['latest']))+'</strong></div>')
                for col,value in zip(cols[1:4], [f"{row['count']}{tr('회')}", fmt(row['lover_rate'],'%'), score_label(row['composite'])]):
                    with col:
                        st.html('<div class="history-cell">'+esc(value)+'</div>')
                with cols[-1]:
                    if st.button(tr('분석 보기'), key=f'character_analysis_{cid}',
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
                                 type='primary' if selected == cid else 'secondary',
                                 disabled=selected == cid, use_container_width=True):
                        S.history['analysis_character_id'] = cid
                        st.rerun()


def render_history_analysis():
<<<<<<< HEAD
    header('AI 대화 분석')
=======
    header(tr('AI 대화 분석'))
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
    history_nav('history_analysis')
    ok, games = act(lambda: call('GET','/games'))
    if not ok:
        return
    games = completed_games(games)
    if not games:
<<<<<<< HEAD
        st.info('완료 게임이 없습니다.')
=======
        st.info(tr('완료 게임이 없습니다.'))
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
        return
    selected = S.history.get('analysis_character_id')
    scoped = [g for g in games if str(g.get('character_id')) == selected] if selected else games
    if not scoped:
        selected = None
        S.history.pop('analysis_character_id', None)
        scoped = games
<<<<<<< HEAD
    name = scoped[0]['character_name'] if selected else None
    if selected:
        left, right = st.columns([2, 1])
        with left:
            st.subheader(f'{name} 전체 플레이 분석')
        with right:
            if st.button('전체 분석으로 돌아가기', use_container_width=True, key='history_analysis_reset'):
=======
    name = character_name(scoped[0]) if selected else None
    if selected:
        left, right = st.columns([2, 1])
        with left:
            st.subheader(tr(f'{name} 전체 플레이 분석', f'All Games with {name}'))
        with right:
            if st.button(tr('전체 분석으로 돌아가기'), use_container_width=True, key='history_analysis_reset'):
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
                S.history.pop('analysis_character_id', None)
                st.rerun()
    path = '/games/history/analysis' + ('?' + urlencode({'character_id':selected}) if selected else '')
    ok, data = act(lambda: call('GET', path))
    if ok and data.get('turn_count') and all(data.get(k) is not None for k,_ in AXES):
        values = [max(0,min(100,float(data[k])*100)) for k,_ in AXES]
        high = max(range(6),key=values.__getitem__)
        low = min(range(6),key=values.__getitem__)
        good = ('상대의 취향을 잘 반영해요.', '상대의 감정에 잘 공감해요.',
                '상대에게 관심을 잘 표현해요.', '자신의 생각을 솔직하게 표현해요.',
                '대화 흐름을 잘 이어가요.', '상대가 불편한 주제를 존중해요.')
        tips = ('상대 취향에 관해 질문해 보세요.', '상대의 말에 공감하거나 확인해 보세요.',
                '후속 질문으로 관심을 표현해 보세요.', '자신의 생각을 솔직히 전달해 보세요.',
                '직전 대화의 주제를 이어 가 보세요.', '상대가 불편해하는 주제를 존중해 보세요.')
        with st.container(key='analysis_main_card',border=True):
            left,right = st.columns([1.1,1], gap='large',vertical_alignment='center')
            with left:
<<<<<<< HEAD
                st.subheader('대화 성향 분석')
                st.image(radar_svg(values),use_container_width=True)
            with right:
                st.html(f'<div class="analysis-feedback"><div class="analysis-tip good"><h3>잘한 대화</h3>'
                        f'<strong>{esc(AXES[high][1])} · {score_label(values[high])}</strong><p>{esc(good[high])}</p></div>'
                        f'<div class="analysis-tip improve"><h3>개선할 대화</h3><strong>{esc(AXES[low][1])} · {score_label(values[low])}</strong>'
                        f'<p>{esc(tips[low])}</p></div><small>게임 내 상대적인 평가이며 실제 성격 진단이 아닙니다.</small></div>')
        # Isolate cache by authenticated user and scope. Include all completed records and aggregate.
        fingerprint = hashlib.sha256(repr((scoped,data)).encode()).hexdigest()
        cache_key = ((S.user or {}).get('user_id'), selected, fingerprint)
        cache = S.get('history_scoped_cache_v2', {})
        with st.container(key='overall_analysis_card',border=True):
            st.markdown('### '+(f'{name} 전체 플레이 종합 분석' if selected else '전체 플레이 종합 분석'))
            st.caption(f"완료 게임 {len(scoped)}회 · 총 {data['turn_count']}턴 기준")
            refresh = st.button('종합 분석 다시 생성' if cache.get(cache_key) else '종합 분석 생성',
                                key='overall_analysis_refresh')
            if refresh or cache_key not in cache:
                success,result = act(lambda: call('POST',path))
=======
                st.subheader(tr('대화 성향 분석'))
                st.image(radar_svg(values),use_container_width=True)
            with right:
                st.html(f'<div class="analysis-feedback"><div class="analysis-tip good"><h3>{tr("잘한 대화")}</h3>'
                        f'<strong>{esc(tr(AXES[high][1]))} · {score_label(values[high])}</strong><p>{esc(tr(good[high]))}</p></div>'
                        f'<div class="analysis-tip improve"><h3>{tr("개선할 대화")}</h3><strong>{esc(tr(AXES[low][1]))} · {score_label(values[low])}</strong>'
                        f'<p>{esc(tr(tips[low]))}</p></div><small>{tr("게임 내 상대적인 평가이며 실제 성격 진단이 아닙니다.")}</small></div>')
        # Isolate cache by authenticated user and scope. Include all completed records and aggregate.
        fingerprint = hashlib.sha256(repr((scoped,data)).encode()).hexdigest()
        cache_key = ((S.user or {}).get('user_id'), selected, fingerprint, S.get('language', 'ko'))
        cache = S.get('history_scoped_cache_v2', {})
        with st.container(key='overall_analysis_card',border=True):
            st.markdown('### '+(tr(f'{name} 전체 플레이 종합 분석', f'Overall Analysis with {name}') if selected else tr('전체 플레이 종합 분석')))
            st.caption(tr(f"완료 게임 {len(scoped)}회 · 총 {data['turn_count']}턴 기준", f"{len(scoped)} completed games · {data['turn_count']} total turns"))
            refresh = st.button(tr('종합 분석 다시 생성') if cache.get(cache_key) else tr('종합 분석 생성'),
                                key='overall_analysis_refresh')
            if refresh or cache_key not in cache:
                analysis_path = path + ('&' if '?' in path else '?') + urlencode({'language': S.get('language', 'ko')})
                success,result = act(lambda: call('POST',analysis_path))
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
                cache[cache_key] = result if success else None
                S.history_scoped_cache_v2 = cache
            result = cache.get(cache_key)
            if result:
                st.html('<div style="background:#FBF6F8;border-radius:12px;padding:20px;font-size:17px;line-height:1.9;white-space:pre-wrap;overflow-wrap:anywhere;">'
                        +esc(result['summary'])+'</div>')
            else:
<<<<<<< HEAD
                st.info('종합 분석 결과가 없습니다. 다시 생성할 수 있습니다.')
    elif ok:
        st.info('저장된 대화 분석 데이터가 부족합니다.')
=======
                st.info(tr('종합 분석 결과가 없습니다. 다시 생성할 수 있습니다.'))
    elif ok:
        st.info(tr('저장된 대화 분석 데이터가 부족합니다.'))
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
    # The score chart is independent of LLM availability.
    if selected:
        render_game_chart(scoped)
    render_character_table(games,selected)
