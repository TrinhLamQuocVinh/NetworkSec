ALTER TABLE aggregated_alerts
    DROP CONSTRAINT IF EXISTS aggregated_alerts_status_change_source_check,
    ADD CONSTRAINT aggregated_alerts_status_change_source_check
        CHECK (status_change_source IN (
            'system', 'operator', 'ospf_recovery', 'ospf_reassessment',
            'interface_recovery', 'interface_reassessment', 'rule_recovery', 'rule_reassessment',
            'telegram'
        ));

ALTER TABLE alert_status_history
    DROP CONSTRAINT IF EXISTS alert_status_history_source_check,
    ADD CONSTRAINT alert_status_history_source_check
        CHECK (source IN (
            'baseline', 'system', 'operator', 'ospf_recovery', 'ospf_reassessment',
            'interface_recovery', 'interface_reassessment', 'rule_recovery', 'rule_reassessment',
            'telegram'
        ));

CREATE TABLE telegram_settings (
    id SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    min_severity TEXT NOT NULL DEFAULT 'high'
        CHECK (min_severity IN ('low', 'medium', 'high', 'critical')),
    rate_limit INTEGER NOT NULL DEFAULT 20 CHECK (rate_limit >= 1),
    rate_window_seconds INTEGER NOT NULL DEFAULT 60 CHECK (rate_window_seconds >= 1),
    timezone TEXT NOT NULL DEFAULT 'Asia/Ho_Chi_Minh',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_by TEXT
);

INSERT INTO telegram_settings (id) VALUES (1) ON CONFLICT (id) DO NOTHING;

CREATE TABLE telegram_rule_mutes (
    id BIGSERIAL PRIMARY KEY,
    rule_key TEXT NOT NULL,
    target TEXT,
    reason TEXT,
    muted_by TEXT NOT NULL,
    muted_until TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_telegram_rule_mutes_rule_until
    ON telegram_rule_mutes (rule_key, muted_until);

CREATE TABLE telegram_delivery_logs (
    id BIGSERIAL PRIMARY KEY,
    alert_id TEXT,
    chat_id TEXT NOT NULL,
    direction TEXT NOT NULL DEFAULT 'outbound',
    action TEXT NOT NULL DEFAULT 'notify',
    status TEXT NOT NULL,
    message_id BIGINT,
    error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_telegram_delivery_logs_created_at
    ON telegram_delivery_logs (created_at DESC);
CREATE INDEX idx_telegram_delivery_logs_alert_id
    ON telegram_delivery_logs (alert_id);

CREATE TABLE telegram_alert_sync_outbox (
    id BIGSERIAL PRIMARY KEY,
    aggregate_id TEXT NOT NULL,
    status TEXT NOT NULL,
    actor TEXT,
    note TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    processed_at TIMESTAMPTZ,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT
);

CREATE INDEX idx_telegram_alert_sync_outbox_pending
    ON telegram_alert_sync_outbox (processed_at, created_at);

CREATE FUNCTION enqueue_telegram_alert_sync() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM ospf_incidents WHERE aggregate_id = NEW.aggregate_id
    ) AND EXISTS (
        SELECT 1 FROM telegram_message_state WHERE aggregate_id = NEW.aggregate_id
    ) THEN
        INSERT INTO telegram_alert_sync_outbox (aggregate_id, status, actor, note)
        VALUES (NEW.aggregate_id, NEW.status, NEW.actor, NEW.note);
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER telegram_alert_sync_operator
    AFTER INSERT ON alert_status_history
    FOR EACH ROW WHEN (NEW.source = 'operator')
    EXECUTE FUNCTION enqueue_telegram_alert_sync();
