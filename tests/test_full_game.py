"""외부 AI/음성은 대역, SQL은 SQLite 호환 변환으로 15턴 통합 흐름을 검사한다.
실제 PostgreSQL 동시성, OpenAI API 및 음성 품질을 검증하는 테스트는 아니다.
"""
import io
import re
import sqlite3
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient

from backend.api_server import create_app
from backend.database.db import Database
from backend.services.db_service import DBService
from tests.test_db_service import ConnectionAdapter, CursorAdapter, SCHEMA


class FullCursor(CursorAdapter):
    def execute(self, sql, params=()):
        sql = re.sub(r'::(?:double precision|uuid|smallint|text)', '', sql)
        sql = sql.replace('now()', 'CURRENT_TIMESTAMP').replace('btrim(', 'trim(').replace('char_length(', 'length(')
        sql = sql.replace("a.result ~ '[^[:space:]]'", 'length(trim(a.result)) > 0')
        # SQLite RETURNING에서는 UPDATE 대상 별칭을 참조할 수 없다.
        if 'RETURNING' in sql:
            before, after = sql.rsplit('RETURNING', 1)
            sql = before + 'RETURNING' + after.replace('gs.', '')
        super().execute(sql, params)


class FullConnection(ConnectionAdapter):
    def __enter__(self):
        super().__enter__()
        self.connection.execute("BEGIN")
        return self

    def cursor(self):
        return FullCursor(self.connection.cursor())


class TestAI:
    def __init__(self):
        self.calls = 0
        self.openings = 0
        self.fail = False
        self.fail_analysis = True
        self.analysis_calls = 0

    def opening(self, game, character, turns, language):
        self.openings += 1
        return '테스트 오프닝'

    def turn(self, game, character, turns, language, opening, utterance):
        self.calls += 1
        if self.fail:
            raise HTTPException(502, '테스트 점수 서버 실패')
        return dict(ai_response='테스트 응답', conversation_context='{}',
                    preference_match=.5, dislike_match=0., empathy=.5, interest=.5,
                    sincerity=.5, context_match=.5, empathy_agreement=.2, empathy_comfort=.3,
                    empathy_encouragement=.4, empathy_advice=.5, repetition_count=0,
                    previous_affection=game['affection'], previous_trust=game['trust'],
                    current_affection=min(100,game['affection']+5),
                    current_trust=min(100,game['trust']+5))

    def analyze(self, turns):
        self.analysis_calls += 1
        assert len(turns) == 15
        assert all(r["empathy_agreement"] == .2 and r["empathy_comfort"] == .3 and r["empathy_encouragement"] == .4 and r["empathy_advice"] == .5 for r in turns)
        if self.fail_analysis:
            raise HTTPException(502, '테스트 분석 실패')
        return '테스트 유형: 대화 패턴 설명'


class TestVoice:
    def transcribe(self, audio, language):
        return {'text':'테스트 인식'}

    def synthesize(self, text, character, language, affinity):
        return b'ID3-test-audio'  # 전송 형식 검사 전용 대역; 실제 재생용 음성 아님


