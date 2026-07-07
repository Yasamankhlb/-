-- Telegram Assistant schema (SQLite)
-- Generated from SQLAlchemy models; version 1

CREATE TABLE IF NOT EXISTS chats (
    id INTEGER PRIMARY KEY,
    telegram_chat_id VARCHAR(64) NOT NULL UNIQUE,
    chat_type VARCHAR(16) NOT NULL,
    title VARCHAR(255),
    username VARCHAR(128),
    is_personal BOOLEAN DEFAULT 1,
    is_monitored_channel BOOLEAN DEFAULT 0,
    default_mode VARCHAR(32) DEFAULT 'approve_before_send',
    last_message_at DATETIME,
    unread_count INTEGER DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS contact_policies (
    id INTEGER PRIMARY KEY,
    chat_id INTEGER NOT NULL UNIQUE REFERENCES chats(id),
    mode VARCHAR(32) DEFAULT 'approve_before_send',
    is_whitelisted BOOLEAN DEFAULT 0,
    max_auto_replies_per_day INTEGER DEFAULT 5,
    allowed_topics JSON DEFAULT '[]',
    quiet_hours_start VARCHAR(8),
    quiet_hours_end VARCHAR(8),
    timezone VARCHAR(64) DEFAULT 'Asia/Tehran',
    escalation_keywords JSON DEFAULT '[]',
    blocked BOOLEAN DEFAULT 0
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY,
    chat_id INTEGER NOT NULL REFERENCES chats(id),
    telegram_message_id INTEGER NOT NULL,
    sender_id VARCHAR(64),
    sender_name VARCHAR(255),
    text TEXT,
    media_type VARCHAR(64),
    is_outgoing BOOLEAN DEFAULT 0,
    is_read BOOLEAN DEFAULT 0,
    classification VARCHAR(32),
    sensitivity_flags JSON DEFAULT '[]',
    received_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    processed_at DATETIME,
    needs_reply BOOLEAN DEFAULT 0,
    UNIQUE(chat_id, telegram_message_id)
);

CREATE INDEX IF NOT EXISTS ix_messages_classification_needs_reply
    ON messages(classification, needs_reply);

CREATE TABLE IF NOT EXISTS drafts (
    id INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL REFERENCES messages(id),
    generated_text TEXT NOT NULL,
    edited_text TEXT,
    status VARCHAR(16) DEFAULT 'pending',
    mode_at_generation VARCHAR(32) NOT NULL,
    model_used VARCHAR(128),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_drafts_status ON drafts(status);

CREATE TABLE IF NOT EXISTS approval_queue (
    id INTEGER PRIMARY KEY,
    draft_id INTEGER NOT NULL UNIQUE REFERENCES drafts(id),
    chat_id INTEGER NOT NULL REFERENCES chats(id),
    expires_at DATETIME,
    notified_at DATETIME,
    resolved_at DATETIME,
    resolution VARCHAR(16),
    control_message_id INTEGER
);

CREATE TABLE IF NOT EXISTS sent_replies (
    id INTEGER PRIMARY KEY,
    draft_id INTEGER REFERENCES drafts(id),
    chat_id INTEGER NOT NULL REFERENCES chats(id),
    final_text TEXT NOT NULL,
    telegram_sent_message_id INTEGER,
    sent_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    was_autopilot BOOLEAN DEFAULT 0
);

CREATE TABLE IF NOT EXISTS style_memory (
    id INTEGER PRIMARY KEY,
    chat_id INTEGER REFERENCES chats(id),
    approved_text_hash VARCHAR(64) NOT NULL,
    approved_text_excerpt VARCHAR(256) NOT NULL,
    topic_tag VARCHAR(64),
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS daily_summaries (
    id INTEGER PRIMARY KEY,
    summary_date VARCHAR(10) NOT NULL UNIQUE,
    content_fa TEXT NOT NULL,
    stats_json JSON DEFAULT '{}',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY,
    alert_type VARCHAR(64) NOT NULL,
    chat_id INTEGER REFERENCES chats(id),
    message_id INTEGER REFERENCES messages(id),
    payload_json JSON DEFAULT '{}',
    sent_at DATETIME,
    acknowledged_at DATETIME
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY,
    event_type VARCHAR(64) NOT NULL,
    actor VARCHAR(64) DEFAULT 'system',
    chat_id INTEGER REFERENCES chats(id),
    details_json JSON DEFAULT '{}',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS ix_audit_logs_created_at ON audit_logs(created_at);

CREATE TABLE IF NOT EXISTS rate_limit_counters (
    id INTEGER PRIMARY KEY,
    chat_id INTEGER REFERENCES chats(id),
    counter_type VARCHAR(64) NOT NULL,
    count INTEGER DEFAULT 0,
    window_start DATETIME NOT NULL
);
