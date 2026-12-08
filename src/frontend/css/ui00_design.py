import json, base64, mimetypes
from pathlib import Path
import streamlit as st
ROOT = Path(__file__).resolve().parents[1]
THEME_FILE = ROOT / 'css' / 'theme.json'
T = json.loads(THEME_FILE.read_text(encoding='utf-8'))

def asset(path):
    return ROOT / path if path else None


def uri(path):
    p = asset(path)
    if p and p.is_file():
        return f'data:{mimetypes.guess_type(p.name)[0] or "application/octet-stream"};base64,' + base64.b64encode(p.read_bytes()).decode()
    return ''



PAGE_FILES = {
    'start': 'ui01_start',
    'signup': 'ui02_signup',
    'login': 'ui03_login',
    'game_guide': 'ui03_1_game-guide-detailed',
    'characters': 'ui04_character',
    'play': 'ui05_game',
    'result': 'ui06_transition',
    'ending': 'ui07_ending',
    'history': 'ui08_history',
    'history_detail': 'ui09_history_detail',
    'history_analysis': 'ui10_history_analysis'
}


def css(page):
    style = (ROOT / 'css' / 'ui00_style.css').read_text(encoding='utf-8')
    page_file = ROOT / 'css' / (PAGE_FILES.get(page, 'ui01_start') + '.css')
    style += '\n' + page_file.read_text(encoding='utf-8')
    if page in ('history', 'history_analysis'):
        style += '\n' + (ROOT / 'css' / 'ui11_history_shared.css').read_text(encoding='utf-8')
    for key in ('primary','accent','surface','text','background','font','radius','scene_height'):
        style = style.replace('@'+key+'@', str(T[key]))
    st.markdown('<style>'+style+'</style>', unsafe_allow_html=True)
