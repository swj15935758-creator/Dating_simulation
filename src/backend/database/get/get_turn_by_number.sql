-- get_turn_by_number.sql
-- 본인 게임의 특정 턴 번호 기준 조회 (서버용)
-- 파라미터: game_id, user_id, turn_number
SELECT gt.*
FROM game_turns AS gt
JOIN game_sessions AS gs ON gs.game_id = gt.game_id
WHERE gt.game_id = %s AND gs.user_id = %s
    AND gt.turn_number = %s;
