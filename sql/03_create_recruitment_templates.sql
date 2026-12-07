-- Local single-user recruitment workspace; no analytical table changes.
CREATE SCHEMA IF NOT EXISTS scoutiq_recruitment;
CREATE TABLE IF NOT EXISTS scoutiq_recruitment.search_templates (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 100),
    settings jsonb NOT NULL CHECK (jsonb_typeof(settings) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS search_templates_name_ci
    ON scoutiq_recruitment.search_templates (lower(name));
