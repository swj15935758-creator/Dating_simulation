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
    from history_metrics import completed_games, summary, score_label, composite_score
    from components.ui10_history_nav import history_nav
    from components.ui11_history_visuals import avatar, metric, score_card, fmt, esc
    with st.container(key='history_title'):
        header('My ♥ diary')
    history_nav('history')
    ok, games = act(lambda: call('GET', '/games'))
    if ok:
        games = completed_games(games)
        S.history['list'] = games
        data = summary(games)
        metrics = ''.join(metric(label,value) for label,value in [
            ('플레이어',(S.user or {}).get('name','—')),
            ('총 플레이 수',f"{data['count']}회"),
            ('연인 비율',fmt(data['lover_rate'],'%'))])
        st.html('<div class="history-summary-panel"><div class="history-hero">'
                + '<div class="history-kpis">'+metrics+'</div></div>'
                +'<div class="history-score-grid">'
                +score_card('평균 호감도',score_label(data['affection']),'affection')
                +score_card('평균 신뢰도',score_label(data['trust']),'trust')
                +score_card('평균 종합점수',score_label(data['composite']),'composite')+'</div></div>')
        st.subheader('최근 플레이 기록')
        if not games:
            st.info('저장된 완료 게임이 없습니다.')
        else:
            scroll = len(games)>5
            if scroll: st.caption('마우스 휠 또는 스크롤바로 이전 기록을 확인하세요.')
            widths=[1.85,2.0,0.9,1.25,1.0,1.0,1.1,.8]
            opts={'border':True,'key':'history_table'}
            if scroll: opts['height']=460
            with st.container(**opts):
                with st.container(key='history_table_header'):
                    for col,label in zip(st.columns(widths),['일시','캐릭터','언어','엔딩','호감도','신뢰도','종합점수','상세']):
                        with col: cell(label,'history-heading')
                for i,g in enumerate(games):
                    with st.container(key=f'history_row_{i%2}_{g["game_id"]}'):
                        cols=st.columns(widths,vertical_alignment='center')
                        with cols[0]: cell(date_label(g.get('completed_at') or g.get('started_at'),True),'history-date')
                        with cols[1]:
                            st.html('<div class="history-character-cell">'+avatar(g,True)+'<strong>'+esc(g.get('character_name','—'))+'</strong></div>')
                        vals=[{'ko':'한국어','en':'영어'}.get(g.get('language'),'미확인'),g.get('ending_type') or '—',score_label(g.get('affection')),score_label(g.get('trust')),score_label(composite_score(g.get('affection'),g.get('trust')))]
                        for col,value in zip(cols[2:7],vals):
                            with col: cell(value)
                        with cols[-1]:
                            if st.button('보기',key='history_'+str(g['game_id']),use_container_width=True):
                                S.history['selected_game_id']=g['game_id']
                                S.history['detail_return']='history'
                                go('history_detail')
    if S.history.get('return') not in (None,'characters'):
        if st.button('돌아가기',key='history_return',type='primary'):
            go(S.history['return'])
