from ui_language import character_name, ending_label, tr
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
    sex = {'male': tr('남'), 'female': tr('여'), 'm': tr('남'), 'f': tr('여')}.get(str(g.get('sex', '')).lower())
    prefix = f'Type {kind}' if kind else ''
    if sex:
        prefix += f' ({sex})'
    return f"{prefix} {character_name(g)}".strip()


def cell(value, cls=''):
    st.html(f'<div class="history-cell {cls}">{html.escape(str(value))}</div>')


def render_history():
<<<<<<< HEAD
    from history_metrics import completed_games, summary, score_label, composite_score
=======
    from history_metrics import completed_games, summary, composite_score
    from ui_language import display_score as score_label
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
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
<<<<<<< HEAD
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
=======
            (tr('플레이어'),(S.user or {}).get('name','—')),
            (tr('총 플레이 수'),f"{data['count']}{tr('회')}"),
            (tr('연인 비율'),fmt(data['lover_rate'],'%'))])
        st.html('<div class="history-summary-panel"><div class="history-hero">'
                + '<div class="history-kpis">'+metrics+'</div></div>'
                +'<div class="history-score-grid">'
                +score_card(tr('평균 호감도'),score_label(data['affection']),'affection')
                +score_card(tr('평균 신뢰도'),score_label(data['trust']),'trust')
                +score_card(tr('평균 종합점수', 'Average Overall Score'),score_label(data['composite']),'composite')+'</div></div>')
        st.subheader(tr('최근 플레이 기록'))
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
        if not games:
            st.info(tr('저장된 완료 게임이 없습니다.'))
        else:
            scroll = len(games)>5
<<<<<<< HEAD
            if scroll: st.caption('마우스 휠 또는 스크롤바로 이전 기록을 확인하세요.')
=======
            if scroll: st.caption(tr('마우스 휠 또는 스크롤바로 이전 기록을 확인하세요.'))
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
            widths=[1.85,2.0,0.9,1.25,1.0,1.0,1.1,.8]
            opts={'border':True,'key':'history_table'}
            if scroll: opts['height']=460
            with st.container(**opts):
                with st.container(key='history_table_header'):
<<<<<<< HEAD
                    for col,label in zip(st.columns(widths),['일시','캐릭터','언어','엔딩','호감도','신뢰도','종합점수','상세']):
=======
                    for col,label in zip(st.columns(widths),[tr(label) for label in ['일시','캐릭터','언어','엔딩','호감도','신뢰도','종합점수','상세']]):
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
                        with col: cell(label,'history-heading')
                for i,g in enumerate(games):
                    with st.container(key=f'history_row_{i%2}_{g["game_id"]}'):
                        cols=st.columns(widths,vertical_alignment='center')
                        with cols[0]: cell(date_label(g.get('completed_at') or g.get('started_at'),True),'history-date')
                        with cols[1]:
<<<<<<< HEAD
                            st.html('<div class="history-character-cell">'+avatar(g,True)+'<strong>'+esc(g.get('character_name','—'))+'</strong></div>')
                        vals=[{'ko':'한국어','en':'영어'}.get(g.get('language'),'미확인'),g.get('ending_type') or '—',score_label(g.get('affection')),score_label(g.get('trust')),score_label(composite_score(g.get('affection'),g.get('trust')))]
=======
                            st.html('<div class="history-character-cell">'+avatar(g,True)+'<strong>'+esc(character_name(g))+'</strong></div>')
                        vals=[{'ko':tr('한국어'),'en':tr('영어')}.get(g.get('language'),tr('미확인')),ending_label(g.get('ending_type')) or '—',score_label(g.get('affection')),score_label(g.get('trust')),score_label(composite_score(g.get('affection'),g.get('trust')))]
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
                        for col,value in zip(cols[2:7],vals):
                            with col: cell(value)
                        with cols[-1]:
                            if st.button(tr('보기'),key='history_'+str(g['game_id']),use_container_width=True):
                                S.history['selected_game_id']=g['game_id']
                                S.history['detail_return']='history'
                                go('history_detail')
    if S.history.get('return') not in (None,'characters'):
        if st.button(tr('돌아가기'),key='history_return',type='primary'):
            go(S.history['return'])
