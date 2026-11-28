BEGIN;

CREATE TABLE IF NOT EXISTS students (
    id UUID PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    grade_level VARCHAR(40) NOT NULL,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS assessments (
    id UUID PRIMARY KEY,
    student_id UUID NOT NULL REFERENCES students(id),
    status VARCHAR(40) NOT NULL,
    teacher_context TEXT,
    analysis_payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    requires_teacher_review BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
ALTER TABLE assessments
    ADD COLUMN IF NOT EXISTS analysis_payload JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE assessments
    ADD COLUMN IF NOT EXISTS requires_teacher_review BOOLEAN NOT NULL DEFAULT TRUE;
CREATE INDEX IF NOT EXISTS ix_assessments_student_id ON assessments(student_id);

CREATE TABLE IF NOT EXISTS evidence (
    id UUID PRIMARY KEY,
    assessment_id UUID NOT NULL REFERENCES assessments(id),
    kind VARCHAR(20) NOT NULL,
    text TEXT,
    storage_path TEXT,
    media_type VARCHAR(100),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_evidence_assessment_id ON evidence(assessment_id);

CREATE TABLE IF NOT EXISTS findings (
    id UUID PRIMARY KEY,
    assessment_id UUID NOT NULL REFERENCES assessments(id),
    category VARCHAR(80) NOT NULL,
    observation TEXT NOT NULL,
    supporting_excerpt TEXT,
    comparison_to_reference BOOLEAN NOT NULL DEFAULT FALSE,
    reference_excerpt TEXT,
    evidence_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    source_refs JSONB NOT NULL DEFAULT '[]'::jsonb
);
ALTER TABLE findings ADD COLUMN IF NOT EXISTS supporting_excerpt TEXT;
ALTER TABLE findings
    ADD COLUMN IF NOT EXISTS comparison_to_reference BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE findings ADD COLUMN IF NOT EXISTS reference_excerpt TEXT;
CREATE INDEX IF NOT EXISTS ix_findings_assessment_id ON findings(assessment_id);

CREATE TABLE IF NOT EXISTS worksheets (
    id UUID PRIMARY KEY,
    assessment_id UUID NOT NULL REFERENCES assessments(id),
    status VARCHAR(20) NOT NULL,
    storage_path TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_worksheets_assessment_id ON worksheets(assessment_id);

COMMIT;
