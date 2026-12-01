-- get_conversation_history.sql
-- 본인 게임의 사용자·NPC 대화 이력 조회 (화면 표시용)
-- 파라미터: game_id, user_id

SELECT gt.turn_number,
       gt.user_utterance,
       gt.ai_response
FROM game_turns AS gt
JOIN game_sessions AS gs
    ON gs.game_id = gt.game_id
WHERE gt.game_id = %s
    AND gs.user_id = %s
    AND gs.status = 'completed'
ORDER BY gt.turn_number ASC;
