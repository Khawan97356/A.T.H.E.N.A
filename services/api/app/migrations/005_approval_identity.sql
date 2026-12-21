-- 005_approval_identity.sql
-- Ne pas mettre BEGIN / COMMIT ici : le lanceur gère la transaction.

CREATE TABLE IF NOT EXISTS athena_users (
    id UUID PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE tool_approvals
ADD COLUMN IF NOT EXISTS requested_by UUID;

ALTER TABLE tool_approvals
ADD COLUMN IF NOT EXISTS decided_by UUID;

CREATE INDEX IF NOT EXISTS idx_tool_approvals_requested_by
ON tool_approvals(requested_by);