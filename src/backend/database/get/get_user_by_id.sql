-- get_user_by_id.sql
-- UUID로 사용자 내부 정보 조회 (사용자 정보 표시용)

SELECT user_id, login_id, name, age, created_at
FROM users
WHERE user_id = %s;
