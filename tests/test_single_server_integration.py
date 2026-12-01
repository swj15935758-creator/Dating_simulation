from pathlib import Path
import sys
from types import SimpleNamespace, ModuleType
from uuid import uuid4
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from backend.api_server import app, create_app
from backend.score import predictor
from backend.services import score_service
from backend.integrations.ai import AIIntegration
from backend.schemas.ui05_speech_schema import TTSRequest

FEATURES = dict(zip(predictor.FEATURE_COLUMNS, [.8, .1, .7, .8, .9, .9, .2, .3, .4, .5, 0, 20, 20]))


@pytest.fixture(scope='module', autouse=True)
def models():
    predictor.load_models()
    yield
    predictor.MODELS.clear()


@pytest.mark.parametrize('kind', ['A', 'B'])
def test_real_model(kind):
    raw = predictor.predict_score(kind, FEATURES)
    rounded = score_service.predict_score(kind, FEATURES)
    assert raw['personality_type'] == kind
    for key in ('affection_change', 'trust_change'):
        assert -10 <= raw[key] <= 10
        assert rounded[key] == round(raw[key])
        assert type(rounded[key]) is int


def test_one_model_load():
    before = predictor.MODELS['A']['affection']
    with patch.object(predictor.joblib, 'load', side_effect=AssertionError('duplicate load')):
        predictor.load_models()
        predictor.predict_score('A', FEATURES)
    assert predictor.MODELS['A']['affection'] is before


def test_single_swagger():
    with TestClient(app) as client:
        assert client.get('/health').status_code == 200
        assert client.get('/health/score').json()['models_loaded'] is True
        paths = client.get('/openapi.json').json()['paths']
        assert '/score' in paths and '/speech/transcribe' in paths
        assert client.post('/score', json={'personality_type':'A','features':FEATURES}).status_code == 401


def test_score_contract_and_tts_routes():
    user_id, game_id = uuid4(), uuid4()
    calls = []
    class Fake:
        def authenticate(self, token):
            return user_id if token == 'test' else None
        def generate_speech(self, uid, gid, turn):
            calls.append((uid, gid, 'turn', turn)); return b'fake-mp3'
        def generate_opening_speech(self, uid, gid, episode):
            calls.append((uid, gid, 'opening', episode)); return b'fake-mp3'
    with TestClient(create_app(Fake())) as client:
        headers = {'Authorization':'Bearer test'}
        result = client.post('/score', headers=headers, json={'personality_type':'B','features':FEATURES})
        assert result.status_code == 200 and result.json() == predictor.predict_score('B', FEATURES)
        assert client.post('/score', headers=headers, json={'personality_type':'A','features':{}}).status_code == 400
        path = f'/games/{game_id}/tts'
        for body in ({'turn_number':5}, {'opening_episode':2}):
            response = client.post(path, headers=headers, json=body)
            assert response.status_code == 200 and response.headers['content-type'] == 'audio/mpeg'
        for body in ({}, {'turn_number':5, 'opening_episode':2}, {'turn_number':0}, {'opening_episode':4}):
            assert client.post(path, headers=headers, json=body).status_code == 422
        assert client.post(path, json={'turn_number':5}).status_code == 401
    assert calls == [(user_id,game_id,'turn',5),(user_id,game_id,'opening',2)]


def test_turn_direct_prediction_without_http():
    calls = []
    module = ModuleType('backend.services.llm_service')
    def reply(*args, **kwargs):
        calls.append('reply'); return '반가워요!'
    def analyze(*args, **kwargs):
        calls.append('analysis'); return {'features':{k:FEATURES[k] for k in predictor.FEATURE_COLUMNS[:6]}}
    module.generate_character_response = reply
    module.analyze_conversation = analyze
    game = {'current_episode':1,'current_turn':0,'affection':20,'trust':20}
    character = {'personality_type':'A','sex':'female','name':'한서윤'}
    with patch.dict(sys.modules, {'backend.services.llm_service':module}):
        with patch('backend.services.empathy_service.predict_empathy_types', return_value={'scores': {k: FEATURES[k] for k in predictor.EMPATHY_FEATURES}}), patch('requests.post', side_effect=AssertionError('HTTP score request')):
            result = AIIntegration().turn(game,character,[],'ko','안녕하세요','반가워요')
    expected = score_service.predict_score('A',FEATURES)
    assert calls == ['reply','analysis']
    assert result['current_affection'] == 20 + expected['affection_change']
    assert result['current_trust'] == 20 + expected['trust_change']


def test_tts_input_validation():
    assert TTSRequest(turn_number=15).turn_number == 15
    assert TTSRequest(opening_episode=3).opening_episode == 3


def test_ui_voice_rerun_dedup(monkeypatch):
    import importlib.util
    class State(dict):
        __getattr__ = dict.__getitem__
        __setattr__ = dict.__setitem__
    state = State()
    events = []
    fake_st = ModuleType('streamlit')
    fake_st.checkbox = lambda *a, **k: True
    fake_st.button = lambda *a, **k: False
    fake_st.audio = lambda *a, **k: events.append(('play', k['autoplay']))
    fake_st.caption = lambda *a, **k: None
    fake_session = ModuleType('session'); fake_session.S = state
    fake_actions = ModuleType('ui_actions')
    fake_actions.act = lambda fn: (True, fn())
    fake_actions.call = lambda *a, **k: events.append(('request', k['payload'])) or b'mp3'
    fake_actions.gamepath = lambda g: '/games/' + g['game_id']
    fake_design = ModuleType('css.ui00_design'); fake_design.T = {}; fake_design.asset = lambda p: None
    for name, mod in {'streamlit':fake_st,'session':fake_session,'ui_actions':fake_actions,'css.ui00_design':fake_design}.items():
        monkeypatch.setitem(sys.modules,name,mod)
    path = Path(__file__).resolve().parents[1] / 'src/frontend/components/common_audio.py'
    spec = importlib.util.spec_from_file_location('audio_under_test', path)
    audio = importlib.util.module_from_spec(spec); spec.loader.exec_module(audio)
    g={'game_id':'test','current_episode':1,'opening_dialogue':'안녕'}
    audio.npc_audio(g); audio.npc_audio(g)
    row = {'turn_number':1,'ai_response':'반가워요'}
    audio.npc_audio(g,[row]); audio.npc_audio(g,[row])
    assert [e for e in events if e[0]=='request'] == [('request',{'opening_episode':1}),('request',{'turn_number':1})]
    assert [e[1] for e in events if e[0]=='play'] == [True,False,True,False]
