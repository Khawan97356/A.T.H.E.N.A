-- ATHENA v0.8.0
-- Knowledge Engine : schéma additif et non destructif.
-- Ne modifie aucune table existante.

BEGIN;

CREATE TABLE IF NOT EXISTS knowledge_records (
    id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS knowledge_revisions (
    id UUID PRIMARY KEY,
    knowledge_id UUID NOT NULL
        REFERENCES knowledge_records(id) ON DELETE RESTRICT,

    revision_number INTEGER NOT NULL
        CHECK (revision_number > 0),

    claim TEXT NOT NULL
        CHECK (LENGTH(BTRIM(claim)) > 0),

    verification_status TEXT NOT NULL
        CHECK (
            verification_status IN (
                'insufficient',
                'supported',
                'conflicted'
            )
        ),

    explanation TEXT,

    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (knowledge_id, revision_number),
    UNIQUE (id, knowledge_id)
);

CREATE TABLE IF NOT EXISTS knowledge_sources (
    id UUID PRIMARY KEY,

    title TEXT NOT NULL
        CHECK (LENGTH(BTRIM(title)) > 0),

    url TEXT NOT NULL
        CHECK (LENGTH(BTRIM(url)) > 0),

    source_type TEXT NOT NULL
        CHECK (
            source_type IN (
                'web',
                'documentation',
                'research'
            )
        ),

    retrieved_at TIMESTAMPTZ NOT NULL,

    content_sha256 TEXT
        CHECK (
            content_sha256 IS NULL
            OR content_sha256 ~ '^[0-9a-f]{64}$'
        ),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE knowledge_sources
    ADD COLUMN IF NOT EXISTS content_sha256 TEXT;

ALTER TABLE knowledge_sources
    DROP CONSTRAINT IF EXISTS knowledge_sources_content_sha256_check;

ALTER TABLE knowledge_sources
    ADD CONSTRAINT knowledge_sources_content_sha256_check
    CHECK (content_sha256 IS NULL OR content_sha256 ~ '^[0-9a-f]{64}$');

CREATE TABLE IF NOT EXISTS knowledge_evidence (
    id UUID PRIMARY KEY,

    revision_id UUID NOT NULL
        REFERENCES knowledge_revisions(id) ON DELETE RESTRICT,

    source_id UUID NOT NULL
        REFERENCES knowledge_sources(id) ON DELETE RESTRICT,

    supports_claim BOOLEAN NOT NULL,

    excerpt TEXT NOT NULL
        CHECK (LENGTH(BTRIM(excerpt)) > 0),

    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (revision_id, source_id, supports_claim)
);

CREATE INDEX IF NOT EXISTS idx_knowledge_revisions_lookup
    ON knowledge_revisions (
        knowledge_id,
        revision_number DESC
    );

CREATE INDEX IF NOT EXISTS idx_knowledge_evidence_revision
    ON knowledge_evidence (revision_id);

CREATE INDEX IF NOT EXISTS idx_knowledge_evidence_source
    ON knowledge_evidence (source_id);

COMMIT;