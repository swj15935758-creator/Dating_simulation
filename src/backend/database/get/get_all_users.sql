-- get_all_users.sql
-- 전체 사용자 정보 조회 (개발 및 테스트용)

SELECT user_id, login_id, name, age, created_at
FROM users
ORDER BY created_at DESC;
