-- create_indexes.sql
-- 게임 조회 성능 향상을 위한 인덱스 생성

-- 사용자별 게임 이력 조회 및 최신 시작 시각순 정렬
CREATE INDEX idx_game_sessions_user_started
    ON game_sessions (user_id, started_at DESC, game_id);

-- 캐릭터별 게임 기록 조회 성능 향상
CREATE INDEX idx_game_sessions_character
    ON game_sessions (character_id);

-- game_turns의 UNIQUE (game_id, turn_number) 인덱스 활용
-- 게임별 대화 이력 조회, 턴 순서 정렬 및 중복 저장 방지
-- 기존 UNIQUE 제약조건으로 생성되므로 별도 인덱스 생성 불필요