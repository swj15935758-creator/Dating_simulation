from contextlib import contextmanager
from pathlib import Path

try:
    from psycopg import Error as PsycopgError
except ImportError:
    class PsycopgError(Exception):
        pass


SQL_DIR = Path(__file__).resolve().parent


class DatabaseUnavailable(Exception):
    pass


def open_connection():
    try:
        from .connection import get_connection
        return get_connection()
    except (ImportError, ValueError, PsycopgError, OSError) as exc:
        raise DatabaseUnavailable('DB 연결 또는 설정 오류') from exc


class Database:
    def __init__(self, connect=None):
        self.connect = connect or open_connection

    @contextmanager
    def transaction(self):
        try:
            # psycopg 연결의 with 블록은 성공 시 commit, 실패 시 rollback, 종료 시 close한다.
            with self.connect() as connection:
                yield connection
        except (PsycopgError, OSError) as exc:
            raise DatabaseUnavailable('DB 실행 오류') from exc

    def query(self, connection, sql_file, params=(), many=False):
        sql = (SQL_DIR / sql_file).read_text(encoding='utf-8-sig')
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            columns = [column.name for column in cursor.description]
            if many:
                return [dict(zip(columns, row)) for row in cursor.fetchall()]
            row = cursor.fetchone()
            return dict(zip(columns, row)) if row is not None else None

    def ping(self):
        with self.transaction() as connection:
            with connection.cursor() as cursor:
                cursor.execute('SELECT 1')
                return cursor.fetchone()[0] == 1

    def insert_user(self, connection, login_id, password, name, age):
        return self.query(connection, 'insert/insert_user.sql', (login_id, password, name, age))

    def login_user(self, connection, login_id, password):
        return self.query(connection, 'get/get_login_user.sql', (login_id, password))

    def get_user(self, connection, user_id):
        return self.query(connection, 'get/get_user_by_id.sql', (user_id,))

    def get_characters(self, connection):
        return self.query(connection, 'get/get_all_characters.sql', many=True)

    def get_character(self, connection, character_id):
        return self.query(connection, 'get/get_character_by_id.sql', (character_id,))

    def insert_game(self, connection, game_id, user_id, character_id, language="ko"):
        return self.query(connection, 'insert/insert_game_session.sql', (game_id, user_id, character_id, language))

    def get_game(self, connection, game_id, user_id):
        return self.query(connection, 'get/get_game_session_by_id.sql', (game_id, user_id))

    def get_games(self, connection, user_id):
        return self.query(connection, 'get/get_game_history.sql', (user_id,), many=True)

    def get_history_analysis(self, connection, user_id, character_id=None):
        return self.query(connection, 'get/get_history_analysis.sql', (user_id, character_id, character_id))

    def set_missing_game_language(self, connection, game_id, user_id, language):
        return self.query(connection, 'update/set_missing_game_language.sql', (language, game_id, user_id))

    def get_turns(self, connection, game_id, user_id):
        return self.query(connection, 'get/get_game_turns.sql', (game_id, user_id), many=True)

    def lock_game(self, connection, game_id, user_id):
        return self.query(connection, 'get/get_game_session_for_update.sql', (game_id, user_id))

    def advance_episode(self, connection, game_id, user_id, expected_episode):
        return self.query(connection, 'update/update_current_episode.sql', (game_id, user_id, expected_episode))

    def get_turn_by_number(self, connection, game_id, user_id, turn_number):
        return self.query(connection, 'get/get_turn_by_number.sql', (game_id, user_id, turn_number))

    def insert_game_turn(self, connection, game_id, user_id, personality_type, turn_number, utterance, result):
        keys = (
            # 대화 기록
            'ai_response',
            'conversation_context',

            # LLM 분석값 (6개)
            'preference_match',
            'dislike_match',
            'empathy',
            'interest',
            'sincerity',
            'context_match',

            # AI Hub 공감 유형 분석값
            'empathy_agreement',
            'empathy_comfort',
            'empathy_encouragement',
            'empathy_advice',

            # Python 분석값
            'repetition_count',

            # 이전 점수
            'previous_affection',
            'previous_trust',

            # XGBoost 원본 예측 변화량
            'affection_change',
            'trust_change',

            # 최종 반영 점수
            'current_affection',
            'current_trust'
        )

        return self.query(
            connection,
            'insert/insert_game_turn.sql',
            (
                game_id,
                user_id,
                personality_type,
                turn_number,
                utterance,
                *(result[key] for key in keys)
            )
        )


    def update_game_turn(self, connection, game_id, user_id, turn_number):
        return self.query(connection, 'update/update_game_turn.sql', (game_id, user_id, turn_number))

    def complete_game(self, connection, game_id, user_id):
        return self.query(connection, 'update/update_complete_game_session.sql', (game_id, user_id))

    def update_user_type(self, connection, game_id, user_id, user_type):
        return self.query(connection, 'update/update_user_type.sql', (user_type, game_id, user_id))
