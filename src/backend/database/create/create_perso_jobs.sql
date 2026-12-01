-- create_perso_jobs.sql
-- Perso 사전 영상 제작 작업 관리 테이블

CREATE TABLE perso_jobs (
    job_id UUID PRIMARY KEY
        DEFAULT gen_random_uuid(),     -- 사전 제작 작업 고유 ID

    project_seq BIGINT NOT NULL,       -- Perso 프로젝트 식별 번호

    media_seq BIGINT NOT NULL,         -- Perso 미디어 식별 번호

    job_type VARCHAR(30) NOT NULL,     -- 작업 종류 (1~30자)

    -- 동일 프로젝트, 미디어, 작업 종류의 중복 저장 방지
    UNIQUE (project_seq, media_seq, job_type),

    -- 프로젝트 및 미디어 식별 번호는 양의 정수만 허용
    CHECK (project_seq > 0 AND media_seq > 0),

    -- 작업 종류의 문자열 길이 및 공백 검증
    CHECK (char_length(job_type) BETWEEN 1 AND 30
        AND job_type = btrim(job_type)
        AND job_type ~ '[^[:space:]]')
);