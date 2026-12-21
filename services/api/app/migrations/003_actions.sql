CREATE TABLE IF NOT EXISTS pending_actions (
    id BIGSERIAL PRIMARY KEY,

    tool_name VARCHAR(100) NOT NULL,

    permission VARCHAR(20) NOT NULL
        CHECK (permission IN ('read', 'write', 'sensitive')),

    arguments JSONB NOT NULL DEFAULT '{}'::jsonb,

    reason TEXT NOT NULL DEFAULT '',

    source VARCHAR(30) NOT NULL DEFAULT 'chat',

    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (
            status IN (
                'pending',
                'approved',
                'rejected',
                'executed',
                'failed'
            )
        ),

    result JSONB,

    error TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    decided_at TIMESTAMPTZ,

    executed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_pending_actions_status_created_at
ON pending_actions(status, created_at DESC);

CREATE TABLE IF NOT EXISTS action_logs (
    id BIGSERIAL PRIMARY KEY,

    tool_name VARCHAR(100) NOT NULL,

    permission VARCHAR(20) NOT NULL
        CHECK (permission IN ('read', 'write', 'sensitive')),

    arguments JSONB NOT NULL DEFAULT '{}'::jsonb,

    approved BOOLEAN NOT NULL DEFAULT FALSE,

    status VARCHAR(20) NOT NULL
        CHECK (
            status IN (
                'executed',
                'denied',
                'failed',
                'pending',
                'rejected'
            )
        ),

    source VARCHAR(30) NOT NULL DEFAULT 'api',

    pending_action_id BIGINT
        REFERENCES pending_actions(id)
        ON DELETE SET NULL,

    result JSONB,

    error TEXT,

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_action_logs_created_at
ON action_logs(created_at DESC);

CREATE INDEX IF NOT EXISTS idx_action_logs_tool_name
ON action_logs(tool_name);
