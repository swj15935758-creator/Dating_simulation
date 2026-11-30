-- update_current_episode.sql
-- EP1·EP2 마지막 턴 완료 후 다음 에피소드 이동
-- 파라미터: game_id, user_id, 이동 전 current_episode
-- 누적 턴과 점수는 유지; 중복 클릭 시 0행 반환
UPDATE game_sessions
SET current_episode = current_episode + 1
WHERE game_id = %s AND user_id = %s
    AND status = 'playing'
    AND current_episode = %s
    AND ((current_episode = 1 AND current_turn = 5)
      OR (current_episode = 2 AND current_turn = 10))
RETURNING game_id, current_episode, current_turn, affection, trust, status;
