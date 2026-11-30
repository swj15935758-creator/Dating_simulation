-- update_user_type.sql
-- 완료 게임의 대화 유형 최초 저장 (엔딩 커밋 이후 별도 실행)
-- 파라미터: user_type, game_id, user_id
-- 이미 저장된 분석은 덮어쓰지 않으며 user_feedback은 변경하지 않음
UPDATE game_sessions AS gs
SET user_type = a.result
FROM (SELECT btrim(%s::text) AS result) AS a
WHERE gs.game_id = %s AND gs.user_id = %s
    AND gs.status = 'completed'
    AND gs.user_type IS NULL
    AND char_length(a.result) BETWEEN 1 AND 300
    AND a.result ~ '[^[:space:]]'
RETURNING gs.game_id, gs.user_type;
