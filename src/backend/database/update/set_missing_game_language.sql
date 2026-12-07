-- Preserve known language; repair only a currently playing user's NULL row.
UPDATE game_sessions SET language = %s
WHERE game_id = %s AND user_id = %s AND status = 'playing' AND language IS NULL
RETURNING language;
