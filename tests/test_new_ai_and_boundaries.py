from pathlib import Path
import sys
import importlib.util
from types import ModuleType
from unittest.mock import patch

import pytest
from backend.integrations.ai import AIIntegration
from backend.services.empathy_service import predict_empathy_types
from backend.score.predictor import FEATURE_COLUMNS, LLM_FEATURES, EMPATHY_FEATURES, validate_features
from backend.score.prompts.prompt_builder import build_opening_messages, build_response_messages, build_analysis_messages


def test_real_empathy():
    result = predict_empathy_types({}, '요즘 힘들어', '많이 힘들었겠네요. 이야기해도 괜찮아요.')
    assert set(result['scores']) == set(EMPATHY_FEATURES)
    assert all(0 <= n <= 1 for n in result['scores'].values())


@pytest.mark.parametrize('kind', ['A', 'B'])
def test_new_ai_pipeline(kind):
    from backend.services import llm_service
    game = {'current_episode': 1, 'current_turn': 1, 'affection': 20, 'trust': 20}
    character = {'personality_type': kind, 'sex': 'female', 'name': '테스트'}
    previous = [{'turn_number': 1, 'user_utterance': '안녕', 'ai_response': '반가워요'}]
    analysis = {'features': dict.fromkeys(LLM_FEATURES, .5)}
    with patch.object(llm_service, 'call_gpt_json', side_effect=[{'reply': '많이 힘들었겠어요.'}, analysis]) as mock:
        result = AIIntegration().turn(game, character, previous, 'ko', '안녕', '요즘 힘들어요')
    assert mock.call_count == 2
    assert all(key in result for key in FEATURE_COLUMNS)
    validate_features({key: result[key] for key in FEATURE_COLUMNS})
    assert result['ai_response'] == '많이 힘들었겠어요.'
    assert 10 <= result['current_affection'] <= 30
    assert 10 <= result['current_trust'] <= 30


@pytest.mark.parametrize('episode', [1, 2, 3])
@pytest.mark.parametrize('language', ['ko', 'en'])
def test_prompt_builder(episode, language):
    from backend.score.config.characters import get_character
    from backend.score.config.episodes import get_episode
    persona = {**get_character('A_FEMALE'), 'language': language}
    ep = get_episode(episode)
    context = {'current_episode': episode, 'conversation_count': episode * 5 - 1, 'conversation_history': []}
    opening = build_opening_messages(persona, context, ep)
    reply = build_response_messages(persona, context, ep, '테스트', True)
    analysis = build_analysis_messages(persona, context, ep, '테스트', '응답')
    for messages in (opening, reply, analysis):
        assert [m['role'] for m in messages] == ['system', 'user']
        assert all(isinstance(m['content'], str) and m['content'] for m in messages)
    assert '마지막 대화 규칙' in reply[0]['content']
    if language == 'en':
        assert 'ENGLISH' in reply[0]['content']
    if episode == 3:
        assert '최종 만남' in reply[0]['content']


@pytest.mark.parametrize('turn,episode,status,destination', [(5,1,'playing','result'),(10,2,'playing','result'),(15,3,'completed','ending')])
def test_final_reply_screen_before_transition(monkeypatch, turn, episode, status, destination):
    class State(dict):
        __getattr__ = dict.__getitem__
        __setattr__ = dict.__setitem__
    fake = ModuleType('streamlit')
    fake.session_state = State(ui={'page': 'play'})
    fake.rerun = lambda: None
    monkeypatch.setitem(sys.modules, 'streamlit', fake)
    path = Path(__file__).resolve().parents[1] / 'src/frontend/session.py'
    spec = importlib.util.spec_from_file_location('test_session', path)
    session = importlib.util.module_from_spec(spec); spec.loader.exec_module(session)
    g = {'game_id': 'game1', 'status': status, 'current_turn': turn, 'current_episode': episode,
         'turns': [{'turn_number': turn, 'ai_response': '마지막 답변'}]}
    session.apply(g)
    assert session.S.ui['page'] == 'play'
    assert session.S.game['turns'][-1]['ai_response'] == '마지막 답변'
    assert session.boundary_key(g) is not None
    session.confirm_boundary(g)
    assert session.S.ui['page'] == destination
    assert session.expected_game_page(g) == destination
    assert session.expected_game_page({**g, 'game_id': 'different'}) == 'play'
