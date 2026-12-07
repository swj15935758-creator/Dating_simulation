"""Pure helpers for history reporting. No DB or UI dependency."""
from datetime import datetime, timezone
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

AXES = [('preference_match', '선호도 반영'), ('empathy', '공감'),
        ('interest', '관심'), ('sincerity', '진정성'),
        ('context_match', '맥락 이해'), ('dislike_avoidance', '비선호 회피')]

def completed_games(games):
    def date_key(g):
        try:
            dt = datetime.fromisoformat(str(g.get('completed_at') or g.get('started_at') or '').replace('Z', '+00:00'))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except (ValueError, TypeError):
            return 0
    return sorted((g for g in games if g.get('status') == 'completed'),
                  key=lambda g: (date_key(g), str(g.get('game_id',''))), reverse=True)

def is_lover(g):
    return (g.get('ending_code') or g.get('ending_type')) in ('lover', '연인 엔딩', '연인')

def composite_score(affection, trust):
    if affection is None or trust is None:
        return None
    return (Decimal(str(affection)) + Decimal(str(trust))) / 2

def score_label(value):
    if value is None:
        return '—'
    return f"{Decimal(str(value)).quantize(Decimal('1'), rounding=ROUND_HALF_UP)}/100점"

def game_points(games):
    return [{'회차': i, '호감도': g['affection'], '신뢰도': g['trust']}
            for i, g in enumerate(reversed(completed_games(games)), 1)]

def summary(games):
    rows = completed_games(games)
    n = len(rows)
    return {'count': n, 'latest': rows[0] if n else None,
            'lover_rate': 100 * sum(is_lover(g) for g in rows) / n if n else None,
            'affection': sum(g['affection'] for g in rows) / n if n else None,
            'trust': sum(g['trust'] for g in rows) / n if n else None,
            'composite': sum((composite_score(g['affection'], g['trust']) for g in rows), Decimal(0)) / n if n else None}

def character_stats(games):
    groups = defaultdict(list)
    for g in completed_games(games):
        groups[g.get('character_id') or g.get('character_name')].append(g)
    return sorted([{'character_id': k, 'character': v[0].get('character_name','—'), **summary(v)} for k,v in groups.items()], key=lambda r: (-r['composite'], r['character'], str(r['character_id'])))

def score_points(rows, initial=20):
    return [{'turn': 0, '호감도': initial, '신뢰도': initial}] + [
        {'turn': r['turn_number'], '호감도': r['current_affection'], '신뢰도': r['current_trust']}
        for r in sorted(rows, key=lambda r:r['turn_number'])]

def extremes(points):
    changes = []
    for prev, now in zip(points, points[1:]):
        if now['turn'] != prev['turn'] + 1:
            continue
        for label in ('호감도','신뢰도'):
            changes.append((now[label]-prev[label], now['turn'], label))
    up = [c for c in changes if c[0]>0]; down = [c for c in changes if c[0]<0]
    return (max(up, key=lambda c:c[0]) if up else None, min(down, key=lambda c:c[0]) if down else None)
