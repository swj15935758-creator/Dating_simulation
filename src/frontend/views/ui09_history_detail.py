import html
import re
import streamlit as st
from session import S, go
from ui_actions import act, call, gamepath
from components.ui00_header import header
from components.ui07_dialogue import records
from views.ui08_history import parse_date, date_label, character_label


def split_analysis(value):
    # 기존 API는 유형과 설명을 user_type 문자열 하나로 반환한다.
    text = str(value).strip()
    text = re.sub(r'^\[UI 테스트\]\s*', '', text)
    # 명시적인 유형 제목이 있을 때만 분리한다. 임의 유형을 생성하지 않는다.
    match = re.match(r'^([^\n.!?]{1,35}?(?:유형|소통가|대화가))(?=\s*[:：·\-\n.]|$)\s*[:：·\-.]?\s*(.*)$', text, re.S)
    if match:
        title, body = match.groups()
        if not title.endswith('유형'):
            title += ' 유형'
        return title, body or '별도로 저장된 분석 설명이 없습니다.'
    return '대화 유형 분석', text


def esc(value):
    return html.escape(str(value if value is not None else '—'))


def render_history_detail():
    with st.container(key='detail_title'):
        header('이력 상세 정보')
    game_id = S.history.get('selected_game_id')
    if game_id is None:
        go('history')
        return
    path = gamepath({'game_id': game_id})
    ok, detail = act(lambda: call('GET', path))
    if ok:
        # 상세 API에 sex가 없을 경우 기존 목록의 동일 게임 정보 사용
        listed = next((g for g in S.history.get('list', []) if str(g['game_id']) == str(game_id)), {})
        g = {**listed, **detail}
        with st.container(key='detail_summary'):
            st.html(f'<div class="detail-ending">{esc(g.get("ending_type") or "진행 중")}</div>')
            with st.container(key='detail_scores'):
                for col, label, key in zip(st.columns(2), ['호감도', '신뢰도'], ['affection', 'trust']):
                    with col:
                        st.html(f'<div class="detail-score"><div class="detail-score-label">{label}</div><div class="detail-score-value">{esc(g.get(key))}</div></div>')
            fields = [('플레이 캐릭터', character_label(g)), ('플레이 날짜', date_label(g.get('started_at') or g.get('completed_at')))]
            st.html('<div class="detail-meta">' + ''.join(f'<div class="detail-field"><div class="detail-label">{esc(label)}</div><div class="detail-value">{esc(value)}</div></div>' for label, value in fields) + '</div>')
            st.html('<div class="detail-analysis-title">나의 대화 유형</div>')
            if g.get('status') == 'completed' and g.get('user_type'):
                type_title, analysis = split_analysis(g["user_type"])
                st.html(f'<div class="detail-analysis"><div class="detail-type-name">{esc(type_title)}</div><div class="detail-analysis-body">{esc(analysis)}</div></div><div class="detail-note">해당 게임에서 관찰된 대화 패턴이며 실제 성격 진단이 아닙니다.</div>')
            elif g.get('status') == 'completed':
                st.info('대화 유형 분석 미생성 · 분석을 다시 시도할 수 있습니다.')
                if st.button('분석 재시도', key='retry_analysis_' + str(game_id)):
                    ok_retry, _ = act(lambda: call('POST', path + '/analysis', key=f'{game_id}:analysis'))
                    if ok_retry:
                        st.rerun()
                    else:
                        st.warning('분석 결과를 생성하지 못했습니다. 기존 점수와 엔딩은 유지됩니다.')
            else:
                st.caption('미완료 게임 · 대화 유형 분석 미제공')
        with st.container(key='detail_records'):
            with st.expander('전체 대화 기록 보기'):
                ok_rows, rows = act(lambda: call('GET', path + '/turns'))
                if ok_rows:
                    S.history['detail'] = rows
                    records(rows)
    with st.container(key='detail_back'):
        if st.button('뒤로 가기', type='primary'):
            go('history')
