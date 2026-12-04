import html
from datetime import datetime, timedelta, timezone
import streamlit as st
from session import S, go
from ui_actions import act, call
from components.ui00_header import header

# 목록 열 비율: 날짜 / 캐릭터 / 엔딩 / 버튼
COLUMNS = [2, 3, 2, 1.7]
KST = timezone(timedelta(hours=9))


def parse_date(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return dt if dt.tzinfo else None
    except (ValueError, TypeError):
        return None


def date_label(value, with_time=False):
    dt = parse_date(value)
    if dt is None:
        return '—'
    return dt.astimezone(KST).strftime('%Y/%m/%d %H:%M' if with_time else '%Y/%m/%d')


def character_label(g):
    kind = g.get('personality_type')
    sex = {'male': '남', 'female': '여', 'm': '남', 'f': '여'}.get(str(g.get('sex', '')).lower())
    prefix = f'Type {kind}' if kind else ''
    if sex:
        prefix += f' ({sex})'
    return f"{prefix} {g.get('character_name') or '—'}".strip()


def cell(value, cls=''):
    st.html(f'<div class="history-cell {cls}">{html.escape(str(value))}</div>')


def render_history():
    with st.container(key='history_title'):
        header('플레이 이력')
    with st.container(key='history_list'):
        ok, games = act(lambda: call('GET', '/games'))
        if ok:
            S.history['list'] = games
            if not games:
                st.info('저장된 게임이 없습니다.')
            else:
                with st.container(key='history_table'):
                    with st.container(key='history_table_header'):
                        for col, label in zip(st.columns(COLUMNS), ['플레이 날짜', '캐릭터', '엔딩', '']):
                            with col:
                                cell(label, 'history-heading')
                    for i, g in enumerate(sorted(games, key=lambda x: (str(x.get('started_at') or ''), str(x['game_id'])), reverse=True)):
                        with st.container(key=f'history_row_{i % 2}_{g["game_id"]}'):
                            a, b, c, d = st.columns(COLUMNS, vertical_alignment='center')
                            with a:
                                cell(date_label(g.get('started_at')), 'history-date')
                            with b:
                                cell(character_label(g), 'history-character')
                            with c:
                                cell(g.get('ending_type') or '—', 'history-ending')
                            with d:
                                if st.button('자세히 보기', key='history_' + str(g['game_id'])):
                                    S.history['selected_game_id'] = g['game_id']
                                    go('history_detail')
    with st.container(key='history_back'):
        if st.button('돌아가기', type='primary'):
            go(S.history.get('return', 'characters'))
