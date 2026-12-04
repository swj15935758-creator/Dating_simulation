BEGIN;
ALTER TABLE game_sessions ADD COLUMN IF NOT EXISTS language VARCHAR(2);
ALTER TABLE game_sessions ALTER COLUMN language SET DEFAULT 'ko';
-- Historical NULL records are not guessed or overwritten.
COMMIT;
