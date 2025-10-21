-- MIGRATION SCRIPT to add audit fields to epic_consolidation_temp table
-- Add processed_at timestamp and final_epic_id foreign key for audit trail

-- Add processed_at column
ALTER TABLE epic_consolidation_temp ADD COLUMN IF NOT EXISTS processed_at TIMESTAMP WITH TIME ZONE;

-- Add final_epic_id column (foreign key to epics table)
ALTER TABLE epic_consolidation_temp ADD COLUMN IF NOT EXISTS final_epic_id INTEGER;

-- Add foreign key constraint
ALTER TABLE epic_consolidation_temp ADD CONSTRAINT fk_temp_epic_final_epic 
    FOREIGN KEY (final_epic_id) REFERENCES epics(id) ON DELETE SET NULL;

-- Add index for better query performance
CREATE INDEX IF NOT EXISTS idx_temp_epics_processed_at ON epic_consolidation_temp(processed_at);
CREATE INDEX IF NOT EXISTS idx_temp_epics_final_epic_id ON epic_consolidation_temp(final_epic_id);
