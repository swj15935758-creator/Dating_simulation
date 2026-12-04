-- get_game_session_for_update.sql
-- 본인 게임 행 잠금 및 턴 저장 전 상태 검증용 조회
-- (동시에 여러 대화 요청이 들어왔을 때 턴과 점수가 중복 갱신되는 것을 방지하기 위한 조회)
-- 파라미터: game_id, user_id
-- 반드시 INSERT/UPDATE와 동일한 트랜잭션·DB 연결에서 실행
SELECT gs.game_id, gs.user_id, gs.character_id, gs.language, c.personality_type,
       gs.current_episode, gs.current_turn, gs.affection, gs.trust,
       gs.status, gs.ending_type, gs.completed_at, gs.user_type
FROM game_sessions AS gs
JOIN characters AS c ON c.character_id = gs.character_id
WHERE gs.game_id = %s AND gs.user_id = %s
FOR UPDATE OF gs;
