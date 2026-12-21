CREATE TABLE IF NOT EXISTS plans (
    id BIGSERIAL PRIMARY KEY,

    goal TEXT NOT NULL,

    status VARCHAR(20)
        NOT NULL DEFAULT 'active',

    created_at TIMESTAMPTZ
        NOT NULL DEFAULT NOW(),

    updated_at TIMESTAMPTZ
        NOT NULL DEFAULT NOW(),

    CONSTRAINT plans_status_check
        CHECK (
            status IN (
                'active',
                'completed',
                'cancelled'
            )
        )
);


CREATE TABLE IF NOT EXISTS plan_steps (
    id BIGSERIAL PRIMARY KEY,

    plan_id BIGINT NOT NULL
        REFERENCES plans(id)
        ON DELETE CASCADE,

    position INTEGER NOT NULL,

    description TEXT NOT NULL,

    completed BOOLEAN
        NOT NULL DEFAULT FALSE,

    created_at TIMESTAMPTZ
        NOT NULL DEFAULT NOW(),

    CONSTRAINT plan_steps_position_unique
        UNIQUE (plan_id, position),

    CONSTRAINT plan_steps_position_positive
        CHECK (position > 0)
);


CREATE INDEX IF NOT EXISTS idx_plan_steps_plan_id
ON plan_steps(plan_id);