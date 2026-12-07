-- Authenticated user's completed games only.
SELECT COUNT(*) AS turn_count,
       COUNT(DISTINCT gs.game_id) AS game_count,
       AVG(gt.preference_match) AS preference_match,
       AVG(gt.empathy) AS empathy,
       AVG(gt.interest) AS interest,
       AVG(gt.sincerity) AS sincerity,
       AVG(gt.context_match) AS context_match,
       AVG(1 - gt.dislike_match) AS dislike_avoidance
FROM game_turns gt
JOIN game_sessions gs ON gs.game_id = gt.game_id
WHERE gs.user_id = %s AND gs.status = 'completed'
  AND (%s::uuid IS NULL OR gs.character_id = %s::uuid);
