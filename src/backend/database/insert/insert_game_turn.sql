-- insert_game_turn.sql
-- 확정된 사용자 발화, NPC 응답, AI 분석값 및 점수 저장
-- 파라미터 순서: game_id, user_id, personality_type, turn_number,
-- user_utterance, ai_response, conversation_context,
-- preference_match, dislike_match, empathy, interest, sincerity, context_match,
-- empathy_agreement, empathy_comfort, empathy_encouragement, empathy_advice,
-- repetition_count, previous_affection, previous_trust,
-- affection_change, trust_change, current_affection, current_trust
-- 이전 점수·유형·턴은 외부 모델 계산에 사용한 스냅샷 값 전달
-- 게임 행 잠금 후 동일 트랜잭션에서 실행; 0행 반환/오류 시 ROLLBACK

WITH input AS (
    SELECT %s::uuid AS game_id, %s::uuid AS user_id,
           %s::text AS personality_type, %s::smallint AS turn_number,
           %s::text AS user_utterance, %s::text AS ai_response,
           %s::text AS conversation_context,

           -- LLM 분석값
           %s::double precision AS preference_match,
           %s::double precision AS dislike_match,
           %s::double precision AS empathy,
           %s::double precision AS interest,
           %s::double precision AS sincerity,
           %s::double precision AS context_match,

           -- AI Hub 공감 유형 분석값
           %s::double precision AS empathy_agreement,
           %s::double precision AS empathy_comfort,
           %s::double precision AS empathy_encouragement,
           %s::double precision AS empathy_advice,

           -- Python 분석값
           %s::smallint AS repetition_count,

           -- 이전 점수
           %s::smallint AS previous_affection,
           %s::smallint AS previous_trust,

           -- XGBoost 원본 예측 변화량
           %s::double precision AS affection_change,
           %s::double precision AS trust_change,

           -- 최종 반영 점수
           %s::smallint AS current_affection,
           %s::smallint AS current_trust
)

INSERT INTO game_turns (
    game_id, personality_type, turn_number,
    user_utterance, ai_response, conversation_context,
    preference_match, dislike_match, empathy,
    interest, sincerity, context_match,
    empathy_agreement, empathy_comfort,
    empathy_encouragement, empathy_advice,
    repetition_count,
    previous_affection, previous_trust,
    affection_change, trust_change,
    current_affection, current_trust
)

SELECT gs.game_id, c.personality_type, i.turn_number,
       i.user_utterance, i.ai_response, i.conversation_context,
       i.preference_match, i.dislike_match, i.empathy,
       i.interest, i.sincerity, i.context_match,
       i.empathy_agreement, i.empathy_comfort,
       i.empathy_encouragement, i.empathy_advice,
       i.repetition_count,
       i.previous_affection, i.previous_trust,
       i.affection_change, i.trust_change,
       i.current_affection, i.current_trust

FROM input AS i

JOIN game_sessions AS gs
    ON gs.game_id = i.game_id
    AND gs.user_id = i.user_id

JOIN characters AS c
    ON c.character_id = gs.character_id

-- 게임 상태, 성격 유형, 턴 번호 및 이전 점수 검증
WHERE gs.status = 'playing'
    AND i.personality_type = c.personality_type
    AND i.turn_number = gs.current_turn + 1
    AND i.previous_affection = gs.affection
    AND i.previous_trust = gs.trust

-- 현재 에피소드의 턴 범위 검증
    -- 다음 EP로 이동한 후에만 6턴·11턴 저장 가능
    AND (
        (gs.current_episode = 1 AND i.turn_number BETWEEN 1 AND 5)
      OR (gs.current_episode = 2 AND i.turn_number BETWEEN 6 AND 10)
      OR (gs.current_episode = 3 AND i.turn_number BETWEEN 11 AND 15)
    )

-- 동일 게임의 턴 중복 저장 방지
ON CONFLICT (game_id, turn_number) DO NOTHING

RETURNING turn_id, game_id, turn_number, current_affection, current_trust;
