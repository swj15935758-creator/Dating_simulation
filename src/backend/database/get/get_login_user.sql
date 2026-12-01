-- get_login_user.sql
-- 로그인 아이디 및 비밀번호 일치 여부 확인

SELECT user_id, name
FROM users
WHERE login_id = %s
    AND password = %s;
