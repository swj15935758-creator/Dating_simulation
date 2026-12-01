"""SQLite 기반 SQL 연결 테스트. PostgreSQL의 행 잠금/제약조건 검증은 대체하지 않는다."""
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from uuid import UUID, uuid4

from fastapi.testclient import TestClient

from backend.database.db import Database, DatabaseUnavailable
from backend.api_server import create_app
from backend.services.db_service import DBService


class CursorAdapter:
    def __init__(self, cursor):
        self.cursor = cursor

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.cursor.close()

    def execute(self, sql, params=()):
        # SQLite에서 지원하지 않는 PostgreSQL 전용 잠금은 테스트에서만 생략한다.
        sql = sql.replace('%s', '?').replace('FOR UPDATE OF gs', '')
        self.cursor.execute(sql, tuple(str(value) if isinstance(value, UUID) else value for value in params))

    @property
    def description(self):
        return [SimpleNamespace(name=column[0]) for column in self.cursor.description]

    def fetchone(self):
        return self.cursor.fetchone()

    def fetchall(self):
        return self.cursor.fetchall()


class ConnectionAdapter:
    def __init__(self, path):
        self.connection = sqlite3.connect(path)
        self.connection.execute('PRAGMA foreign_keys=ON')
        self.connection.create_function('gen_random_uuid', 0, lambda: str(uuid4()))

    def __enter__(self):
        self.connection.__enter__()
        return self

    def __exit__(self, *args):
        try:
            return self.connection.__exit__(*args)
        finally:
            self.connection.close()

    def cursor(self):
        return CursorAdapter(self.connection.cursor())


SCHEMA = '''
CREATE TABLE users (
    user_id TEXT PRIMARY KEY DEFAULT (gen_random_uuid()), login_id TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    name TEXT NOT NULL, age INTEGER NOT NULL
);
CREATE TABLE characters (
    character_id TEXT PRIMARY KEY, personality_type TEXT NOT NULL,
    name TEXT NOT NULL, sex TEXT NOT NULL, UNIQUE(personality_type, sex)
);
CREATE TABLE game_sessions (
    game_id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(user_id),
    character_id TEXT NOT NULL REFERENCES characters(character_id),
    current_episode INTEGER NOT NULL DEFAULT 1, current_turn INTEGER NOT NULL DEFAULT 0,
    affection INTEGER NOT NULL DEFAULT 20, trust INTEGER NOT NULL DEFAULT 20,
    status TEXT NOT NULL DEFAULT 'playing', ending_type TEXT, started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT, user_type TEXT, user_feedback TEXT
);
CREATE TABLE game_turns (
    turn_id TEXT PRIMARY KEY, game_id TEXT NOT NULL REFERENCES game_sessions(game_id),
    personality_type TEXT, turn_number INTEGER, user_utterance TEXT, ai_response TEXT, conversation_context TEXT,
    preference_match REAL, dislike_match REAL, empathy REAL, interest REAL, sincerity REAL, context_match REAL,
    empathy_agreement REAL, empathy_comfort REAL, empathy_encouragement REAL, empathy_advice REAL,
    repetition_count INTEGER, previous_affection INTEGER, previous_trust INTEGER,
    current_affection INTEGER, current_trust INTEGER, UNIQUE(game_id, turn_number)
);
'''


