-- 007_conversation_sessions.sql
-- Historique par session : une session regroupe des échanges et garde
-- le résumé de fin de conversation.
-- Idempotent : peut être rejoué sans casser la base.

CREATE TABLE IF NOT EXISTS conversation_sessions (
    id BIGSERIAL PRIMARY KEY,
    session_key TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    message_count INTEGER NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX IF NOT EXISTS conversation_sessions_key_key
    ON conversation_sessions (session_key);

CREATE INDEX IF NOT EXISTS conversation_sessions_updated_at_idx
    ON conversation_sessions (updated_at DESC);

-- Rattache chaque échange à sa session (NULL pour les anciens échanges).
ALTER TABLE conversations
    ADD COLUMN IF NOT EXISTS session_id BIGINT
    REFERENCES conversation_sessions (id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS conversations_session_id_idx
    ON conversations (session_id);
