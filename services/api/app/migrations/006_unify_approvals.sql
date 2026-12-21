-- 006_unify_approvals.sql
-- Unifie pending_actions et tool_approvals autour de la table canonique tool_approvals.
-- Idempotent et sans BEGIN / COMMIT (le lanceur gère la transaction).
-- Ne supprime pas la table historique pending_actions (migration non destructive).

ALTER TABLE tool_approvals
ADD COLUMN IF NOT EXISTS permission VARCHAR(20) NOT NULL DEFAULT 'write'
    CHECK (permission IN ('read', 'write', 'sensitive'));

ALTER TABLE tool_approvals
ADD COLUMN IF NOT EXISTS reason TEXT NOT NULL DEFAULT '';

ALTER TABLE tool_approvals
ADD COLUMN IF NOT EXISTS source VARCHAR(30) NOT NULL DEFAULT 'api';

ALTER TABLE tool_approvals
ADD COLUMN IF NOT EXISTS result JSONB;

ALTER TABLE tool_approvals
ADD COLUMN IF NOT EXISTS error TEXT;

CREATE INDEX IF NOT EXISTS idx_tool_approvals_status_created_at
ON tool_approvals(status, created_at DESC);

-- Ajoute une clé étrangère propre vers tool_approvals dans action_logs tout en
-- conservant pending_action_id pour compatibilité descendante (API & historique).
ALTER TABLE action_logs
ADD COLUMN IF NOT EXISTS approval_id BIGINT
    REFERENCES tool_approvals(id)
    ON DELETE SET NULL;

ALTER TABLE action_logs
DROP CONSTRAINT IF EXISTS action_logs_pending_action_id_fkey;

CREATE INDEX IF NOT EXISTS idx_action_logs_approval_id
ON action_logs(approval_id);
