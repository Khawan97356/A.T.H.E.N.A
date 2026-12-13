-- 001_memories.sql
-- Tables de la mémoire persistante.
-- Idempotent : peut être rejoué sans casser la base.
-- Ne pas mettre BEGIN / COMMIT ici : le lanceur gère la transaction.

CREATE TABLE IF NOT EXISTS conversations (
    id BIGSERIAL PRIMARY KEY,
    message TEXT NOT NULL,
    response TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS memories (
    id BIGSERIAL PRIMARY KEY,
    memory_key TEXT NOT NULL,
    memory_value TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Ajout des colonnes si la table existait déjà.
ALTER TABLE memories ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

ALTER TABLE memories ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW();

-- Requis par ON CONFLICT (memory_key) dans memory.py.
-- Si cet index échoue à cause de doublons, nettoie d'abord :
--   DELETE FROM memories a USING memories b
--   WHERE a.id > b.id AND a.memory_key = b.memory_key;
CREATE UNIQUE INDEX IF NOT EXISTS memories_memory_key_key ON memories (memory_key);

CREATE INDEX IF NOT EXISTS memories_updated_at_idx ON memories (updated_at DESC);

CREATE INDEX IF NOT EXISTS conversations_created_at_idx ON conversations (created_at DESC);
