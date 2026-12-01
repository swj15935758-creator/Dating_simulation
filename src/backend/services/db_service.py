import os
import logging
from threading import Lock, RLock
from uuid import UUID
from types import SimpleNamespace

from fastapi import HTTPException

from ..core.episode_config import EPISODES
from ..core.security import TokenStore
from ..database.db import Database, DatabaseUnavailable
from ..schemas.common_game_schema import GameResponse, GameSummaryResponse, TurnResponse


class DBService:
    def __init__(self, database=None, allow_plaintext=None, ai=None, voice=None):
        self.database = database or Database()
        self.tokens = TokenStore()
        self.allow_plaintext = allow_plaintext
        self.languages = {}
        self.language_lock = Lock()
        self.start_lock = Lock()
        self.ai = ai
        self.voice = voice
        self.openings = {}
        self.game_locks = [RLock() for _ in range(64)]

    def _game_lock(self, game_id):
        return self.game_locks[UUID(str(game_id)).int % len(self.game_locks)]

    def _language(self, game_id):
        with self.language_lock:
            return self.languages.get(str(game_id), 'ko')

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
            **EPISODES[episode], 'opening_dialogue': self.openings.get((str(game_id), episode)),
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
        return self._try_opening(user_id, data.game_id, response)

    def _try_opening(self, user_id, game_id, response):
        episode = response['current_episode']
        if self.ai is not None and response['status'] == 'playing' and response['current_turn'] == (episode-1)*5:
            try:
                return self.generate_opening(user_id, game_id, SimpleNamespace(expected_episode=episode), None)
            except HTTPException as exc:
                if exc.status_code not in (502, 503):
                    raise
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
        with self._game_lock(game_id):
            response = self._advance_episode(user_id, game_id, data, key)
            return self._try_opening(user_id, game_id, response)

    def _advance_episode(self, user_id, game_id, data, key):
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

    def _snapshot(self, user_id, game_id):
        with self.database.transaction() as connection:
            game = self._owned_game(connection, user_id, game_id)
            character = self.database.get_character(connection, game['character_id'])
            turns = self.database.get_turns(connection, game_id, user_id)
        if character is None:
            raise HTTPException(503, '캐릭터 데이터가 없습니다.')
        if [r['turn_number'] for r in turns] != list(range(1, game['current_turn']+1)):
            raise HTTPException(409, '게임의 턴 기록이 일치하지 않습니다.')
        if turns and (turns[-1]['current_affection'], turns[-1]['current_trust']) != (game['affection'], game['trust']):
            raise HTTPException(409, '게임 점수와 마지막 턴이 일치하지 않습니다.')
        return game, character, turns

    def process_turn(self, user_id, game_id, data, key):
        if self.ai is None:
            return self._pending_game(user_id, game_id, 'AI 대화 및 점수 서비스가 아직 연결되지 않았습니다.')
        with self._game_lock(game_id):
            game, character, turns = self._snapshot(user_id, game_id)
            expected = data.expected_turn
            if expected <= game['current_turn']:
                if turns[expected-1]['user_utterance'] != data.user_utterance:
                    raise HTTPException(409, '이미 저장된 턴과 발화가 다릅니다.')
                return self.get_game(user_id, game_id)
            episode = game['current_episode']
            if game['status'] != 'playing' or expected != game['current_turn']+1 or not (episode-1)*5 < expected <= episode*5:
                raise HTTPException(409, '현재 게임에서 진행할 수 없는 턴입니다.')
            opening = self.openings.get((str(game_id), episode))
            if not opening and expected == (episode-1)*5+1:
                raise HTTPException(409, '오프닝을 먼저 생성해 주세요.')
            result = self.ai.turn(game, character, turns, self._language(game_id), opening, data.user_utterance)
            with self.database.transaction() as connection:
                locked = self._owned_game(connection, user_id, game_id, lock=True)
                old = self.database.get_turn_by_number(connection, game_id, user_id, expected)
                if old is not None:
                    if old['user_utterance'] != data.user_utterance:
                        raise HTTPException(409, '이미 저장된 턴과 발화가 다릅니다.')
                    return self._game_response(connection, user_id, game_id)
                keys = ('current_episode','current_turn','affection','trust','status','personality_type','character_id')
                if any(locked[k] != game[k] for k in keys):
                    raise HTTPException(409, '게임 상태가 변경되었습니다. 다시 조회해 주세요.')
                if self.database.insert_game_turn(connection, game_id, user_id, character['personality_type'], expected, data.user_utterance, result) is None:
                    raise HTTPException(409, '턴 저장 조건이 일치하지 않습니다.')
                updated = (self.database.complete_game(connection, game_id, user_id) if expected == 15 else
                           self.database.update_game_turn(connection, game_id, user_id, expected))
                if updated is None:
                    raise HTTPException(409, '게임 점수 갱신에 실패했습니다.')
                response = self._game_response(connection, user_id, game_id)
            if expected == 15:
                try:
                    return self.analyze_game(user_id, game_id, None)
                except (HTTPException, DatabaseUnavailable):
                    # 엔딩은 이미 커밋됨. 분석만 이력 화면에서 재시도한다.
                    logging.getLogger(__name__).warning("완료 게임 대화 분석 실패: 분석 재시도 필요")
            return response

    def generate_opening(self, user_id, game_id, data, key):
        if self.ai is None:
            return self._pending_game(user_id, game_id, 'AI 오프닝 서비스가 아직 연결되지 않았습니다.')
        with self._game_lock(game_id):
            game, character, turns = self._snapshot(user_id, game_id)
            episode = game['current_episode']
            if game['status'] != 'playing' or data.expected_episode != episode:
                raise HTTPException(409, '현재 에피소드와 일치하지 않습니다.')
            cache_key = (str(game_id), episode)
            if cache_key not in self.openings:
                if game['current_turn'] != (episode-1)*5:
                    raise HTTPException(409, '이미 시작된 에피소드의 오프닝은 재생성하지 않습니다.')
                text = self.ai.opening(game, character, turns, self._language(game_id))
                self.openings[cache_key] = text
            return self.get_game(user_id, game_id)

    def analyze_game(self, user_id, game_id, key):
        if self.ai is None:
            return self._pending_game(user_id, game_id, '대화 유형 분석 서비스가 아직 연결되지 않았습니다.')
        with self._game_lock(game_id):
            game, _, turns = self._snapshot(user_id, game_id)
            if game['status'] != 'completed' or len(turns) != 15:
                raise HTTPException(409, '완료된 15턴 게임만 분석할 수 있습니다.')
            if game['user_type'] is not None:
                return self.get_game(user_id, game_id)
            result = self.ai.analyze(turns)
            with self.database.transaction() as connection:
                locked = self._owned_game(connection, user_id, game_id, lock=True)
                if locked['status'] != 'completed':
                    raise HTTPException(409, '완료된 게임만 분석할 수 있습니다.')
                if locked['user_type'] is None and self.database.update_user_type(connection, game_id, user_id, result) is None:
                    raise HTTPException(409, '분석 결과 저장 조건이 일치하지 않습니다.')
                return self._game_response(connection, user_id, game_id)

    def transcribe_audio(self, user_id, audio, language):
        if self.voice is None:
            raise HTTPException(501, 'STT 서비스가 아직 연결되지 않았습니다.')
        return self.voice.transcribe(audio, language)

    def generate_speech(self, user_id, game_id, turn_number):
        if self.voice is None:
            return self._pending_game(user_id, game_id, 'TTS 서비스가 아직 연결되지 않았습니다.')
        with self.database.transaction() as connection:
            game = self._owned_game(connection, user_id, game_id)
            turn = self.database.get_turn_by_number(connection, game_id, user_id, turn_number)
            character = self.database.get_character(connection, game['character_id'])
            if turn is None or turn_number > game['current_turn'] or character is None:
                raise HTTPException(404, '완료된 대화 턴을 찾을 수 없습니다.')
        return self.voice.synthesize(turn['ai_response'], character, self._language(game_id), turn['current_affection'])

    def generate_opening_speech(self, user_id, game_id, episode):
        if self.voice is None:
            return self._pending_game(user_id, game_id, 'TTS 서비스가 아직 연결되지 않았습니다.')
        with self.database.transaction() as connection:
            game = self._owned_game(connection, user_id, game_id)
            character = self.database.get_character(connection, game['character_id'])
            text = self.openings.get((str(game_id), episode))
            if game['current_episode'] != episode or game['current_turn'] != (episode - 1) * 5 or not text or character is None:
                raise HTTPException(404, '현재 에피소드의 오프닝 대사를 찾을 수 없습니다.')
        return self.voice.synthesize(text, character, self._language(game_id), game['affection'])
