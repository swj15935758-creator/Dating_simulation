-- get_game_turns.sql
-- 본인 게임의 전체 턴 및 AI 분석값 조회 (LLM 문맥·완료 게임 분석용)
-- 파라미터: game_id, user_id
SELECT gt.*
FROM game_turns AS gt
JOIN game_sessions AS gs ON gs.game_id = gt.game_id
WHERE gt.game_id = %s AND gs.user_id = %s
ORDER BY gt.turn_number ASC;
