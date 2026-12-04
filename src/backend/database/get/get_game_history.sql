-- get_game_history.sql
-- 본인의 완료된 게임 이력 조회
-- 파라미터: user_id

SELECT gs.game_id, gs.character_id, gs.language,
       c.name AS character_name,
       c.personality_type, c.sex,
       gs.current_episode, gs.current_turn,
       gs.affection, gs.trust,
       gs.status, gs.ending_type,
       gs.started_at, gs.completed_at, gs.user_type
FROM game_sessions AS gs
JOIN characters AS c
    ON c.character_id = gs.character_id
WHERE gs.user_id = %s
    AND gs.status = 'completed'
ORDER BY gs.started_at DESC, gs.game_id;
