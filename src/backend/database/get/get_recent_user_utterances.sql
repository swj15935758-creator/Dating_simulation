-- get_recent_user_utterances.sql
-- 반복 횟수 계산용 최근 최대 3개 사용자 발화 조회
-- 파라미터: game_id, user_id
-- 현재 발화 INSERT 전에 조회; 최근 발화부터 반환
SELECT gt.turn_number, gt.user_utterance
FROM game_turns AS gt
JOIN game_sessions AS gs ON gs.game_id = gt.game_id
WHERE gt.game_id = %s AND gs.user_id = %s
ORDER BY gt.turn_number DESC
LIMIT 3;
