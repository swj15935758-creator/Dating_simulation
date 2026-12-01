-- 시나리오 검증: 가입 → 게임 → 주요/일반/실패 턴 → 무결성 위반 차단 → 이어하기 → 엔딩 → 탈퇴
-- psql -v ON_ERROR_STOP=1 -d team1 -f scenario_test.sql   (모든 검증은 롤백되어 DB에 흔적 없음)
BEGIN;

CREATE OR REPLACE FUNCTION pg_temp.expect_fail(sql text, label text) RETURNS void AS $$
BEGIN
  BEGIN EXECUTE sql;
  EXCEPTION WHEN others THEN RAISE NOTICE 'PASS (차단됨) %: %', label, SQLERRM; RETURN; END;
  RAISE EXCEPTION 'FAIL: % 가 차단되지 않음', label;
END $$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION pg_temp.ok(cond boolean, label text) RETURNS void AS $$
BEGIN IF NOT cond THEN RAISE EXCEPTION 'FAIL: %', label; END IF; RAISE NOTICE 'PASS %', label; END $$ LANGUAGE plpgsql;

-- 1) 가입: 인증 → 가입 토큰 → 회원
INSERT INTO email_verifications (purpose, email, username, code_hash, expires_at, verified_at)
VALUES ('signup','jiyeon@test.com','jiyeon_01', repeat('a',64), now()+interval '5 min', now());
INSERT INTO auth_tokens (purpose, token_hash, email, verification_id, expires_at)
VALUES ('signup', repeat('b',64), 'jiyeon@test.com', currval('email_verifications_verification_id_seq'), now()+interval '15 min');
INSERT INTO users (username, email, password_hash, nickname, email_verified_at)
VALUES ('jiyeon_01','jiyeon@test.com','argon2$x','지연', now());
SELECT pg_temp.expect_fail($$INSERT INTO users (username,email,password_hash,nickname,email_verified_at)
  VALUES ('JIYEON_01','other@test.com','x','x',now())$$, '아이디 대소문자 중복');
SELECT pg_temp.expect_fail($$INSERT INTO users (username,email,password_hash,nickname,email_verified_at)
  VALUES ('ab','a@b.co','x','x',now())$$, '아이디 형식(4자 미만)');
SELECT pg_temp.expect_fail($$UPDATE email_verifications SET attempts = 6$$, '인증 시도 6회');

-- 2) 게임 시작 (B_M 윤도현)
INSERT INTO games (user_id, variant_id, scoring_version)
SELECT user_id, 'B_M', 'v1.0' FROM users WHERE username='jiyeon_01';
INSERT INTO episode_progress (game_id, episode_id, status, affinity_start, trust_start, started_at)
SELECT game_id, 'EP1', 'in_progress', 0, 0, now() FROM games;
SELECT pg_temp.expect_fail($$INSERT INTO games (user_id, variant_id, scoring_version)
  SELECT user_id,'A_F','v1.0' FROM users$$, '진행 중 게임 2개');

-- 3) EP1 1턴: 주요대화 (공포 영화 선호 → 호감 +3, 키워드 저장)
DO $$
DECLARE g bigint; t bigint; mu bigint; mn bigint; a bigint; k bigint;
BEGIN
  SELECT game_id INTO g FROM games;
  INSERT INTO turns (game_id, episode_id, turn_no, affinity_before, trust_before) VALUES (g,'EP1',1,0,0) RETURNING turn_id INTO t;
  UPDATE games SET msg_seq = msg_seq + 1 WHERE game_id = g;
  INSERT INTO dialogue_messages (game_id, turn_id, episode_id, seq, speaker, text, input_mode, stt_raw, stt_confidence)
  VALUES (g,t,'EP1',1,'user','저는 공포 영화를 제일 좋아해요.','voice','저는 공포 영화를 제일 좋아해요',0.93) RETURNING message_id INTO mu;
  INSERT INTO turn_analyses (turn_id, raw_output, is_valid, analysis_json, model, prompt_version)
  VALUES (t,'{...}',true,'{"intent":"preference_share","affinity_delta":3,"trust_delta":0}','gpt-4o-mini','p1') RETURNING analysis_id INTO a;
  UPDATE games SET msg_seq = msg_seq + 1 WHERE game_id = g;
  INSERT INTO dialogue_messages (game_id, turn_id, episode_id, seq, speaker, text)
  VALUES (g,t,'EP1',2,'npc','헐, 저도 공포 영화 완전 좋아해요! 최애가 뭐예요?') RETURNING message_id INTO mn;
  INSERT INTO key_dialogues (turn_id, game_id, episode_id, turn_no, user_message_id, npc_message_id, analysis_id,
         key_reasons, affinity_delta, trust_delta, affinity_after, trust_after, matched_likes, reason, scoring_version)
  VALUES (t,g,'EP1',1,mu,mn,a, ARRAY['score_change','preference'], 3,0,3,0, ARRAY['horror'], '취향 일치(공포)', 'v1.0')
  RETURNING key_id INTO k;
  INSERT INTO preference_memories (game_id, source_key_id, category, value_code, polarity, confidence)
  VALUES (g,k,'movie_genre','horror','like',0.92);
  UPDATE turns SET status='committed', is_key=true, affinity_after=3, trust_after=0, committed_at=now() WHERE turn_id=t;
  UPDATE games SET affinity=3, trust=0, current_turn=1 WHERE game_id=g;
END $$;

