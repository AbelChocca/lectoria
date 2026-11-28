-- Apply once to the existing PostgreSQL database before enabling worksheet submissions.
ALTER TABLE assessments
    ADD COLUMN IF NOT EXISTS parent_assessment_id UUID REFERENCES assessments(id);
CREATE INDEX IF NOT EXISTS ix_assessments_parent_assessment_id
    ON assessments (parent_assessment_id);
