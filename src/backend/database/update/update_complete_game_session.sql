-- update_complete_game_session.sql
-- 15번째 턴 저장 후 게임 완료 및 엔딩 확정
-- 파라미터: game_id, user_id
-- game_turns 15턴 INSERT 직후 동일 트랜잭션에서 실행

UPDATE game_sessions AS gs
SET current_turn = 15,
    affection = gt.current_affection,
    trust = gt.current_trust,
    status = 'completed',

    -- 최종 호감도와 신뢰도의 평균에 따른 엔딩 판정
    -- 연인: 평균 70 이상
    -- 썸: 평균 55 이상
    -- 친구: 평균 35 이상
    -- 남남: 평균 35 미만
    ending_type = CASE
        WHEN gt.current_affection + gt.current_trust >= 140 THEN 'lover'
        WHEN gt.current_affection + gt.current_trust >= 110 THEN 'flirting'
        WHEN gt.current_affection + gt.current_trust >= 70 THEN 'friend'
        ELSE 'stranger'
    END,

    completed_at = now()
FROM game_turns AS gt, characters AS c
WHERE gs.game_id = %s AND gs.user_id = %s
    AND gs.status = 'playing'
    AND gs.current_episode = 3 AND gs.current_turn = 14
    AND gt.game_id = gs.game_id AND gt.turn_number = 15
    AND gt.previous_affection = gs.affection
    AND gt.previous_trust = gs.trust
    AND c.character_id = gs.character_id
    AND gt.personality_type = c.personality_type
RETURNING gs.game_id, gs.current_episode, gs.current_turn,
          gs.affection, gs.trust, gs.status, gs.ending_type, gs.completed_at;
