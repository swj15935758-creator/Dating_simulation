import logging
from threading import Lock

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from backend.routers.common_auth_router import current_user
from backend.database.db import Database
from backend.core.config.characters import get_character as get_persona
from backend.core.config.episodes import get_episode
from backend.services.game_manager import create_game_state


router = APIRouter()
db = Database()
logger = logging.getLogger(__name__)
openings = {}
languages = {}
cache_lock = Lock()
ENDING_NAMES = {'lover': '연인 엔딩', 'flirting': '썸 엔딩', 'friend': '친구 엔딩', 'stranger': '남남 엔딩'}


def require_game(game):
    if game is None:
        raise HTTPException(404, '게임을 찾을 수 없습니다.')
    return game


def character_key(character):
    return character['personality_type'] + '_' + character['sex'].upper()


def build_state(game, character, turns):
    persona = get_persona(character_key(character))
    persona['character_name'] = character['name']
    state = create_game_state(persona)
    episode = game['current_episode']
    total_turn = game['current_turn']
    state.update(
        current_episode=episode,
        current_turn=total_turn - (episode - 1) * 5,
        total_turn=total_turn,
        affection=game['affection'],
        trust=game['trust'],
        is_finished=game['status'] == 'completed',
        can_transition=game['status'] == 'playing' and total_turn == episode * 5
    )
    for row in turns:
        number = row['turn_number']
        ep = (number - 1) // 5 + 1
        record = {
            'episode': ep, 'turn': (number - 1) % 5 + 1,
            'user_message': row['user_utterance'], 'character_message': row['ai_response'],
            'analysis': {'features': {key: row[key] for key in (
                'preference_match', 'dislike_match', 'empathy', 'interest', 'sincerity', 'context_match'
            )}}
        }
        state['conversation_history'].append(record)
        state['episode_history'][ep].append(record)
    with cache_lock:
        state['episode_openings'] = {
            ep: text for (gid, ep), text in openings.items() if gid == str(game['game_id'])
        }
    return state


@router.get('/characters')
def get_characters(user_id=Depends(current_user)):
    with db.transaction() as connection:
        return db.get_characters(connection)


def game_response(connection, user_id, game_id):
    game = require_game(db.get_game(connection, game_id, user_id))
    character = db.get_character(connection, game['character_id'])
    episode = game['current_episode']
    scene = get_episode(episode)
    with cache_lock:
        opening = openings.get((str(game_id), episode))
        language = languages.get(str(game_id), 'ko')
    return {
        **game,
        'sex': character['sex'],
        'language': language,
        'episode_name': scene['episode_name'],
        'scene_description': scene['scene_description'],
        'next_scene_description': get_episode(episode + 1)['scene_description'] if episode < 3 else None,
        'opening_dialogue': opening,
        'ending_type': ENDING_NAMES.get(game['ending_type'], game['ending_type']),
        'turns': db.get_turns(connection, game_id, user_id)
    }


def get_game(user_id, game_id):
    with db.transaction() as connection:
        return game_response(connection, user_id, game_id)


@router.get('/games')
def get_games(user_id=Depends(current_user)):
    with db.transaction() as connection:
        games = db.get_games(connection, user_id)
    for game in games:
        game['ending_type'] = ENDING_NAMES.get(game['ending_type'], game['ending_type'])
    return games


@router.get('/games/{game_id}/turns')
def get_turns(game_id: UUID, user_id=Depends(current_user)):
    with db.transaction() as connection:
        require_game(db.get_game(connection, game_id, user_id))
        return db.get_turns(connection, game_id, user_id)


def generate_opening(user_id, game_id, expected_episode):
    from backend.services.episode_manager import start_episode

    with db.transaction() as connection:
        game = require_game(db.lock_game(connection, game_id, user_id))
        episode = game['current_episode']
        if game['status'] != 'playing' or episode != expected_episode:
            raise HTTPException(409, '현재 에피소드가 일치하지 않습니다.')
        key = (str(game_id), episode)
        with cache_lock:
            cached = openings.get(key)
        if cached is None:
            if game['current_turn'] != (episode - 1) * 5:
                raise HTTPException(409, '이미 대화가 시작되었습니다.')
            character = db.get_character(connection, game['character_id'])
            state = build_state(game, character, db.get_turns(connection, game_id, user_id))
            result = start_episode(state)
            with cache_lock:
                openings[key] = result['opening_dialogue']
        return game_response(connection, user_id, game_id)


def try_opening(user_id, game_id):
    game = get_game(user_id, game_id)
    if game['status'] == 'playing' and game['current_turn'] == (game['current_episode'] - 1) * 5:
        try:
            return generate_opening(user_id, game_id, game['current_episode'])
        except Exception:
            logger.warning('오프닝 생성 실패: UI에서 재시도 가능')
    return game


