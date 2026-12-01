-- update_game_turn.sql
-- 일반 턴(1~14) 저장 후 세션의 누적 턴 및 점수 갱신
-- 파라미터: game_id, user_id, 저장할 turn_number
-- game_turns INSERT 직후 동일 트랜잭션에서 실행
UPDATE game_sessions AS gs
SET current_turn = gt.turn_number,
    affection = gt.current_affection,
    trust = gt.current_trust
FROM game_turns AS gt, characters AS c
WHERE gs.game_id = %s AND gs.user_id = %s
    AND gs.status = 'playing'
    AND gt.game_id = gs.game_id AND gt.turn_number = %s
    AND gt.turn_number = gs.current_turn + 1
    AND gt.turn_number BETWEEN 1 AND 14
    AND gt.previous_affection = gs.affection
    AND gt.previous_trust = gs.trust
    AND c.character_id = gs.character_id
    AND gt.personality_type = c.personality_type
    -- 다음 EP 이동 전에는 6턴·11턴 저장 금지
    AND ((gs.current_episode = 1 AND gt.turn_number BETWEEN 1 AND 5)
      OR (gs.current_episode = 2 AND gt.turn_number BETWEEN 6 AND 10)
      OR (gs.current_episode = 3 AND gt.turn_number BETWEEN 11 AND 14))
RETURNING gs.game_id, gs.current_episode, gs.current_turn,
          gs.affection, gs.trust, gs.status;
