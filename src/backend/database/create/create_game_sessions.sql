-- create_game_sessions.sql
-- 게임 진행 상태, 누적 점수, 엔딩 및 사용자 대화 분석 관리 테이블

CREATE TABLE game_sessions (
    game_id UUID PRIMARY KEY
        DEFAULT gen_random_uuid(),      -- 게임 고유 ID

    user_id UUID NOT NULL
        REFERENCES users(user_id) ON DELETE CASCADE,
                                        -- 사용자 ID (회원 삭제 시 함께 삭제)

    character_id UUID NOT NULL
        REFERENCES characters(character_id) ON DELETE RESTRICT,
                                        -- 캐릭터 ID (참조 중인 캐릭터 삭제 제한)

    language VARCHAR(2) DEFAULT 'ko' CONSTRAINT ck_game_sessions_language CHECK (language IS NULL OR language IN ('ko', 'en')),

    -- 게임 진행 상태
    current_episode SMALLINT NOT NULL
        DEFAULT 1,                      -- 현재 에피소드 (1~3)

    current_turn SMALLINT NOT NULL
        DEFAULT 0,                      -- 누적 대화 턴 (0~15)

    -- 게임 점수
    affection SMALLINT NOT NULL
        DEFAULT 20,                     -- 현재 호감도 (초기값 20)

    trust SMALLINT NOT NULL
        DEFAULT 20,                     -- 현재 신뢰도 (초기값 20)

    -- 게임 상태 및 엔딩 정보
    status VARCHAR(20) NOT NULL
        DEFAULT 'playing',              -- 게임 진행 상태

    ending_type VARCHAR(20),            -- 최종 엔딩 유형

    started_at TIMESTAMPTZ NOT NULL
        DEFAULT now(),                  -- 게임 시작 시각

    completed_at TIMESTAMPTZ,           -- 게임 완료 시각

    -- 사용자 대화 패턴 분석
    user_type VARCHAR(300),             -- 게임별 대화 유형 및 설명

    user_feedback TEXT
        DEFAULT NULL,                   -- 사용자 피드백 (구현 미확정)

    -- 대화 유형은 완료된 게임에만 저장 가능 (1~300자)
    CONSTRAINT ck_game_sessions_analysis CHECK (
        (user_type IS NULL OR (status = 'completed'
            AND char_length(btrim(user_type)) BETWEEN 1 AND 300))
    ),

    -- 에피소드별 누적 턴 범위 제한
    CONSTRAINT ck_game_sessions_episode_turn CHECK (
        (current_episode = 1 AND current_turn BETWEEN 0 AND 5)
        OR (current_episode = 2 AND current_turn BETWEEN 5 AND 10)
        OR (current_episode = 3 AND current_turn BETWEEN 10 AND 15)
    ),

    -- 호감도 및 신뢰도 범위 제한 (0~100)
    CHECK (affection BETWEEN 0 AND 100
        AND trust BETWEEN 0 AND 100),

    -- 게임 시작 시 초기 호감도 및 신뢰도는 각각 20점
    CHECK (current_turn <> 0
        OR (affection = 20 AND trust = 20)),

    -- 게임 상태 제한 (진행 중, 완료)
    CONSTRAINT game_sessions_status_check
        CHECK (status IN ('playing', 'completed')),

    -- 게임 완료 조건 및 엔딩 결과 검증
    CONSTRAINT ck_game_sessions_completion CHECK (
        (status = 'completed'
            AND current_turn = 15
            AND current_episode = 3
            AND ending_type IS NOT NULL
            AND completed_at IS NOT NULL
            AND completed_at >= started_at

            -- 최종 호감도와 신뢰도의 평균에 따른 엔딩 판정
            -- 연인: 평균 70 이상
            -- 썸: 평균 55 이상
            -- 친구: 평균 35 이상
            -- 남남: 평균 35 미만
            AND ending_type = CASE
                WHEN affection + trust >= 140 THEN 'lover'
                WHEN affection + trust >= 110 THEN 'flirting'
                WHEN affection + trust >= 70 THEN 'friend'
                ELSE 'stranger'
            END)

        -- 진행 중인 게임은 엔딩 정보 미저장
        OR (status = 'playing'
            AND current_turn < 15
            AND ending_type IS NULL
            AND completed_at IS NULL)
    )
);
