BEGIN;

ALTER TABLE assessments ADD COLUMN IF NOT EXISTS confirmation_payload JSONB;
ALTER TABLE worksheets ADD COLUMN IF NOT EXISTS plan_payload JSONB;
ALTER TABLE worksheets ADD COLUMN IF NOT EXISTS lease_expires_at TIMESTAMPTZ;
CREATE UNIQUE INDEX IF NOT EXISTS uq_worksheets_assessment_id
    ON worksheets(assessment_id);

COMMIT;
