-- create_users.sql

CREATE TABLE users (
    user_id UUID PRIMARY KEY
        DEFAULT gen_random_uuid(), -- 회원 내부 식별자. 로그인 아이디와 구분.
    login_id VARCHAR(20) COLLATE "C" NOT NULL UNIQUE, -- 영문 대소문자·숫자 4~20자. 앞뒤 공백 제거, 대소문자 구분.
    password TEXT NOT NULL, -- 비밀번호 원문 8~64자; 개발용 정책. 반환 및 로그 금지.
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT now(), -- 회원가입 완료 시각.
    name VARCHAR(80) NOT NULL, -- 사용자 이름 1~80자, 앞뒤 공백 제거.
    age SMALLINT NOT NULL, -- 가입 시 입력 나이; 검증 범위 1~100.

    CHECK (age BETWEEN 1 AND 100),
    CHECK (login_id ~ '^[A-Za-z0-9]{4,20}$'),
    CHECK (char_length(name) BETWEEN 1 AND 80 AND name=btrim(name) AND name ~ '[^[:space:]]'),
    CHECK (char_length(password) BETWEEN 8 AND 64 AND password ~ '[^[:space:]]')
);