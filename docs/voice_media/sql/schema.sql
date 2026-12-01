-- =====================================================================
-- TEAM1 AI 음성 연애 시뮬레이션 — PostgreSQL 16 스키마 v1.0
-- 작성: 최지연(초안) → 검토·확정: 성수경(DB)
-- 원칙
--   1) 전체 대화(dialogue_messages)와 주요대화(key_dialogues = 점수 원장)를 분리
--   2) 한 턴 = 한 트랜잭션. 같은 턴 이중 반영은 UNIQUE 제약으로 DB가 차단
--   3) 상태값은 PG ENUM 대신 CHECK 제약(값 추가 시 마이그레이션 단순)
--   4) 비밀값(비밀번호·인증코드·토큰)은 해시만 저장. 음성 원본은 저장하지 않음
-- =====================================================================
CREATE EXTENSION IF NOT EXISTS citext;

CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN NEW.updated_at := now(); RETURN NEW; END $$ LANGUAGE plpgsql;

-- =====================================================================
-- A. 계정·인증 (담당: 신의진)
-- =====================================================================
CREATE TABLE users (
  user_id            BIGSERIAL PRIMARY KEY,
  username           CITEXT      NOT NULL UNIQUE CHECK (username ~ '^[a-z0-9_]{4,20}$'),
  email              CITEXT      NOT NULL UNIQUE CHECK (email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  password_hash      TEXT        NOT NULL,                      -- argon2/bcrypt
  nickname           VARCHAR(20) NOT NULL,                      -- NPC 호칭에 사용
  preferred_lang     VARCHAR(4)  NOT NULL DEFAULT 'ko' CHECK (preferred_lang IN ('ko','en')),
  status             VARCHAR(12) NOT NULL DEFAULT 'active' CHECK (status IN ('active','locked','withdrawn')),
  email_verified_at  TIMESTAMPTZ NOT NULL,                      -- 인증 완료 후에만 행 생성
  adult_confirmed_at TIMESTAMPTZ,                               -- 펍·음주 장면 정책 확정 시 사용
  failed_login_count SMALLINT    NOT NULL DEFAULT 0,
  locked_until       TIMESTAMPTZ,
  last_login_at      TIMESTAMPTZ,
  created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  withdrawn_at       TIMESTAMPTZ
);
CREATE TRIGGER trg_users_updated BEFORE UPDATE ON users FOR EACH ROW EXECUTE FUNCTION set_updated_at();
COMMENT ON TABLE users IS '회원. 이메일 6자리 인증 완료 후 생성';

CREATE TABLE email_verifications (
  verification_id BIGSERIAL PRIMARY KEY,
  purpose         VARCHAR(16) NOT NULL CHECK (purpose IN ('signup','password_reset')),
  email           CITEXT      NOT NULL,
  username        CITEXT,                                       -- 가입 시 선점 아이디(참고용)
  code_hash       CHAR(64)    NOT NULL,                         -- HMAC-SHA256(email:code)
  expires_at      TIMESTAMPTZ NOT NULL,                         -- 발송 +5분
  attempts        SMALLINT    NOT NULL DEFAULT 0 CHECK (attempts BETWEEN 0 AND 5),
  sent_ip         INET,
  verified_at     TIMESTAMPTZ,
  invalidated_at  TIMESTAMPTZ,                                  -- 재발송·5회 실패 시
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_ev_email_recent ON email_verifications (email, created_at DESC);
CREATE INDEX idx_ev_ip_recent    ON email_verifications (sent_ip, created_at DESC);
COMMENT ON TABLE email_verifications IS '이메일 6자리 코드. 원문 미저장, 5분 만료, 5회 실패 폐기, 재발송 60초·시간당 5회';

CREATE TABLE auth_tokens (
  token_id    BIGSERIAL PRIMARY KEY,
  purpose     VARCHAR(16) NOT NULL CHECK (purpose IN ('signup','session','password_reset')),
  token_hash  CHAR(64)    NOT NULL UNIQUE,                      -- SHA-256(token)
  user_id     BIGINT      REFERENCES users(user_id) ON DELETE CASCADE,
  email       CITEXT,                                           -- signup 토큰은 user 생성 전
  verification_id BIGINT  REFERENCES email_verifications(verification_id),
  expires_at  TIMESTAMPTZ NOT NULL,
  used_at     TIMESTAMPTZ,
  revoked_at  TIMESTAMPTZ,
  user_agent  TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (purpose <> 'session' OR user_id IS NOT NULL),
  CHECK (purpose <> 'signup'  OR email IS NOT NULL)
);
CREATE INDEX idx_tokens_user ON auth_tokens (user_id) WHERE revoked_at IS NULL;
COMMENT ON TABLE auth_tokens IS '가입 토큰(인증 성공 후 15분)·로그인 세션·비밀번호 재설정 토큰';

CREATE TABLE auth_events (
  event_id    BIGSERIAL PRIMARY KEY,
  user_id     BIGINT REFERENCES users(user_id) ON DELETE CASCADE,
  email       CITEXT,
  event_type  VARCHAR(24) NOT NULL CHECK (event_type IN
               ('code_sent','code_verified','code_failed','signup','login_success','login_failed',
                'logout','locked','password_reset','withdrawn')),
  ip          INET,
  detail      JSONB,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_auth_events_user ON auth_events (user_id, created_at DESC);
COMMENT ON TABLE auth_events IS '인증 감사 로그(무차별 대입 탐지·잠금 근거)';

-- =====================================================================
-- B. 캐릭터 마스터 (담당: 박세정 / 음성·이미지 컬럼: 최지연)
-- =====================================================================
CREATE TABLE preference_taxonomy (
  category    VARCHAR(16) NOT NULL CHECK (category IN
               ('movie_genre','reading','streaming','exercise','value','dislike','drink','hobby')),
  value_code  VARCHAR(30) NOT NULL,
  label_ko    VARCHAR(30) NOT NULL,
  synonyms    TEXT[]      NOT NULL DEFAULT '{}',                -- STT·LLM 매칭 보조(공포, 호러, 귀신영화)
  is_active   BOOLEAN     NOT NULL DEFAULT true,
  PRIMARY KEY (category, value_code)
);
COMMENT ON TABLE preference_taxonomy IS '선호 키워드 통제 어휘. 여기 없는 값은 기억으로 저장하지 않음';

CREATE TABLE character_types (
  type_id          VARCHAR(16) PRIMARY KEY,                     -- TYPE_A, TYPE_B
  type_name        VARCHAR(30) NOT NULL,
  age              SMALLINT    NOT NULL CHECK (age BETWEEN 20 AND 60),
  job              VARCHAR(40) NOT NULL,
  mbti             CHAR(4)     NOT NULL CHECK (mbti ~ '^[EI][SN][TF][JP]$'),
  speech_style     TEXT        NOT NULL,
  drink_style      TEXT,
  self_intro_ko    TEXT        NOT NULL,
  tts_instructions TEXT        NOT NULL,
  persona_prompt   TEXT,                                        -- 비공개(UI 노출 금지)
  version          SMALLINT    NOT NULL DEFAULT 1,
  is_active        BOOLEAN     NOT NULL DEFAULT true,
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TRIGGER trg_ctypes_updated BEFORE UPDATE ON character_types FOR EACH ROW EXECUTE FUNCTION set_updated_at();
COMMENT ON TABLE character_types IS '성격 유형. 성격·선호·점수 규칙의 기준(남녀 공통)';

CREATE TABLE character_variants (
  variant_id      VARCHAR(8)  PRIMARY KEY,                      -- A_F, A_M, B_F, B_M
  type_id         VARCHAR(16) NOT NULL REFERENCES character_types(type_id),
  gender          VARCHAR(8)  NOT NULL CHECK (gender IN ('female','male')),
  name            VARCHAR(20) NOT NULL,
  user_call_early VARCHAR(30) NOT NULL DEFAULT '{nickname}님',
  user_call_close VARCHAR(30) NOT NULL DEFAULT '{nickname} 씨',
  voice_provider  VARCHAR(16) NOT NULL DEFAULT 'openai',
  voice_id        VARCHAR(32) NOT NULL,
  sort_order      SMALLINT    NOT NULL DEFAULT 0,
  is_active       BOOLEAN     NOT NULL DEFAULT true,
  UNIQUE (type_id, gender)
);
COMMENT ON TABLE character_variants IS '성별 버전. 이름·호칭·목소리·이미지만 다름(MEDIA-008)';

CREATE TABLE character_traits (
  trait_id    BIGSERIAL PRIMARY KEY,
  type_id     VARCHAR(16) NOT NULL REFERENCES character_types(type_id) ON DELETE CASCADE,
  kind        VARCHAR(8)  NOT NULL CHECK (kind IN ('hobby','like','dislike')),
  category    VARCHAR(16) NOT NULL,
  value_code  VARCHAR(30) NOT NULL,
  weight      SMALLINT    NOT NULL DEFAULT 0 CHECK (weight BETWEEN -10 AND 10),  -- 점수 가중치(박세정)
  FOREIGN KEY (category, value_code) REFERENCES preference_taxonomy(category, value_code),
  UNIQUE (type_id, kind, category, value_code)
);
COMMENT ON TABLE character_traits IS '유형별 취미·선호·비선호. weight로 호감도/신뢰도 가중';

-- =====================================================================
-- C. 에피소드·미디어 (담당: 최지연)
-- =====================================================================
CREATE TABLE episodes (
  episode_id    VARCHAR(4)  PRIMARY KEY,                        -- EP1, EP2, EP3
  ord           SMALLINT    NOT NULL UNIQUE,
  place_name    VARCHAR(30) NOT NULL,
  game_time     TIME        NOT NULL,
  max_turns     SMALLINT    NOT NULL DEFAULT 5 CHECK (max_turns BETWEEN 1 AND 10),
  goal          TEXT        NOT NULL,
  min_affinity  SMALLINT,                                       -- 해금 기준(정책 미확정 → NULL=무조건 진행)
  min_trust     SMALLINT
);
COMMENT ON TABLE episodes IS '에피소드 마스터. 카페 → 영화관·공원 → 펍';

CREATE TABLE media_assets (
  asset_id      BIGSERIAL PRIMARY KEY,
  asset_key     VARCHAR(80) NOT NULL UNIQUE,                    -- EP1.bgm, intro.A_F.en, poster.horror
  kind          VARCHAR(8)  NOT NULL CHECK (kind IN ('image','audio','video')),
  category      VARCHAR(16) NOT NULL CHECK (category IN
                 ('background','bgm','ambience','sfx','credits','poster','portrait','intro','ending','tts_cache')),
  episode_id    VARCHAR(4)  REFERENCES episodes(episode_id),
  phase_code    VARCHAR(16),                                    -- EP2: theater_exit | park_walk
  variant_id    VARCHAR(8)  REFERENCES character_variants(variant_id),
  genre         VARCHAR(30),
  lang          VARCHAR(4),
  storage_path  TEXT        NOT NULL,
  source        VARCHAR(12) NOT NULL CHECK (source IN ('manual','licensed','tts','perso','generated')),
  license       TEXT,                                           -- CC0 / 상업이용 가능 출처
  duration_ms   INT,
  volume        NUMERIC(3,2) CHECK (volume BETWEEN 0 AND 1),
  is_loop       BOOLEAN     NOT NULL DEFAULT false,
  duck_to       NUMERIC(3,2) CHECK (duck_to BETWEEN 0 AND 1),
  checksum      CHAR(64),
  status        VARCHAR(10) NOT NULL DEFAULT 'planned' CHECK (status IN ('planned','ready','failed','retired')),
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  CHECK (category <> 'intro' OR (variant_id IS NOT NULL AND lang IS NOT NULL)),
  CHECK (category <> 'poster' OR genre IS NOT NULL)
);
CREATE TRIGGER trg_assets_updated BEFORE UPDATE ON media_assets FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE INDEX idx_assets_scene ON media_assets (episode_id, phase_code, category) WHERE status = 'ready';
CREATE INDEX idx_assets_intro ON media_assets (variant_id, lang) WHERE category = 'intro';
COMMENT ON TABLE media_assets IS '이미지·음원·영상 자산 목록과 재생 속성(EP-010, MEDIA-006/008)';

CREATE TABLE perso_jobs (
  job_id            BIGSERIAL PRIMARY KEY,
  job_key           VARCHAR(40) NOT NULL UNIQUE,                -- sha(원본)+언어 → 중복 요청 차단
  source_asset_id   BIGINT NOT NULL REFERENCES media_assets(asset_id),
  target_lang       VARCHAR(4)  NOT NULL,
  media_kind        VARCHAR(8)  NOT NULL CHECK (media_kind IN ('video','audio')),
  perso_media_seq   BIGINT,
  perso_project_seq BIGINT,
  status            VARCHAR(12) NOT NULL DEFAULT 'requested'
                     CHECK (status IN ('requested','pending','completed','failed')),
  progress          SMALLINT    NOT NULL DEFAULT 0 CHECK (progress BETWEEN 0 AND 100),
  result_asset_id   BIGINT REFERENCES media_assets(asset_id),
  download_url      TEXT,
  failure_reason    TEXT,
  attempts          SMALLINT    NOT NULL DEFAULT 1,
  requested_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at      TIMESTAMPTZ,
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TRIGGER trg_perso_updated BEFORE UPDATE ON perso_jobs FOR EACH ROW EXECUTE FUNCTION set_updated_at();
COMMENT ON TABLE perso_jobs IS 'Perso 사전 더빙 작업 상태(MEDIA-003~005)';

-- =====================================================================
-- D. 게임 진행 (담당: 성수경 / 점수 규칙: 박세정)
-- =====================================================================
CREATE TABLE scoring_versions (
  scoring_version VARCHAR(16) PRIMARY KEY,                      -- v1.0
  description     TEXT  NOT NULL,
  params          JSONB NOT NULL,                               -- 증감 상한·가중치·엔딩 기준
  is_active       BOOLEAN NOT NULL DEFAULT false,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_active_scoring ON scoring_versions (is_active) WHERE is_active;
COMMENT ON TABLE scoring_versions IS '점수 규칙 버전. 주요대화에 버전을 남겨 재현성 확보';

CREATE TABLE games (
  game_id          BIGSERIAL PRIMARY KEY,
  user_id          BIGINT      NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
  variant_id       VARCHAR(8)  NOT NULL REFERENCES character_variants(variant_id),
  scoring_version  VARCHAR(16) NOT NULL REFERENCES scoring_versions(scoring_version),
  lang             VARCHAR(4)  NOT NULL DEFAULT 'ko' CHECK (lang IN ('ko','en')),
  status           VARCHAR(10) NOT NULL DEFAULT 'playing' CHECK (status IN ('playing','paused','finished','abandoned')),
  current_episode  VARCHAR(4)  NOT NULL DEFAULT 'EP1' REFERENCES episodes(episode_id),
  current_turn     SMALLINT    NOT NULL DEFAULT 0 CHECK (current_turn BETWEEN 0 AND 10),  -- 마지막 확정 턴
  affinity         SMALLINT    NOT NULL DEFAULT 0,
  trust            SMALLINT    NOT NULL DEFAULT 0,
  msg_seq          INT         NOT NULL DEFAULT 0,              -- dialogue_messages.seq 발급용
  started_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  paused_at        TIMESTAMPTZ,
  last_played_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
  finished_at      TIMESTAMPTZ,
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TRIGGER trg_games_updated BEFORE UPDATE ON games FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE UNIQUE INDEX one_open_game_per_user ON games (user_id) WHERE status IN ('playing','paused');
COMMENT ON TABLE games IS '게임 1회차. 진행 위치·현재 점수(=주요대화 합계). 사용자당 진행 중 게임 1개';

CREATE TABLE episode_progress (
  game_id         BIGINT     NOT NULL REFERENCES games(game_id) ON DELETE CASCADE,
  episode_id      VARCHAR(4) NOT NULL REFERENCES episodes(episode_id),
  status          VARCHAR(12) NOT NULL DEFAULT 'locked' CHECK (status IN ('locked','in_progress','completed')),
  turns_committed SMALLINT   NOT NULL DEFAULT 0,
  affinity_start  SMALLINT, trust_start SMALLINT,
  affinity_end    SMALLINT, trust_end   SMALLINT,
  booked_genre    VARCHAR(30),                                  -- EP2: NPC가 예매한 장르
  genre_matched   BOOLEAN,                                      -- EP1 기억과 일치 여부
  summary         TEXT,                                         -- EP3 회고용 요약
  started_at      TIMESTAMPTZ,
  completed_at    TIMESTAMPTZ,
  PRIMARY KEY (game_id, episode_id)
);
COMMENT ON TABLE episode_progress IS '게임별 에피소드 상태·시작/종료 점수·EP2 영화 장르·요약';

CREATE TABLE turns (
  turn_id         BIGSERIAL PRIMARY KEY,
  game_id         BIGINT     NOT NULL REFERENCES games(game_id) ON DELETE CASCADE,
  episode_id      VARCHAR(4) NOT NULL REFERENCES episodes(episode_id),
  turn_no         SMALLINT   NOT NULL CHECK (turn_no BETWEEN 1 AND 10),
  attempt_no      SMALLINT   NOT NULL DEFAULT 1,                -- 같은 턴 재시도 회차
  status          VARCHAR(12) NOT NULL DEFAULT 'in_progress'
                   CHECK (status IN ('in_progress','committed','failed','cancelled')),
  is_key          BOOLEAN    NOT NULL DEFAULT false,
  affinity_before SMALLINT, affinity_after SMALLINT,
  trust_before    SMALLINT, trust_after    SMALLINT,
  fail_code       VARCHAR(32),                                  -- V008, A001 ...
  stt_ms INT, llm_ms INT, tts_ms INT,                           -- 지연 측정(D09)
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  committed_at    TIMESTAMPTZ,
  UNIQUE (game_id, episode_id, turn_no, attempt_no)
);
CREATE UNIQUE INDEX one_committed_turn ON turns (game_id, episode_id, turn_no) WHERE status = 'committed';
COMMENT ON TABLE turns IS '모든 턴 시도. 확정 턴은 (게임,EP,턴번호)당 1개만 허용';

CREATE TABLE dialogue_messages (
  message_id     BIGSERIAL PRIMARY KEY,
  game_id        BIGINT     NOT NULL REFERENCES games(game_id) ON DELETE CASCADE,
  turn_id        BIGINT     REFERENCES turns(turn_id) ON DELETE CASCADE,  -- system 메시지는 NULL 허용
  episode_id     VARCHAR(4) NOT NULL REFERENCES episodes(episode_id),
  seq            INT        NOT NULL,
  speaker        VARCHAR(8) NOT NULL CHECK (speaker IN ('user','npc','system')),
  text           TEXT       NOT NULL CHECK (length(text) <= 2000),
  input_mode     VARCHAR(8) CHECK (input_mode IN ('voice','text')),
  stt_raw        TEXT,                                          -- 사용자 수정 전 STT 후보
  stt_confidence REAL CHECK (stt_confidence BETWEEN 0 AND 1),
  lang           VARCHAR(4) NOT NULL DEFAULT 'ko',
  status         VARCHAR(12) NOT NULL DEFAULT 'committed'
                  CHECK (status IN ('committed','error','cancelled','regenerated')),
  error_code     VARCHAR(32),
  tts_asset_id   BIGINT REFERENCES media_assets(asset_id),     -- NPC 음성 캐시
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (game_id, seq),
  CHECK (speaker = 'user' OR (input_mode IS NULL AND stt_raw IS NULL))
);
CREATE INDEX idx_msgs_turn ON dialogue_messages (turn_id);
CREATE INDEX idx_msgs_game_ep ON dialogue_messages (game_id, episode_id, seq);
COMMENT ON TABLE dialogue_messages IS '전체 대화. 오류·취소·재생성 포함 모든 메시지 보존';

CREATE TABLE turn_analyses (
  analysis_id    BIGSERIAL PRIMARY KEY,
  turn_id        BIGINT   NOT NULL REFERENCES turns(turn_id) ON DELETE CASCADE,
  attempt_no     SMALLINT NOT NULL DEFAULT 1,                   -- 스키마 실패 재분석 회차(최대 2)
  raw_output     TEXT     NOT NULL,
  is_valid       BOOLEAN  NOT NULL,
  errors         JSONB    NOT NULL DEFAULT '[]',
  analysis_json  JSONB,                                         -- 보정 후
  corrections    JSONB    NOT NULL DEFAULT '[]',                -- A002 부당 감점 보정
  warnings       JSONB    NOT NULL DEFAULT '[]',
  model          VARCHAR(40),
  prompt_version VARCHAR(16),
  tokens_in INT, tokens_out INT, latency_ms INT,
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (turn_id, attempt_no)
);
COMMENT ON TABLE turn_analyses IS 'LLM 분석 원문·검증 결과(재분석 포함). 점수 판정 감사 추적';

CREATE TABLE key_dialogues (
  key_id           BIGSERIAL PRIMARY KEY,
  turn_id          BIGINT NOT NULL UNIQUE REFERENCES turns(turn_id) ON DELETE CASCADE,
  game_id          BIGINT NOT NULL REFERENCES games(game_id) ON DELETE CASCADE,
  episode_id       VARCHAR(4) NOT NULL REFERENCES episodes(episode_id),
  turn_no          SMALLINT NOT NULL,
  user_message_id  BIGINT NOT NULL REFERENCES dialogue_messages(message_id),
  npc_message_id   BIGINT REFERENCES dialogue_messages(message_id),
  analysis_id      BIGINT NOT NULL REFERENCES turn_analyses(analysis_id),
  key_reasons      TEXT[] NOT NULL CHECK (cardinality(key_reasons) > 0
                    AND key_reasons <@ ARRAY['score_change','preference','ending','empathy','recall','promise']),
  affinity_delta   SMALLINT NOT NULL CHECK (affinity_delta BETWEEN -10 AND 10),
  trust_delta      SMALLINT NOT NULL CHECK (trust_delta BETWEEN -10 AND 10),
  affinity_after   SMALLINT NOT NULL,
  trust_after      SMALLINT NOT NULL,
  matched_likes    TEXT[] NOT NULL DEFAULT '{}',
  matched_dislikes TEXT[] NOT NULL DEFAULT '{}',
  reason           TEXT   NOT NULL,                             -- 판정 근거(사용자 비노출)
  scoring_version  VARCHAR(16) NOT NULL REFERENCES scoring_versions(scoring_version),
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (game_id, episode_id, turn_no)
);
CREATE INDEX idx_key_game ON key_dialogues (game_id, episode_id, turn_no);
COMMENT ON TABLE key_dialogues IS '주요대화 = 호감도·신뢰도 산출 근거(점수 원장)';

CREATE TABLE preference_memories (
  memory_id      BIGSERIAL PRIMARY KEY,
  game_id        BIGINT NOT NULL REFERENCES games(game_id) ON DELETE CASCADE,
  source_key_id  BIGINT NOT NULL REFERENCES key_dialogues(key_id) ON DELETE CASCADE,
  category       VARCHAR(16) NOT NULL,
  value_code     VARCHAR(30) NOT NULL,
  polarity       VARCHAR(8)  NOT NULL CHECK (polarity IN ('like','dislike')),
  confidence     REAL NOT NULL CHECK (confidence BETWEEN 0.6 AND 1),
  mention_count  SMALLINT NOT NULL DEFAULT 1,
  last_key_id    BIGINT REFERENCES key_dialogues(key_id) ON DELETE SET NULL,
  is_active      BOOLEAN NOT NULL DEFAULT true,                 -- 사용자가 번복하면 false
  created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (category, value_code) REFERENCES preference_taxonomy(category, value_code),
  UNIQUE (game_id, category, value_code)
);
CREATE TRIGGER trg_mem_updated BEFORE UPDATE ON preference_memories FOR EACH ROW EXECUTE FUNCTION set_updated_at();
COMMENT ON TABLE preference_memories IS '사용자 선호 키워드(기억). 이어하기·EP2 영화 선택·EP3 회상에 사용';

CREATE TABLE memory_recalls (
  recall_id    BIGSERIAL PRIMARY KEY,
  game_id      BIGINT NOT NULL REFERENCES games(game_id) ON DELETE CASCADE,
  turn_id      BIGINT NOT NULL REFERENCES turns(turn_id) ON DELETE CASCADE,
  memory_id    BIGINT NOT NULL REFERENCES preference_memories(memory_id) ON DELETE CASCADE,
  recall_type  VARCHAR(16) NOT NULL CHECK (recall_type IN ('movie_booking','mention','question','ep3_review')),
  result       VARCHAR(8)  NOT NULL CHECK (result IN ('hit','miss')),
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE memory_recalls IS 'NPC가 기억을 활용한 기록(예: 공포 선호 → 공포영화 예매 = hit)';

CREATE TABLE endings (
  game_id         BIGINT PRIMARY KEY REFERENCES games(game_id) ON DELETE CASCADE,
  ending_choice   VARCHAR(12) NOT NULL CHECK (ending_choice IN ('A_continue','B_stop','C_friend')),
  decided_by      VARCHAR(8)  NOT NULL CHECK (decided_by IN ('user','button','rule')),
  ending_turn_id  BIGINT NOT NULL REFERENCES turns(turn_id),
  final_affinity  SMALLINT NOT NULL,
  final_trust     SMALLINT NOT NULL,
  npc_response    TEXT,                                         -- NPC의 최종 답(수락·거절)
  decided_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
COMMENT ON TABLE endings IS 'EP3 5턴 결정(A 계속 / B 그만 / C 친구)';

-- =====================================================================
-- E. 운영 로그 (담당: 최지연·신의진)
-- =====================================================================
CREATE TABLE api_usage_logs (
  log_id       BIGSERIAL PRIMARY KEY,
  game_id      BIGINT REFERENCES games(game_id) ON DELETE SET NULL,
  turn_id      BIGINT REFERENCES turns(turn_id) ON DELETE SET NULL,
  provider     VARCHAR(12) NOT NULL CHECK (provider IN ('openai','perso','smtp','other')),
  service      VARCHAR(16) NOT NULL CHECK (service IN ('stt','tts','llm_analysis','llm_reply','perso_dub','email')),
  model        VARCHAR(40),
  units        NUMERIC(12,3),                                   -- 초(STT)·글자(TTS)·건
  tokens_in    INT, tokens_out INT,
  latency_ms   INT,
  success      BOOLEAN NOT NULL,
  error_code   VARCHAR(32),
  cached       BOOLEAN NOT NULL DEFAULT false,
  cost_usd_est NUMERIC(10,5),
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_usage_service_time ON api_usage_logs (service, created_at DESC);
COMMENT ON TABLE api_usage_logs IS '외부 API 호출 지연·비용·실패율(D09 개선, D12 발표 근거)';

-- =====================================================================
-- F. 뷰
-- =====================================================================
CREATE VIEW v_score_audit AS
SELECT g.game_id, g.affinity, g.trust,
       COALESCE(SUM(k.affinity_delta),0)::int AS affinity_sum,
       COALESCE(SUM(k.trust_delta),0)::int    AS trust_sum,
       (g.affinity = COALESCE(SUM(k.affinity_delta),0) AND g.trust = COALESCE(SUM(k.trust_delta),0)) AS consistent
FROM games g LEFT JOIN key_dialogues k USING (game_id)
GROUP BY g.game_id;
COMMENT ON VIEW v_score_audit IS '현재 점수 = 주요대화 변화량 합계 검증';

CREATE VIEW v_resume_point AS
SELECT g.game_id, g.user_id, g.variant_id, v.name AS npc_name, g.current_episode, g.current_turn,
       g.affinity, g.trust,
       (SELECT json_agg(json_build_object('category', m.category, 'value', m.value_code, 'polarity', m.polarity))
          FROM preference_memories m WHERE m.game_id = g.game_id AND m.is_active) AS memories,
       (SELECT json_agg(x ORDER BY x.seq) FROM (
          SELECT d.seq, d.speaker, d.text FROM dialogue_messages d
           WHERE d.game_id = g.game_id AND d.status = 'committed'
           ORDER BY d.seq DESC LIMIT 4) x) AS last_messages
FROM games g JOIN character_variants v USING (variant_id)
WHERE g.status IN ('playing','paused');
COMMENT ON VIEW v_resume_point IS '이어하기: 진행 위치 + 기억 키워드 + 직전 대화 4개';
