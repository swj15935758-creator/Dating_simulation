"""Shared history dashboard visuals; escape text from DB before embedding HTML."""
from ui_language import character_name
import html
import base64
from io import BytesIO
from functools import lru_cache
from PIL import Image
from css.ui00_design import asset
from components.ui06_scene import profile

def esc(value):
    return html.escape(str(value if value is not None else '—'), quote=True)

@lru_cache(maxsize=16)
def portrait_uri(kind, sex, small):
    path = asset(profile(f'{kind}_{sex}'))
    if not path or not path.is_file():
        return ''
    try:
        with Image.open(path) as im:
            im.thumbnail((120, 144) if small else (360, 440))
            out = BytesIO()
            im.convert('RGB').save(out, format='JPEG', quality=90)
            return 'data:image/jpeg;base64,' + base64.b64encode(out.getvalue()).decode()
    except (OSError, ValueError):
        return ''

def avatar(g, small=False):
    kind=g.get('personality_type','')
    sex=str(g.get('sex','')).upper()
    source=portrait_uri(kind,sex,small) if kind and sex else ''
    cls='history-avatar small' if small else 'history-avatar'
<<<<<<< HEAD
    return (f'<div class="history-avatar-frame {"small" if small else ""}"><img class="{cls}" src="{esc(source)}" alt="{esc(g.get("character_name","캐릭터"))}"></div>' if source
=======
    return (f'<div class="history-avatar-frame {"small" if small else ""}"><img class="{cls}" src="{esc(source)}" alt="{esc(character_name(g))}"></div>' if source
>>>>>>> 2eb728d (feat: 영어 UI 전환 및 성별 선택 개선, 최신 팀원 코드 통합)
            else f'<div class="history-avatar-frame {"small" if small else ""}"><div class="{cls} history-avatar-empty">♡</div></div>')

def metric(label,value):
    return f'<div class="history-kpi"><span>{esc(label)}</span><strong>{esc(value)}</strong></div>'

def score_card(label,value,kind):
    return f'<div class="history-score-card {kind}"><span>{esc(label)}</span><strong>{esc(value)}</strong></div>'

def fmt(value,suffix=''):
    if value is None: return '—'
    return f'{value:.0f}{suffix}' if float(value).is_integer() and suffix!='%' else f'{value:.1f}{suffix}'