-- 4) EP1 2턴: 일반 대화 (변화 0 → key_dialogues 없음)
DO $$
DECLARE g bigint; t bigint;
BEGIN
  SELECT game_id INTO g FROM games;
  INSERT INTO turns (game_id, episode_id, turn_no, affinity_before, trust_before) VALUES (g,'EP1',2,3,0) RETURNING turn_id INTO t;
  INSERT INTO dialogue_messages (game_id, turn_id, episode_id, seq, speaker, text, input_mode) VALUES (g,t,'EP1',3,'user','여기 커피 맛있네요.','text');
  INSERT INTO dialogue_messages (game_id, turn_id, episode_id, seq, speaker, text) VALUES (g,t,'EP1',4,'npc','그쵸? 여기 라떼가 유명해요.');
  INSERT INTO turn_analyses (turn_id, raw_output, is_valid, analysis_json) VALUES (t,'{...}',true,'{"affinity_delta":0}');
  UPDATE turns SET status='committed', affinity_after=3, trust_after=0, committed_at=now() WHERE turn_id=t;
  UPDATE games SET current_turn=2, msg_seq=4 WHERE game_id=g;
END $$;

-- 5) EP1 3턴 1차 시도: STT 실패 → 메시지 error, 턴 failed, 점수·턴 변화 없음 → 2차 시도 확정
DO $$
DECLARE g bigint; t bigint;
BEGIN
  SELECT game_id INTO g FROM games;
  INSERT INTO turns (game_id, episode_id, turn_no, attempt_no, status, fail_code) VALUES (g,'EP1',3,1,'failed','V004_SILENCE') RETURNING turn_id INTO t;
  INSERT INTO dialogue_messages (game_id, turn_id, episode_id, seq, speaker, text, input_mode, status, error_code)
  VALUES (g,t,'EP1',5,'user','(인식 실패)','voice','error','V004_SILENCE');
  INSERT INTO turns (game_id, episode_id, turn_no, attempt_no, status, committed_at) VALUES (g,'EP1',3,2,'committed',now());
  UPDATE games SET msg_seq=5, current_turn=3 WHERE game_id=g;
END $$;

-- 6) 무결성 위반 차단
SELECT pg_temp.expect_fail($$INSERT INTO turns (game_id, episode_id, turn_no, attempt_no, status)
  SELECT game_id,'EP1',1,9,'committed' FROM games$$, '같은 턴 이중 확정');
SELECT pg_temp.expect_fail($$INSERT INTO key_dialogues (turn_id,game_id,episode_id,turn_no,user_message_id,analysis_id,
  key_reasons,affinity_delta,trust_delta,affinity_after,trust_after,reason,scoring_version)
  SELECT t.turn_id,t.game_id,'EP1',2,(SELECT min(message_id) FROM dialogue_messages),(SELECT min(analysis_id) FROM turn_analyses),
  ARRAY['score_change'],15,0,18,0,'x','v1.0' FROM turns t WHERE turn_no=2$$, '턴당 변화량 +15');
SELECT pg_temp.expect_fail($$INSERT INTO key_dialogues (turn_id,game_id,episode_id,turn_no,user_message_id,analysis_id,
  key_reasons,affinity_delta,trust_delta,affinity_after,trust_after,reason,scoring_version)
  SELECT t.turn_id,t.game_id,'EP1',2,(SELECT min(message_id) FROM dialogue_messages),(SELECT min(analysis_id) FROM turn_analyses),
  ARRAY['vibes'],1,0,4,0,'x','v1.0' FROM turns t WHERE turn_no=2$$, '허용 안 된 주요대화 사유');
SELECT pg_temp.expect_fail($$INSERT INTO preference_memories (game_id,source_key_id,category,value_code,polarity,confidence)
  SELECT game_id,key_id,'movie_genre','공포','like',0.9 FROM key_dialogues$$, '택소노미 밖 키워드');
SELECT pg_temp.expect_fail($$INSERT INTO preference_memories (game_id,source_key_id,category,value_code,polarity,confidence)
  SELECT game_id,key_id,'reading','mystery','like',0.5 FROM key_dialogues$$, '신뢰도 0.6 미만 키워드');
SELECT pg_temp.expect_fail($$INSERT INTO dialogue_messages (game_id,episode_id,seq,speaker,text,input_mode)
  SELECT game_id,'EP1',99,'npc','x','voice' FROM games$$, 'NPC 메시지에 입력방식');
SELECT pg_temp.expect_fail($$INSERT INTO media_assets (asset_key,kind,category,storage_path,source)
  VALUES ('intro.X','audio','intro','x','tts')$$, '소개 음성에 캐릭터·언어 누락');

-- 7) 정합성·이어하기
SELECT pg_temp.ok((SELECT bool_and(consistent) FROM v_score_audit), '점수 = 주요대화 합계');
SELECT pg_temp.ok((SELECT count(*) FROM dialogue_messages) = 5, '전체 대화 5건(오류 포함)');
SELECT pg_temp.ok((SELECT count(*) FROM key_dialogues) = 1, '주요대화 1건');
SELECT pg_temp.ok((SELECT current_turn = 3 AND memories::text LIKE '%horror%' FROM v_resume_point), '이어하기: 3턴 + horror 기억');

-- 8) 엔딩 → 탈퇴 시 전체 삭제
INSERT INTO endings (game_id, ending_choice, decided_by, ending_turn_id, final_affinity, final_trust)
SELECT g.game_id, 'A_continue', 'user', (SELECT max(turn_id) FROM turns), g.affinity, g.trust FROM games g;
UPDATE games SET status='finished', finished_at=now();
DELETE FROM users WHERE username='jiyeon_01';
SELECT pg_temp.ok((SELECT count(*) FROM games) + (SELECT count(*) FROM dialogue_messages)
                + (SELECT count(*) FROM key_dialogues) + (SELECT count(*) FROM preference_memories) = 0, '탈퇴 시 게임·대화·기억 연쇄 삭제');

ROLLBACK;
