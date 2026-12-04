BEGIN;
ALTER TABLE game_sessions ADD COLUMN IF NOT EXISTS language VARCHAR(2);
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_game_sessions_language' AND conrelid = 'game_sessions'::regclass) THEN
        ALTER TABLE game_sessions ADD CONSTRAINT ck_game_sessions_language CHECK (language IS NULL OR language IN ('ko','en'));
    END IF;
END $$;
COMMIT;
