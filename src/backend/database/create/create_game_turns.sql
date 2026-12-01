-- create_game_turns.sql
-- 게임별 대화 내용, AI 분석값, 점수 변화 기록 테이블

CREATE TABLE IF NOT EXISTS game_turns (
    turn_id UUID PRIMARY KEY
        DEFAULT gen_random_uuid(),         -- 대화 턴 고유 ID

    game_id UUID NOT NULL
        REFERENCES game_sessions(game_id) ON DELETE CASCADE,
                                           -- 게임 ID (게임 삭제 시 함께 삭제)

    personality_type VARCHAR(10) NOT NULL,  -- 캐릭터 성격 유형 (A/B)
    turn_number SMALLINT NOT NULL,         -- 현재 대화 턴 번호 (1~15)

    -- 대화 기록
    user_utterance VARCHAR(200) NOT NULL,   -- 사용자 발화
    ai_response VARCHAR(300) NOT NULL,     -- AI 캐릭터 응답
    conversation_context TEXT NOT NULL,    -- 전체 대화 문맥

    -- AI 분석 및 머신러닝 입력값
    preference_match DOUBLE PRECISION NOT NULL, -- 선호 일치도
    dislike_match DOUBLE PRECISION NOT NULL,    -- 비선호 일치도
    empathy DOUBLE PRECISION NOT NULL,          -- 공감도
    interest DOUBLE PRECISION NOT NULL,         -- 관심도
    sincerity DOUBLE PRECISION NOT NULL,        -- 진정성
    context_match DOUBLE PRECISION NOT NULL,    -- 문맥 적합도
    empathy_agreement DOUBLE PRECISION CHECK (empathy_agreement BETWEEN 0 AND 1),
    empathy_comfort DOUBLE PRECISION CHECK (empathy_comfort BETWEEN 0 AND 1),
    empathy_encouragement DOUBLE PRECISION CHECK (empathy_encouragement BETWEEN 0 AND 1),
    empathy_advice DOUBLE PRECISION CHECK (empathy_advice BETWEEN 0 AND 1),
    repetition_count SMALLINT NOT NULL,          -- 반복 행동 횟수

    -- 점수 변화 기록
    previous_affection SMALLINT NOT NULL,  -- 이전 호감도
    previous_trust SMALLINT NOT NULL,      -- 이전 신뢰도
    current_affection SMALLINT NOT NULL,   -- 현재 호감도
    current_trust SMALLINT NOT NULL,       -- 현재 신뢰도

    -- 동일 게임의 턴 번호 중복 방지
    UNIQUE (game_id, turn_number),

    -- 캐릭터 성격 유형 제한
    CHECK (personality_type IN ('A','B')),

    -- 전체 대화 턴 범위 제한
    CHECK (turn_number BETWEEN 1 AND 15),

    -- 사용자 발화 길이 및 공백 검증
    CHECK (char_length(user_utterance) BETWEEN 1 AND 200
        AND user_utterance = btrim(user_utterance)
        AND user_utterance ~ '[^[:space:]]'),

    -- AI 응답 길이 및 공백 검증
    CHECK (char_length(ai_response) BETWEEN 1 AND 300
        AND ai_response = btrim(ai_response)
        AND ai_response ~ '[^[:space:]]'),

    -- AI 분석값 범위 제한 (0~1)
    CHECK (preference_match BETWEEN 0 AND 1
        AND dislike_match BETWEEN 0 AND 1
        AND empathy BETWEEN 0 AND 1
        AND interest BETWEEN 0 AND 1
        AND sincerity BETWEEN 0 AND 1
        AND context_match BETWEEN 0 AND 1),

    -- 반복 행동 횟수 제한 (0~3)
    CHECK (repetition_count BETWEEN 0 AND 3),

    -- 호감도 및 신뢰도 범위 제한 (0~100)
    CHECK (previous_affection BETWEEN 0 AND 100
        AND previous_trust BETWEEN 0 AND 100
        AND current_affection BETWEEN 0 AND 100
        AND current_trust BETWEEN 0 AND 100),

    -- 턴당 호감도 및 신뢰도 변화량 제한 (-10~+10)
    CHECK (abs(current_affection - previous_affection) <= 10
        AND abs(current_trust - previous_trust) <= 10),

    -- 첫 번째 턴의 초기 호감도 및 신뢰도는 각각 20점
    CHECK (turn_number <> 1
        OR (previous_affection = 20 AND previous_trust = 20))
);

-- 기존 게임 기록은 NULL(미측정) 유지. 기존 DB에도 동일 파일 실행 가능.
ALTER TABLE game_turns
    ADD COLUMN IF NOT EXISTS empathy_agreement DOUBLE PRECISION CHECK (empathy_agreement BETWEEN 0 AND 1),
    ADD COLUMN IF NOT EXISTS empathy_comfort DOUBLE PRECISION CHECK (empathy_comfort BETWEEN 0 AND 1),
    ADD COLUMN IF NOT EXISTS empathy_encouragement DOUBLE PRECISION CHECK (empathy_encouragement BETWEEN 0 AND 1),
    ADD COLUMN IF NOT EXISTS empathy_advice DOUBLE PRECISION CHECK (empathy_advice BETWEEN 0 AND 1);
