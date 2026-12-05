PRAGMA foreign_keys = ON;

BEGIN;

CREATE TABLE IF NOT EXISTS metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

INSERT OR IGNORE INTO metadata
VALUES ('schema_version', '1');

CREATE TABLE IF NOT EXISTS acquisition_files (
    file_sha256 TEXT PRIMARY KEY,
    path TEXT NOT NULL,
    topic TEXT NOT NULL,
    writer_schema_sha256 TEXT NOT NULL,
    registered_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS enrichment (
    id INTEGER PRIMARY KEY,

    dia_source_id TEXT NOT NULL,
    processed_mjd_tai REAL NOT NULL,
    canonical_payload_sha256 TEXT NOT NULL,

    field_name TEXT NOT NULL
        CHECK (field_name IN ('ssSource', 'xm')),

    payload TEXT NOT NULL
        CHECK (json_valid(payload)),

    payload_sha256 TEXT NOT NULL,

    file_sha256 TEXT NOT NULL
        REFERENCES acquisition_files(file_sha256),

    record_index INTEGER NOT NULL,
    compatibility_policy TEXT NOT NULL,
    validated_utc TEXT NOT NULL,

    UNIQUE (
        dia_source_id,
        processed_mjd_tai,
        canonical_payload_sha256,
        field_name,
        payload_sha256,
        file_sha256,
        record_index,
        compatibility_policy
    )
);

CREATE INDEX IF NOT EXISTS enrichment_lookup
ON enrichment (
    dia_source_id,
    processed_mjd_tai,
    canonical_payload_sha256,
    field_name
);

CREATE VIEW IF NOT EXISTS enrichment_conflicts AS
SELECT
    dia_source_id,
    processed_mjd_tai,
    canonical_payload_sha256,
    field_name,
    COUNT(DISTINCT payload_sha256) AS distinct_payloads
FROM enrichment
GROUP BY
    dia_source_id,
    processed_mjd_tai,
    canonical_payload_sha256,
    field_name
HAVING COUNT(DISTINCT payload_sha256) > 1;

CREATE VIEW IF NOT EXISTS unambiguous_enrichment AS
SELECT
    dia_source_id,
    processed_mjd_tai,
    canonical_payload_sha256,
    field_name,
    MIN(payload) AS payload,
    payload_sha256
FROM enrichment
GROUP BY
    dia_source_id,
    processed_mjd_tai,
    canonical_payload_sha256,
    field_name
HAVING COUNT(DISTINCT payload_sha256) = 1;

COMMIT;
