"""Offline regression tests: python -m unittest discover -s tests -v (from src)."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
from uuid import UUID
from decimal import Decimal
import ast
import json
import threading
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[2] / "src"
sys.path.insert(0, str(ROOT / 'frontend'))
from history_metrics import composite_score, score_label, summary, character_stats, game_points

C1 = UUID('11111111-1111-1111-1111-111111111111')
C2 = UUID('22222222-2222-2222-2222-222222222222')

def game(id, cid, a, t, day, status='completed'):
    return dict(game_id=id, character_id=str(cid), character_name='윤아린' if cid == C1 else '윤도현',
                affection=a, trust=t, status=status, ending_code='lover' if a >= 80 else 'friend',
                completed_at=f'2026-12-{day:02}T12:00:00+09:00', user_type=f'게임{id} 분석')

GAMES = [game(1,C1,60,25,1),game(2,C1,70,35,2),game(3,C1,80,45,3),
         game(4,C1,86,57,4),game(5,C2,0,0,5),game(6,C2,100,100,6,'playing')]

class ScoreTests(unittest.TestCase):
    def test_summary(self):
        s = summary(GAMES)
        self.assertEqual(s['count'],5)
        self.assertEqual(s['composite'],Decimal('45.8'))
        self.assertEqual(score_label(s['composite']),'46/100점')
        self.assertEqual(score_label(s['affection']),'59/100점')
        self.assertEqual(score_label(s['trust']),'32/100점')
    def test_round_half_up(self):
        self.assertEqual(score_label(composite_score(50,51)),'51/100점')
        self.assertEqual(score_label(None),'—')
        self.assertEqual(score_label(100),'100/100점')
    def test_sort_and_group(self):
        rows = character_stats(GAMES)
        self.assertEqual(rows[0]['character_id'],str(C1))
        self.assertEqual(score_label(rows[0]['composite']),'57/100점')
        self.assertEqual(rows[1]['count'],1)
        self.assertIsNone(summary([])['composite'])
    def test_chart_chronological(self):
        points=game_points([g for g in GAMES if g['character_id']==str(C1)])
        self.assertEqual([p['회차'] for p in points],[1,2,3,4])
        self.assertEqual([p['호감도'] for p in points],[60,70,80,86])
        self.assertEqual([p['신뢰도'] for p in points],[25,35,45,57])

class RouterLogicTests(unittest.TestCase):
    """Execute the actual route function bodies with a fake DB and AI, no credentials."""
    def setUp(self):
        source=ast.parse((ROOT/'backend/routers/game.py').read_text(encoding="utf-8-sig"))
        names={'resolve_language','persist_language','history_analysis','generate_history_analysis'}
        functions=[n for n in source.body if isinstance(n,ast.FunctionDef) and n.name in names]
        for n in functions:
            n.decorator_list=[]
            if n.name in ('history_analysis','generate_history_analysis'):
                n.args.defaults=[ast.Constant(None),ast.Constant(None)]
        self.db=MagicMock()
        self.db.transaction.return_value.__enter__.return_value='connection'
        self.db.get_games.return_value=[g for g in GAMES if g['status']=='completed']
        self.db.get_history_analysis.side_effect=lambda conn,uid,cid=None: dict(
            turn_count=15*(4 if cid==C1 else 1 if cid==C2 else 5),
            game_count=4 if cid==C1 else 1 if cid==C2 else 5, empathy=.7)
        self.llm=MagicMock(return_value={'summary':'상대의 말을 잘 이어가요.'})
        class HTTPException(Exception):
            pass
        def fail(code,detail): raise HTTPException(code,detail)
        self.ns=dict(db=self.db,UUID=UUID,_lock=threading.RLock(),_languages={},fail=fail,
                     HTTPException=HTTPException,call_gpt_json=self.llm)
        self.error=HTTPException
        exec(compile(ast.fix_missing_locations(ast.Module(body=functions,type_ignores=[])),'game.py','exec'),self.ns)
    def test_get_scoped(self):
        self.assertEqual(self.ns['history_analysis'](C1,'user')['game_count'],4)
        self.db.get_history_analysis.assert_called_with('connection','user',C1)
    def test_post_scoped(self):
        result=self.ns['generate_history_analysis'](C1,'user')
        self.assertEqual((result['game_count'],result['turn_count']),(4,60))
        payload=json.loads(self.llm.call_args.args[0][1]['content'])
        self.assertEqual(len(payload['saved_game_summaries']),4)
        self.assertNotIn('게임5 분석',payload['saved_game_summaries'])
        self.assertEqual(payload['average_affection'],74)
        self.assertEqual(self.ns['generate_history_analysis'](None,'user')['game_count'],5)
    def test_language_save_and_preserve(self):
        self.db.set_missing_game_language.return_value={'language':'ko'}
        g=dict(game_id='g',language=None,status='playing')
        self.assertEqual(self.ns['persist_language']('connection',g,'user','ko'),'ko')
        self.db.set_missing_game_language.assert_called_once_with('connection','g','user','ko')
        self.assertEqual(g['language'],'ko')
        with self.assertRaises(self.error):
            self.ns['persist_language']('connection',g,'user','en')
        self.db.set_missing_game_language.assert_called_once()
        self.assertEqual(self.ns['persist_language']('connection',dict(game_id='en',language='en',status='playing'),'user','en'),'en')
    def test_sql_user_scope_and_language(self):
        sql=(ROOT/'backend/database/get/get_history_analysis.sql').read_text(encoding="utf-8-sig")
        self.assertIn('gs.user_id = %s',sql)
        self.assertIn("gs.status = 'completed'",sql)
        self.assertIn('gs.character_id = %s::uuid',sql)
        sql=(ROOT/'backend/database/insert/insert_game_session.sql').read_text(encoding="utf-8-sig")
        self.assertIn("COALESCE(%s, 'ko')",sql)

if __name__ == '__main__':
    unittest.main()