def run():
    with TemporaryDirectory() as temp:
        path = Path(temp)/'game.sqlite3'
        ids = [str(uuid4()) for _ in range(4)]
        with sqlite3.connect(path) as connection:
            connection.executescript(SCHEMA.replace('turn_id TEXT PRIMARY KEY,', 'turn_id TEXT PRIMARY KEY DEFAULT (gen_random_uuid()),'))
            connection.executemany('INSERT INTO characters VALUES (?,?,?,?)',
                [(key,kind,f'{kind}-{sex}',sex) for key,(kind,sex) in zip(ids,[(a,b) for a in ('A','B') for b in ('male','female')])])
        ai = TestAI()
        db = Database(connect=lambda:FullConnection(path))
        svc = DBService(db, allow_plaintext=True, ai=ai, voice=TestVoice())
        client = TestClient(create_app(svc))

        def register(uid):
            assert client.post('/auth/signup',json=dict(login_id=uid,password='test-only-123',name='테스트',age=25,privacy_agreed=True,terms_agreed=True)).status_code == 201
            return client.post('/auth/login',json=dict(login_id=uid,password='test-only-123')).json()['access_token']

        token = register('tester123')
        other = register('tester456')
        game_id = str(uuid4()); url = '/games/'+game_id
        def call(method, path, status=200, key=None, who=token, **kwargs):
            headers={'Authorization':'Bearer '+who}
            if key: headers['Idempotency-Key']=key
            response=client.request(method,path,headers=headers,**kwargs)
            assert response.status_code == status, (method,path,response.status_code,response.text)
            return response
        game = call('POST','/games',key=game_id,json=dict(game_id=game_id,character_id=ids[0],language='ko')).json()
        assert game['opening_dialogue']=='테스트 오프닝' and ai.openings==1
        call('POST',url+'/opening',key=f'{game_id}:opening:1',json={'expected_episode':1})
        assert ai.openings==1
        call('GET',url,404,who=other)
        buf=io.BytesIO()
        with wave.open(buf,'wb') as wav:
            wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(16000); wav.writeframes(b'\x00\x00'*16000)
        assert call('POST','/speech/transcribe',files={'file':('recording.wav',buf.getvalue(),'audio/wav')},data={'language':'ko'}).json()['text']=='테스트 인식'
        assert call('GET',url).json()['current_turn']==0
        for number in range(1,16):
            req=str(uuid4()); body=dict(user_utterance=f'발화 {number}',expected_turn=number,request_id=req)
            if number==1:
                ai.fail=True
                call('POST',url+'/turns',502,key=req,json=body)
                assert call('GET',url).json()['current_turn']==0
                ai.fail=False
                # 점수 UPDATE 실패 시 INSERT가 함께 롤백되는지 검사
                old_update=db.update_game_turn
                db.update_game_turn=lambda *args:None
                call('POST',url+'/turns',409,key=req,json=body)
                assert call('GET',url+'/turns').json()==[]
                db.update_game_turn=old_update
            response=call('POST',url+'/turns',key=req,json=body).json()
            assert response['current_turn']==number and response['affection']==20+number*5
            assert len(response['turns'])==number and 'empathy' not in response['turns'][-1]
            count=ai.calls
            call('POST',url+'/turns',key=req,json=body)
            assert ai.calls==count
            call('POST',url+'/turns',409,key=req,json={**body,'user_utterance':'다른 발화'})
            if number in (5,10):
                next_req=str(uuid4())
                call('POST',url+'/turns',409,key=next_req,json=dict(user_utterance='잘못된 전환',expected_turn=number+1,request_id=next_req))
                ep=number//5
                assert call('POST',url+'/advance',key=f'{game_id}:episode:{ep}',json={'expected_episode':ep}).json()['current_episode']==ep+1
                call('POST',url+'/advance',key=f'{game_id}:episode:{ep}',json={'expected_episode':ep})
                assert ai.openings==ep+1
        assert response['status']=='completed' and response['ending_type']=='연인 엔딩' and response['user_type'] is None
        assert len(call('GET','/games').json())==1
        assert call('GET','/games',who=other).json()==[]
        assert ai.analysis_calls == 0  # 마지막 답변을 기다리는 동안 분석 요청 금지
        call('POST',url+'/analysis',502,key=f'{game_id}:analysis')
        ai.fail_analysis=False
        assert call('POST',url+'/analysis',key=f'{game_id}:analysis').json()['user_type']=='테스트 유형: 대화 패턴 설명'
        assert call('POST',url+'/tts',json={'turn_number':15}).headers['content-type']=='audio/mpeg'
        call('POST',url+'/tts',404,who=other,json={'turn_number':15})
        print('15턴, EP 전환, 중복 방지, 롤백, 엔딩 및 분석 재시도, 음성 API 대역 검사 통과')


def test_full_game():
    run()


if __name__ == '__main__':
    run()
