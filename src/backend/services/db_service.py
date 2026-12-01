import os
from threading import Lock
from uuid import UUID

from fastapi import HTTPException

from ..core.episode_config import EPISODES
from ..core.security import TokenStore
from ..database.db import Database
from ..schemas.common_game_schema import GameResponse, GameSummaryResponse, TurnResponse


class DBService:
    def __init__(self, database=None, allow_plaintext=None):
        self.database = database or Database()
        self.tokens = TokenStore()
        self.allow_plaintext = allow_plaintext
        self.languages = {}
        self.language_lock = Lock()
        self.start_lock = Lock()

    def _check_dev_auth(self):
        allowed = self.allow_plaintext
        if allowed is None:
            allowed = os.getenv('HEARTLINE_ALLOW_PLAINTEXT_PASSWORDS') == '1'
        if not allowed:
            raise HTTPException(503, '현재 DB는 개발용 원문 비밀번호 구조입니다. 개발 환경에서만 명시적으로 허용하세요.')

    def database_health(self):
        return self.database.ping()

    def signup(self, data):
        self._check_dev_auth()
        with self.database.transaction() as connection:
            user = self.database.insert_user(connection, data.login_id,
                data.password.get_secret_value(), data.name, data.age)
            if user is None:
                raise HTTPException(409, '이미 사용 중인 아이디입니다.')
        return user

    def login(self, data):
        self._check_dev_auth()
        with self.database.transaction() as connection:
            match = self.database.login_user(connection, data.login_id, data.password.get_secret_value())
            if match is None:
                raise HTTPException(401, '아이디 또는 비밀번호가 올바르지 않습니다.')
            user = self.database.get_user(connection, match['user_id'])
            if user is None:
                raise HTTPException(401, '아이디 또는 비밀번호가 올바르지 않습니다.')
        return {'user': user, 'access_token': self.tokens.issue(user['user_id'])}

    def authenticate(self, token):
        user_id = self.tokens.authenticate(token)
        if user_id is None:
            return None
        with self.database.transaction() as connection:
            if self.database.get_user(connection, user_id) is None:
                self.tokens.revoke(token)
                return None
        return user_id

    def logout(self, user_id, token):
        self.tokens.revoke(token)

    def get_characters(self, user_id):
        with self.database.transaction() as connection:
            characters = self.database.get_characters(connection)
        expected = {(kind, sex) for kind in ('A', 'B') for sex in ('male', 'female')}
        if len(characters) != 4 or {(c['personality_type'], c['sex']) for c in characters} != expected:
            raise HTTPException(503, '캐릭터 초기 데이터 4종을 등록해야 합니다.')
        return characters

    def _owned_game(self, connection, user_id, game_id, lock=False):
        if lock:
            game = self.database.lock_game(connection, game_id, user_id)
        else:
            game = self.database.get_game(connection, game_id, user_id)
        if game is None:
            raise HTTPException(404, '게임을 찾을 수 없습니다.')
        return game

    def _game_response(self, connection, user_id, game_id, language=None):
        game = self._owned_game(connection, user_id, game_id)
        character = self.database.get_character(connection, game['character_id'])
        if character is None:
            raise HTTPException(503, '캐릭터 데이터가 없습니다.')
        episode = game['current_episode']
        if language is None:
            with self.language_lock:
                language = self.languages.get(str(game_id), 'ko')
        turns = self.database.get_turns(connection, game_id, user_id)
        # 응답 형식은 DB 커밋 전에 검증한다. 내부 특징값은 TurnResponse에서 제거된다.
        return GameResponse.model_validate({
            **game, 'sex': character['sex'], 'language': language,
            **EPISODES[episode], 'opening_dialogue': None,
            'next_scene_description': EPISODES.get(episode + 1, {}).get('scene_description', ''),
            'turns': turns,
        }).model_dump()

    def start_game(self, user_id, data, key):
        # 같은 game_id 재요청은 새 행을 만들지 않는다. 소유자와 캐릭터는 DB 기준으로 검사한다.
        game_key = str(data.game_id)
        with self.start_lock:
            with self.language_lock:
                known_language = self.languages.get(game_key)
            with self.database.transaction() as connection:
                if self.database.get_character(connection, data.character_id) is None:
                    raise HTTPException(404, '캐릭터를 찾을 수 없습니다.')
                self.database.insert_game(connection, data.game_id, user_id, data.character_id)
                game = self.database.get_game(connection, data.game_id, user_id)
                if game is None or UUID(str(game['character_id'])) != data.character_id:
                    raise HTTPException(409, '게임 시작 요청이 충돌했습니다.')
                if known_language is not None and known_language != data.language:
                    raise HTTPException(409, '이전 게임 시작 요청과 언어가 다릅니다.')
                response = self._game_response(connection, user_id, data.game_id, data.language)
            with self.language_lock:
                self.languages[game_key] = data.language
        return response

    def get_games(self, user_id):
        with self.database.transaction() as connection:
            games = self.database.get_games(connection, user_id)
            return [GameSummaryResponse.model_validate(game).model_dump() for game in games]

    def get_game(self, user_id, game_id):
        with self.database.transaction() as connection:
            return self._game_response(connection, user_id, game_id)

    def get_turns(self, user_id, game_id):
        with self.database.transaction() as connection:
            self._owned_game(connection, user_id, game_id)
            rows = self.database.get_turns(connection, game_id, user_id)
            return [TurnResponse.model_validate(row).model_dump() for row in rows]

    def advance_episode(self, user_id, game_id, data, key):
        with self.database.transaction() as connection:
            game = self._owned_game(connection, user_id, game_id, lock=True)
            expected = data.expected_episode
            if expected not in (1, 2) or game['status'] != 'playing':
                raise HTTPException(409, '다음 에피소드로 이동할 수 없습니다.')
            if game['current_episode'] == expected + 1 and game['current_turn'] >= expected * 5:
                pass  # 같은 전환 요청 재시도: 기존 결과 반환
            elif game['current_episode'] == expected and game['current_turn'] == expected * 5:
                if self.database.advance_episode(connection, game_id, user_id, expected) is None:
                    raise HTTPException(409, '에피소드 이동 상태가 변경되었습니다.')
            else:
                raise HTTPException(409, '에피소드 또는 턴 상태가 일치하지 않습니다.')
            return self._game_response(connection, user_id, game_id)

    def _pending_game(self, user_id, game_id, message):
        with self.database.transaction() as connection:
            self._owned_game(connection, user_id, game_id)
        raise HTTPException(501, message)

    def process_turn(self, user_id, game_id, data, key):
        return self._pending_game(user_id, game_id, 'AI 대화 및 점수 서비스가 아직 연결되지 않았습니다.')

    def generate_opening(self, user_id, game_id, data, key):
        return self._pending_game(user_id, game_id, 'AI 오프닝 서비스가 아직 연결되지 않았습니다.')

    def analyze_game(self, user_id, game_id, key):
        return self._pending_game(user_id, game_id, '대화 유형 분석 서비스가 아직 연결되지 않았습니다.')

    def transcribe_audio(self, user_id, audio, language):
        raise HTTPException(501, 'STT 서비스가 아직 연결되지 않았습니다.')

    def generate_speech(self, user_id, game_id, turn_number):
        return self._pending_game(user_id, game_id, 'TTS 서비스가 아직 연결되지 않았습니다.')
