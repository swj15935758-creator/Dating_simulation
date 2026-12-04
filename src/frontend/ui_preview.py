"""Local, session-only UI fixtures. No DB, AI, or real authentication."""
from copy import deepcopy
from datetime import datetime
from uuid import uuid4
from urllib.parse import urlsplit, parse_qs
import streamlit as st
from ui_api import APIError, Unauthorized

CHARACTERS = [dict(character_id=f'{t}_{s.upper()}', personality_type=t, sex=s, name=n) for t,s,n in [('A','male','한서준'),('A','female','한서윤'),('B','male','윤도현'),('B','female','윤아린')]]
EP = [('처음 만나는 날','오후 3시, 종로 루프탑 카페.','안녕하세요. 오늘 만나서 반가워요.'),('조금 더 가까워지기','영화를 보고 청계천을 산책합니다.','오늘 영화는 어떠셨어요?'),('서로의 마음 확인하기','저녁, 종로 포장마 차 거리.','오늘 함께한 시간은 어땠어요?')]


def preview_request(method,path,token=None,payload=None,files=None,data=None,key=None,audio=False):
    query = parse_qs(urlsplit(path).query)
    path = urlsplit(path).path
    character_id = query.get("character_id", [None])[0]
    p=payload or {}
    english_display = query.get("language", ["ko"])[0] == "en"
    s=st.session_state
    if method=='POST' and path=='/auth/login':
        if p.get('login_id')!='test' or p.get('password')!='test123':
            raise Unauthorized('개발 모드: ID test / PW test123 을 사용하세요.')
        s['_preview_token']='local-preview:'+uuid4().hex
        s.setdefault('_preview_games',{})
        return {'user':{'user_id':'preview','login_id':'preview','name':'UI 테스트'},'access_token':s['_preview_token']}
    if path=='/auth/signup':
        raise APIError('개발 모드에서는 실제 가입하지 않습니다. preview 계정으로 로그인하세요.')
    if not token or token!=s.get('_preview_token'):
        raise Unauthorized('개발용 계정으로 로그인하세요.')
    games=s.setdefault('_preview_games',{})
    if path=='/auth/logout' and method=='POST':
        s.pop('_preview_token',None); return None
    if path=='/characters' and method=='GET': return deepcopy(CHARACTERS)
    if path=='/games' and method=='GET': return deepcopy([g for g in games.values() if g["status"]=="completed"])
    if path=='/games/history/analysis' and method=='GET':
        completed=[g for g in games.values() if g['status']=='completed' and (character_id is None or g['character_id']==character_id)]
        n=sum(len(g['turns']) for g in completed)
        return {'turn_count': n, 'game_count':len(completed), **{k: (0.5 if n else None) for k in ('preference_match','empathy','interest','sincerity','context_match','dislike_avoidance')}}
    if path=='/games/history/analysis' and method=='POST':
        completed=[g for g in games.values() if g['status']=='completed' and (character_id is None or g['character_id']==character_id)]
        if not completed: raise APIError('완료된 플레이가 없습니다.')
<<<<<<< HEAD
        return {'summary':'[UI 테스트] 상대의 이야기를 잘 이어가고 있어요. 공감 표현을 조금 더 자주 사용해 보세요.', 'game_count':len(completed),'turn_count':sum(len(g['turns']) for g in completed),'used_summary_count':0,'saved_summary_count':0}
