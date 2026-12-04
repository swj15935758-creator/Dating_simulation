-- get_game_history_detail.sql
-- 본인 게임 상세 이력 및 확정 대화 조회 (턴 오름차순)
-- 파라미터: game_id, user_id

SELECT gs.game_id, gs.character_id, gs.language,
       c.name AS character_name,
       c.personality_type, c.sex,
       gs.current_episode, gs.current_turn,
       gs.affection, gs.trust,
       gs.status, gs.ending_type,
       gs.started_at, gs.completed_at, gs.user_type,
       gt.turn_id, gt.turn_number,
       gt.user_utterance, gt.ai_response,
       gt.previous_affection, gt.previous_trust,
       gt.current_affection, gt.current_trust
FROM game_sessions AS gs
JOIN characters AS c
    ON c.character_id = gs.character_id
JOIN game_turns AS gt
    ON gt.game_id = gs.game_id
WHERE gs.game_id = %s
    AND gs.user_id = %s
    AND gs.status = 'completed'
ORDER BY gt.turn_number ASC;