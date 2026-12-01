import io
import wave
from uuid import uuid4
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from backend.api_server import create_app


# Router/Schema 테스트 전용. 실제 DB, AI, 인증 구현이 아닌 테스트
USER, CHAR, GAME, REQ = (uuid4() for _ in range(4))
HEAD = {'Authorization': 'Bearer test-token'}
USER_DATA = dict(user_id=USER, login_id='test123', name='테스트', age=25, password='must-not-leak')
CHAR_DATA = dict(character_id=CHAR, personality_type='A', sex='female', name='서연')
TURN = dict(turn_number=1, user_utterance='안녕', ai_response='반가워요', current_affection=25, current_trust=24, empathy=0.8, conversation_context='internal')
GAME_DATA = dict(game_id=GAME, character_id=CHAR, character_name='서연', personality_type='A', sex='female', language='ko', current_episode=1, current_turn=1, affection=25, trust=24, status='playing', ending_type=None, started_at=datetime.now(timezone.utc), episode_name='카페', scene_description='카페', opening_dialogue='안녕하세요', next_scene_description='산책', turns=[TURN], user_feedback='internal')


class TestService:
    def signup(self, data):
        assert data.password.get_secret_value() == 'test12345'
        return USER_DATA
    def login(self, data): return {'user': USER_DATA, 'access_token': 'test-token'}
    def authenticate(self, token): return USER if token == 'test-token' else None
    def logout(self, user_id, token): assert user_id == USER
    def get_characters(self, user_id): return [CHAR_DATA]
    def start_game(self, user_id, data, key): return {**GAME_DATA, 'current_turn': 0, 'affection': 20, 'trust': 20, 'turns': []}
    def get_games(self, user_id): return [GAME_DATA]
    def get_game(self, user_id, game_id): return GAME_DATA
    def get_turns(self, user_id, game_id): return [TURN]
    def process_turn(self, user_id, game_id, data, key): return GAME_DATA
    def generate_opening(self, user_id, game_id, data, key): return GAME_DATA
    def advance_episode(self, user_id, game_id, data, key): return {**GAME_DATA, 'current_episode': 2, 'current_turn': 5}
    def analyze_game(self, user_id, game_id, key): return {**GAME_DATA, 'status': 'completed', 'current_episode': 3, 'current_turn': 15, 'affection': 90, 'trust': 90, 'ending_type': 'lover', 'user_type': '배려형'}
    def transcribe_audio(self, user_id, audio, language): return {'text': '안녕'}
    def generate_speech(self, user_id, game_id, turn_number): return b'test-audio'


def run():
    c = TestClient(create_app(TestService()))
    signup = dict(login_id='test123', password='test12345', name='테스트', age=25, privacy_agreed=True, terms_agreed=True)
    def check(method, path, expected=200, key=None, **kwargs):
        headers = {**HEAD, **({'Idempotency-Key': key} if key else {})}
        r = c.request(method, path, headers=headers, **kwargs)
        assert r.status_code == expected, (method, path, r.status_code, r.text)
        print(method, path, r.status_code)
        return r
    path = f'/games/{GAME}'
    assert 'password' not in check('POST', '/auth/signup', 201, json=signup).json()
    assert check('POST', '/auth/login', json={'login_id':'test123','password':'test12345'}).json()['access_token'] == 'test-token'
    check('POST', '/auth/logout', 204)
    check('GET', '/characters')
    check('POST', '/games', key=str(GAME), json={'game_id':str(GAME),'character_id':str(CHAR),'language':'ko'})
    check('GET', '/games')
    check('GET', path)
    rows = check('GET', path+'/turns').json()
    assert 'empathy' not in rows[0] and 'conversation_context' not in rows[0]
    payload = {'user_utterance':'안녕','expected_turn':1,'request_id':str(REQ)}
    assert 'user_feedback' not in check('POST', path+'/turns', key=str(REQ), json=payload).json()
    check('POST', path+'/opening', key=f'{GAME}:opening:1', json={'expected_episode':1})
    check('POST', path+'/advance', key=f'{GAME}:episode:1', json={'expected_episode':1})
    assert check('POST', path+'/analysis', key=f'{GAME}:analysis').json()['ending_type'] == '연인 엔딩'
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(16000); f.writeframes(b'\0\0'*160)
    assert check('POST', '/speech/transcribe', files={'file':('recording.wav',buffer.getvalue(),'audio/wav')}, data={'language':'ko'}).json()['text'] == '안녕'
    assert check('POST', path+'/tts', json={'turn_number':1}).headers['content-type'] == 'audio/mpeg'
    for changes in ({'privacy_agreed':False},{'age':True},{'age':0},{'password':'short'}):
        result=check('POST','/auth/signup',422,json={**signup,**changes})
        assert 'test12345' not in result.text and '"short"' not in result.text
    check('POST', path+'/turns', 422, key=str(REQ), json={**payload,'expected_turn':16})
    check('POST', path+'/turns', 422, key='wrong', json=payload)
    check('POST', '/speech/transcribe', 422, files={'file':('recording.wav',b'bad','audio/wav')}, data={'language':'ko'})
    assert c.get('/characters').status_code == 401
    assert c.get('/characters',headers={'Authorization':'Bearer wrong'}).status_code == 401
    empty=TestClient(create_app())
    assert empty.get('/health').json()['service_connected'] is False
    assert empty.post('/auth/signup',json=signup).status_code == 501
    assert empty.get('/docs').status_code == 200
    print('All Router/Schema checks passed.')


def test_api():
    run()


if __name__ == '__main__':
    run()