=======
        return {'summary':('[UI Preview] You keep the conversation flowing. Try expressing empathy more often.' if english_display else '[UI 테스트] 상대의 이야기를 잘 이어가고 있어요. 공감 표현을 조금 더 자주 사용해 보세요.'), 'game_count':len(completed),'turn_count':sum(len(g['turns']) for g in completed),'used_summary_count':0,'saved_summary_count':0}
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
    if path=='/games' and method=='POST':
        gid=p.get('game_id') or uuid4().hex
        if gid in games: return deepcopy(games[gid])
        c=next((c for c in CHARACTERS if c['character_id']==p.get('character_id')),None)
        if not c: raise APIError('캐릭터 선택 오류')
        g=dict(game_id=gid,character_id=c['character_id'],character_name=c['name'],personality_type=c['personality_type'],sex=c['sex'],language=p.get('language','ko'),current_episode=1,current_turn=0,affection=20,trust=20,status='playing',ending_type=None,user_type=None,user_feedback=None,turns=[],started_at=datetime.now().astimezone().isoformat(timespec='seconds'))
        scene(g); games[gid]=g; return deepcopy(g)
    if path=='/speech/transcribe':
        return {'text':'[UI Preview] Nice to meet you.' if (data or {}).get('language') == 'en' else '[UI 테스트] 오늘 만나서 반가워요.'}
    parts=path.strip('/').split('/')
    if len(parts)<2 or parts[0]!='games' or parts[1] not in games: raise APIError('미리보기에서 지원하지 않는 요청입니다.')
    g=games[parts[1]]; sub=parts[2] if len(parts)>2 else ''
    if method=='GET' and not sub: return deepcopy(g)
    if method=='GET' and sub=='turns': return deepcopy(g['turns'])
    if method=='POST' and sub=='turns':
        n=p.get('expected_turn'); text=p.get('user_utterance','')
        if any(r['turn_number']==n and r['user_utterance']==text for r in g['turns']): return deepcopy(g)
        if g['status']!='playing' or n!=g['current_turn']+1 or n>g['current_episode']*5 or not 1<=len(text.strip())<=200: raise APIError('턴 상태 또는 입력 오류')
        g['current_turn']=n; g['affection']=min(100,g['affection']+5); g['trust']=min(100,g['trust']+4)
        g['turns'].append(dict(turn_number=n,user_utterance=text,ai_response=(f'[UI Preview] Turn {n}. Tell me a little more.' if g.get('language') == 'en' else f'[UI 테스트] {n}번째 대화입니다. 조금 더 이야기해 주세요.'),current_affection=g['affection'],current_trust=g['trust']))

        # 전체 15턴 완료 및 최종 엔딩 판정
        # 실제 백엔드 및 DB와 동일한 평균 점수 기준 적용
        if n==15:
            g['status']='completed'
            g['completed_at']=datetime.now().astimezone().isoformat(timespec='seconds')

            avg=(g['affection']+g['trust'])/2

            if avg>=70:
                g['ending_type']='연인 엔딩'
            elif avg>=55:
                g['ending_type']='썸 엔딩'
            elif avg>=35:
                g['ending_type']='친구 엔딩'
            else:
                g['ending_type']='남남 엔딩'

        return deepcopy(g)
    if method=='POST' and sub=='advance':
        if g['status']!='playing' or g['current_episode']>=3 or g['current_turn']!=g['current_episode']*5: raise APIError('에피소드 전환 불가')
        g['current_episode']+=1; scene(g); return deepcopy(g)
    if method=='POST' and sub=='opening': scene(g); return deepcopy(g)
    if method=='GET' and sub=='analysis' and len(parts)>3 and parts[3]=='display' and g['status']=='completed':
        return {'user_type':'[UI Preview] Considerate communicator'}
    if method=='POST' and sub=='analysis' and g['status']=='completed':
        g['user_type']='[UI 테스트] 배려형 소통가'; return deepcopy(g)
    if sub=='tts': raise APIError('미리보기에서는 실제 NPC 음성 합성을 지원하지 않습니다.')
    raise APIError('미리보기에서 지원하지 않는 요청입니다.')


def scene(g):
    i=g['current_episode']-1
    g['episode_name'],g['scene_description'],g['opening_dialogue']=EP[i]
    g['next_scene_description']=EP[i+1][1] if i<2 else ''
    english_episodes = [('First Meeting', 'It is 3 p.m. at a rooftop café in Jongno, Seoul. Today is your first date. When you arrive, your date is already seated at the café.', 'Hi, nice to meet you.'), ('Getting Closer', 'You have just watched a two-hour movie that started at 3 p.m. After the movie, you head to Cheonggyecheon Stream for a leisurely walk and talk about the film together.', 'What did you think of the movie?'), ('Discovering Our Feelings', 'After your walk along Cheonggyecheon Stream, you arrive at the street food stalls in Jongno. You sit down, order some food, and start talking about yourselves as evening settles in.', 'How did you enjoy our time together today?')]
    g['episode_name_en'], g['scene_description_en'], opening_en = english_episodes[i]
    g['next_scene_description_en'] = english_episodes[i+1][1] if i<2 else ''
    if g.get('language') == 'en':
        g['opening_dialogue'] = opening_en
