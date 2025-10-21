-- MIGRATION SCRIPT to fix the temporary epic storage architecture
-- Drop the single integer column
ALTER TABLE epic_consolidation_temp DROP COLUMN IF EXISTS associated_chunk_id;

-- Add the new JSONB column to store an array of chunk IDs
-- Using JSONB is efficient for storing and querying arrays in PostgreSQL.
ALTER TABLE epic_consolidation_temp ADD COLUMN IF NOT EXISTS associated_chunk_ids JSONB NOT NULL DEFAULT '[]'::jsonb;

-- Optional: Add a unique constraint to prevent duplicate temporary epics per session
-- This enforces that the logic must update existing entries rather than creating new ones.
ALTER TABLE epic_consolidation_temp ADD CONSTRAINT unique_temp_epic_per_session UNIQUE (session_id, temp_epic_title);
