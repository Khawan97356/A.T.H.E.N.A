CREATE TABLE IF NOT EXISTS tool_approvals (
    id BIGSERIAL PRIMARY KEY,

    tool_name VARCHAR(100) NOT NULL,

    arguments JSONB NOT NULL DEFAULT '{}'::jsonb,

    status VARCHAR(20) NOT NULL DEFAULT 'pending',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    expires_at TIMESTAMPTZ NOT NULL
        DEFAULT (NOW() + INTERVAL '5 minutes'),

    decided_at TIMESTAMPTZ,

    executed_at TIMESTAMPTZ,

    CONSTRAINT tool_approvals_status_check
    CHECK (
        status IN (
            'pending',
            'approved',
            'rejected',
            'executing',
            'executed',
            'failed',
            'expired'
        )
    )
);

CREATE INDEX IF NOT EXISTS idx_tool_approvals_status
ON tool_approvals(status);

CREATE INDEX IF NOT EXISTS idx_tool_approvals_created
ON tool_approvals(created_at DESC);