CREATE TABLE IF NOT EXISTS telemetry (
    id BIGSERIAL PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    robot_id TEXT NOT NULL DEFAULT 'robot-1',
    speed DOUBLE PRECISION NOT NULL,
    battery DOUBLE PRECISION NOT NULL,
    distance_front DOUBLE PRECISION NOT NULL,
    mode TEXT NOT NULL,
    estop BOOLEAN NOT NULL DEFAULT FALSE,
    x DOUBLE PRECISION,
    y DOUBLE PRECISION
);

CREATE INDEX IF NOT EXISTS idx_telemetry_ts
    ON telemetry (ts DESC);

CREATE TABLE IF NOT EXISTS alarms (
    id BIGSERIAL PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    robot_id TEXT NOT NULL DEFAULT 'robot-1',
    code TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('INFO', 'WARNING', 'CRITICAL')),
    message TEXT NOT NULL,
    acknowledged BOOLEAN NOT NULL DEFAULT FALSE,
    acknowledged_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_alarms_active
    ON alarms (acknowledged, ts DESC);