def run():
    with TemporaryDirectory() as temp:
        path = Path(temp) / 'test.sqlite3'
        character_ids = [str(uuid4()) for _ in range(4)]
        with sqlite3.connect(path) as connection:
            connection.executescript(SCHEMA)
            connection.executemany('INSERT INTO characters VALUES(?,?,?,?)', [
                (key, kind, f'{kind}-{sex}', sex) for key, (kind, sex) in zip(
                    character_ids, [(kind, sex) for kind in ('A','B') for sex in ('male','female')])])
        database = Database(connect=lambda: ConnectionAdapter(path))
        service = DBService(database, allow_plaintext=True)
        client = TestClient(create_app(service))

        def check(method, url, status=200, token=None, key=None, **kwargs):
            headers = {}
            if token:
                headers['Authorization'] = f'Bearer {token}'
            if key:
                headers['Idempotency-Key'] = key
            response = client.request(method, url, headers=headers, **kwargs)
            assert response.status_code == status, (method, url, response.status_code, response.text)
            print(method, url, status)
            return response

        def register(login_id):
            body = dict(login_id=login_id, password='test-only-123', name='테스트', age=25,
                        privacy_agreed=True, terms_agreed=True)
            user = check('POST', '/auth/signup', 201, json=body).json()
            assert 'password' not in user
            check('POST', '/auth/signup', 409, json=body)
            check('POST', '/auth/login', 401, json={'login_id': login_id, 'password': 'wrong'})
            auth = check('POST', '/auth/login', json={'login_id': login_id, 'password': body['password']}).json()
            assert auth['user']['user_id'] == user['user_id']
            assert 'password' not in auth['user']
            return auth['access_token'], user['user_id']

        assert check('GET','/health/db').json()['database'] == 'connected'
        token, user_id = register('test123')
        other, _ = register('test456')
        check('GET', '/characters', 401)
        assert len(check('GET', '/characters', token=token).json()) == 4
        game_id = str(uuid4())
        url = '/games/' + game_id
        body = dict(game_id=game_id, character_id=character_ids[0], language='en')
        game = check('POST', '/games', token=token, key=game_id, json=body).json()
        assert (game['current_turn'],game['current_episode'],game['affection'],game['trust']) == (0,1,20,20)
        assert game['opening_dialogue'] is None and game['turns'] == []
        assert check('POST', '/games', token=token, key=game_id, json=body).json() == game
        check('POST', '/games', 409, token=token, key=game_id, json={**body,'character_id':character_ids[1]})
        check('POST', '/games', 409, token=other, key=game_id, json=body)
        check('POST', '/games', 409, token=token, key=game_id, json={**body,'language':'ko'})
        check('GET', url, 404, token=other)
        check('GET', url+'/turns', 404, token=other)
        assert check('GET', url, token=token).json()['language'] == 'en'
        assert check('GET', url+'/turns', token=token).json() == []
        assert check('GET', '/games', token=token).json() == []  # 원본 SQL은 완료 게임만 조회
        check('POST', url+'/advance', 409, token=token, key=f'{game_id}:episode:1', json={'expected_episode':1})
        check('POST', url+'/opening', 501, token=token, key=f'{game_id}:opening:1', json={'expected_episode':1})
        req = str(uuid4())
        check('POST', url+'/turns', 501, token=token, key=req, json={'user_utterance':'안녕','expected_turn':1,'request_id':req})
        check('POST', url+'/analysis', 501, token=token, key=f'{game_id}:analysis')
        check('POST', url+'/tts', 501, token=token, json={'turn_number':1})
        with sqlite3.connect(path) as connection:
            assert connection.execute('SELECT count(*) FROM game_sessions').fetchone()[0] == 1
            assert connection.execute('SELECT current_turn, affection, trust FROM game_sessions').fetchone() == (0,20,20)
            assert connection.execute('SELECT count(*) FROM game_turns').fetchone()[0] == 0
            # 아래 데이터는 실제 AI 결과가 아닌 격리된 테스트 전용 데이터.
            for i in range(1,6):
                connection.execute('INSERT INTO game_turns VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (str(uuid4()), game_id, 'A', i, '테스트 발화', '테스트 응답', '내부 문맥', .5,0,.5,.5,.5,.5,None,None,None,None,0,20,20,20,20))
            connection.execute('UPDATE game_sessions SET current_turn=5 WHERE game_id=?',(game_id,))
        response = check('POST', url+'/advance', token=token, key=f'{game_id}:episode:1',json={'expected_episode':1}).json()
        assert response['current_episode'] == 2 and response['current_turn'] == 5
        assert check('POST', url+'/advance', token=token, key=f'{game_id}:episode:1',json={'expected_episode':1}).json() == response
        assert 'conversation_context' not in response['turns'][0] and 'empathy' not in response['turns'][0]
        with sqlite3.connect(path) as connection:
            for i in range(6,16):
                connection.execute('INSERT INTO game_turns VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (str(uuid4()), game_id, 'A', i, '테스트 발화', '테스트 응답', '내부 문맥', .5,0,.5,.5,.5,.5,None,None,None,None,0,20,20,20,20))
            connection.execute("UPDATE game_sessions SET current_turn=15, current_episode=3,status='completed',ending_type='stranger',completed_at=CURRENT_TIMESTAMP WHERE game_id=?",(game_id,))
        history = check('GET','/games',token=token).json()
        assert len(history) == 1 and history[0]['ending_type'] == '남남 엔딩'
        assert check('GET','/games',token=other).json() == []
        assert len(check('GET',url+'/turns',token=token).json()) == 15
        check('POST','/auth/logout',204,token=token)
        check('GET','/characters',401,token=token)
        locked = TestClient(create_app(DBService(database, allow_plaintext=False)))
        assert locked.post('/auth/login',json={'login_id':'test123','password':'test-only-123'}).status_code == 503
        def fail():
            raise DatabaseUnavailable('secret DB error')
        down = TestClient(create_app(DBService(Database(connect=fail), allow_plaintext=True)))
        r = down.get('/health/db')
        assert r.status_code == 503 and 'secret DB error' not in r.text
        print('All DB-service integration checks passed (SQLite adapter; not PostgreSQL).')


def test_db_service():
    run()


if __name__ == '__main__':
    run()
