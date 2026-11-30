-- create_characters.sql

CREATE TABLE characters (
    character_id UUID PRIMARY KEY
        DEFAULT gen_random_uuid(), -- 캐릭터 내부 ID. 선택 및 설정/에셋 매핑 기준.
    personality_type VARCHAR(10) NOT NULL, -- A 안정형, B 즉흥형. 상세 성격·취향·말투는 프롬프트 설정 파일 사용.
    name VARCHAR(60) NOT NULL, -- NPC 표시명 1~60자.
    sex VARCHAR(30) NOT NULL, -- male 또는 female. A/B 유형별 남녀 1명.

    UNIQUE (personality_type, sex),
    UNIQUE (character_id, personality_type),
    CHECK (personality_type IN ('A','B')),
    CHECK (sex IN ('male','female')),
    CHECK (char_length(name) BETWEEN 1 AND 60 AND name=btrim(name) AND name ~ '[^[:space:]]')
);