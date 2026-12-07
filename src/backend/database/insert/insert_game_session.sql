-- insert_game_session.sql
-- 신규 게임 세션 생성
-- 파라미터: game_id(요청별 선할당 UUID), user_id, character_id, language
-- 동일 game_id 충돌 시 0행 반환; 기존 행의 소유자·캐릭터 확인 후 재사용
INSERT INTO game_sessions (game_id, user_id, character_id, language)
VALUES (%s, %s, %s, COALESCE(%s, 'ko'))
ON CONFLICT (game_id) DO NOTHING
RETURNING game_id, user_id, character_id, language, current_episode, current_turn,
          affection, trust, status, started_at;