@router.post('/games')
def start_game(data: dict, user_id=Depends(current_user)):
    game_id = UUID(str(data['game_id']))
    character_id = UUID(str(data['character_id']))
    language = data.get('language', 'ko')
    if language not in ('ko', 'en'):
        raise HTTPException(400, '지원하지 않는 언어입니다.')
    with db.transaction() as connection:
        if db.get_character(connection, character_id) is None:
            raise HTTPException(404, '캐릭터를 찾을 수 없습니다.')
        db.insert_game(connection, game_id, user_id, character_id)
        game = db.lock_game(connection, game_id, user_id)
        if game is None or str(game['character_id']) != str(character_id):
            raise HTTPException(409, '게임 시작 요청이 충돌했습니다.')
        with cache_lock:
            known = languages.get(str(game_id))
            if known is not None and known != language:
                raise HTTPException(409, '이전 요청과 언어가 다릅니다.')
            languages[str(game_id)] = language
    return try_opening(user_id, game_id)


@router.post('/games/{game_id}/turns')
def process_turn(game_id: UUID, data: dict, user_id=Depends(current_user)):
    from backend.services.conversation_manager import process_user_turn

    number = data['expected_turn']
    utterance = data['user_utterance'].strip()
    if not 1 <= len(utterance) <= 200:
        raise HTTPException(400, '대화는 1~200자여야 합니다.')
    with db.transaction() as connection:
        game = require_game(db.lock_game(connection, game_id, user_id))
        if number <= game['current_turn']:
            previous = db.get_turn_by_number(connection, game_id, user_id, number)
            if previous and previous['user_utterance'] == utterance:
                return game_response(connection, user_id, game_id)
            raise HTTPException(409, '이미 처리된 턴입니다.')
        if (game['status'] != 'playing' or number != game['current_turn'] + 1
                or number > game['current_episode'] * 5 or number > 15):
            raise HTTPException(409, '현재 턴을 진행할 수 없습니다.')
        character = db.get_character(connection, game['character_id'])
        state = build_state(game, character, db.get_turns(connection, game_id, user_id))
        result = process_user_turn(state, utterance)
        saved = db.insert_game_turn(connection, game_id, user_id, game['personality_type'], number, utterance, result['db_result'])
        if saved is None:
            raise HTTPException(409, '대화 저장이 충돌했습니다.')
        if number == 15:
            updated = db.complete_game(connection, game_id, user_id)
        else:
            updated = db.update_game_turn(connection, game_id, user_id, number)
        if updated is None:
            raise HTTPException(409, '게임 상태 갱신에 실패했습니다.')
        return game_response(connection, user_id, game_id)


@router.post('/games/{game_id}/advance')
def advance_episode(game_id: UUID, data: dict, user_id=Depends(current_user)):
    expected_episode = data['expected_episode']
    with db.transaction() as connection:
        game = require_game(db.lock_game(connection, game_id, user_id))
        if expected_episode not in (1, 2):
            raise HTTPException(409, '이동할 다음 에피소드가 없습니다.')
        if game['current_episode'] == expected_episode + 1 and game['status'] == 'playing':
            pass
        elif db.advance_episode(connection, game_id, user_id, expected_episode) is None:
            raise HTTPException(409, '에피소드를 이동할 수 없습니다.')
    return try_opening(user_id, game_id)


@router.post('/games/{game_id}/tts')
def generate_speech(game_id: UUID, data: dict, user_id=Depends(current_user)):
    from backend.routers.voice import synthesize_npc

    with db.transaction() as connection:
        game = require_game(db.get_game(connection, game_id, user_id))
        character = db.get_character(connection, game['character_id'])
        if 'turn_number' in data:
            turn = db.get_turn_by_number(connection, game_id, user_id, data['turn_number'])
            if turn is None:
                raise HTTPException(404, '대사를 찾을 수 없습니다.')
            text, affinity = turn['ai_response'], turn['current_affection']
        else:
            episode = data['expected_episode']
            with cache_lock:
                text = openings.get((str(game_id), episode))
            if episode != game['current_episode'] or not text:
                raise HTTPException(404, '오프닝을 찾을 수 없습니다.')
            affinity = game['affection']
    result = synthesize_npc(text, character_key(character), 'ko', affinity)
    if not result.ok:
        raise HTTPException(503, '음성 합성에 실패했습니다. 텍스트로 진행하세요.')
    return Response(content=result.audio, media_type=result.mime)


@router.get('/games/{game_id}')
def game(game_id: UUID, user_id=Depends(current_user)):
    return get_game(user_id, game_id)


@router.post('/games/{game_id}/opening')
def opening(game_id: UUID, data: dict, user_id=Depends(current_user)):
    return generate_opening(user_id, game_id, data['expected_episode'])


@router.post('/games/{game_id}/analysis')
def analysis(game_id: UUID, user_id=Depends(current_user)):
    get_game(user_id, game_id)
    raise HTTPException(501, '사용자 유형 분석은 추후 연결 예정입니다.')
