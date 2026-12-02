-- get_user_type.sql
-- 완료된 본인 게임의 대화 유형 조회 (NULL이면 미분석)
-- 파라미터: game_id, user_id
SELECT game_id, user_type
FROM game_sessions
WHERE game_id = %s AND user_id = %s
    AND status = 'completed';
