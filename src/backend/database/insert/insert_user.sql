-- insert_user.sql
-- 회원가입 시 신규 사용자 정보 저장
-- 동일한 로그인 아이디가 존재하면 저장하지 않음

INSERT INTO users (login_id, password, name, age)
VALUES (%s, %s, %s, %s)
ON CONFLICT (login_id) DO NOTHING
RETURNING user_id, login_id, name, age, created_at;