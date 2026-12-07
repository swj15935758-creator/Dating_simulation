-- get_game_session_by_id.sql
-- UUID로 본인 게임의 현재 상태 조회
-- 파라미터: game_id, user_id
SELECT gs.game_id, gs.user_id, gs.character_id, gs.language,
       c.personality_type, c.name AS character_name,
       gs.current_episode, gs.current_turn, gs.affection, gs.trust,
       gs.status, gs.ending_type, gs.started_at, gs.completed_at, gs.user_type
FROM game_sessions AS gs
JOIN characters AS c ON c.character_id = gs.character_id
WHERE gs.game_id = %s AND gs.user_id = %s;
