CREATE TABLE IF NOT EXISTS telemetry (
    id BIGSERIAL PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    line_id TEXT NOT NULL DEFAULT 'line-1',
    line_state TEXT NOT NULL CHECK (line_state IN ('IDLE', 'RUN', 'HOLD', 'FAULT', 'MAINT')),
    mode TEXT NOT NULL CHECK (mode IN ('AUTO', 'MANUAL')),
    estop BOOLEAN NOT NULL DEFAULT FALSE,
    recipe_id TEXT NOT NULL CHECK (recipe_id IN ('STD', 'MINI')),
    r1_state TEXT NOT NULL CHECK (r1_state IN ('IDLE', 'RUN', 'BYPASS', 'FAULT')),
    r2_state TEXT NOT NULL CHECK (r2_state IN ('IDLE', 'RUN', 'BYPASS', 'FAULT')),
    r3_state TEXT NOT NULL CHECK (r3_state IN ('IDLE', 'RUN', 'BYPASS', 'FAULT')),
    active_fault TEXT,
    packml_state TEXT NOT NULL DEFAULT 'EXECUTE',
    packml_state_code INTEGER NOT NULL DEFAULT 6,
    packml_substate TEXT NOT NULL DEFAULT 'NORMAL',
    packml_timers_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    mag_bottles INTEGER NOT NULL CHECK (mag_bottles >= 0),
    mag_caps INTEGER NOT NULL CHECK (mag_caps >= 0),
    tank_level_pct DOUBLE PRECISION NOT NULL CHECK (tank_level_pct >= 0 AND tank_level_pct <= 100),
    batch_fill INTEGER NOT NULL CHECK (batch_fill >= 0),
    batch_size INTEGER NOT NULL CHECK (batch_size > 0),
    batch_count INTEGER NOT NULL CHECK (batch_count >= 0),
    bottles_ok INTEGER NOT NULL CHECK (bottles_ok >= 0),
    reject_no_cap INTEGER NOT NULL CHECK (reject_no_cap >= 0),
    reject_dose INTEGER NOT NULL CHECK (reject_dose >= 0),
    reject_label INTEGER NOT NULL CHECK (reject_label >= 0),
    planned_s DOUBLE PRECISION NOT NULL CHECK (planned_s >= 0),
    runtime_s DOUBLE PRECISION NOT NULL CHECK (runtime_s >= 0),
    oee_pct DOUBLE PRECISION NOT NULL CHECK (oee_pct >= 0 AND oee_pct <= 100),
    avail_pct DOUBLE PRECISION NOT NULL CHECK (avail_pct >= 0 AND avail_pct <= 100),
    perf_pct DOUBLE PRECISION NOT NULL CHECK (perf_pct >= 0 AND perf_pct <= 100),
    qual_pct DOUBLE PRECISION NOT NULL CHECK (qual_pct >= 0 AND qual_pct <= 100)
);

CREATE INDEX IF NOT EXISTS idx_telemetry_ts
    ON telemetry (ts DESC);

CREATE TABLE IF NOT EXISTS alarms (
    id BIGSERIAL PRIMARY KEY,
    ts TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    line_id TEXT NOT NULL DEFAULT 'line-1',
    code TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('INFO', 'WARNING', 'CRITICAL')),
    message TEXT NOT NULL,
    acknowledged BOOLEAN NOT NULL DEFAULT FALSE,
    acknowledged_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_alarms_active
    ON alarms (acknowledged, ts DESC);