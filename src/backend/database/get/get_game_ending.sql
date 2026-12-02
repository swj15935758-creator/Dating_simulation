-- get_game_ending.sql
-- 완료된 본인 게임의 엔딩 및 최종 평균 점수 조회
-- 파라미터: game_id, user_id
SELECT gs.game_id, c.name AS character_name,
       gs.affection, gs.trust,
       (gs.affection + gs.trust) / 2.0 AS final_average,
       gs.ending_type, gs.completed_at
FROM game_sessions AS gs
JOIN characters AS c ON c.character_id = gs.character_id
WHERE gs.game_id = %s AND gs.user_id = %s
    AND gs.status = 'completed';
