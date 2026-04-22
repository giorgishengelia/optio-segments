-- Clients
CREATE TABLE IF NOT EXISTS clients (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    total_spent NUMERIC(10,2) DEFAULT 0,
    last_transaction_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE
);

-- Segments
CREATE TABLE IF NOT EXISTS segments (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    type VARCHAR(20) NOT NULL CHECK (type IN ('dynamic', 'static')),
    rules JSONB NOT NULL DEFAULT '[]',
    created_at TIMESTAMP DEFAULT NOW(),
    frozen_at TIMESTAMP
);

-- Tracks which clients are currently in each segment
CREATE TABLE IF NOT EXISTS segment_memberships (
    segment_id INTEGER REFERENCES segments(id) ON DELETE CASCADE,
    client_id INTEGER REFERENCES clients(id) ON DELETE CASCADE,
    added_at TIMESTAMP DEFAULT NOW(),
    PRIMARY KEY (segment_id, client_id)
);

-- Every change: who joined, who left, when
CREATE TABLE IF NOT EXISTS delta_log (
    id SERIAL PRIMARY KEY,
    segment_id INTEGER REFERENCES segments(id) ON DELETE CASCADE,
    client_id INTEGER REFERENCES clients(id) ON DELETE CASCADE,
    change_type VARCHAR(10) NOT NULL CHECK (change_type IN ('added', 'removed')),
    changed_at TIMESTAMP DEFAULT NOW()
);

-- Transactions (used by filter rules)
CREATE TABLE IF NOT EXISTS transactions (
    id SERIAL PRIMARY KEY,
    client_id INTEGER REFERENCES clients(id) ON DELETE CASCADE,
    amount NUMERIC(10,2) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Tracks which segments depend on other segments (for cascade)
CREATE TABLE IF NOT EXISTS segment_dependencies (
    parent_segment_id INTEGER REFERENCES segments(id) ON DELETE CASCADE,
    child_segment_id INTEGER REFERENCES segments(id) ON DELETE CASCADE,
    PRIMARY KEY (parent_segment_id, child_segment_id)
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_transactions_client_id ON transactions(client_id);
CREATE INDEX IF NOT EXISTS idx_transactions_created_at ON transactions(created_at);
CREATE INDEX IF NOT EXISTS idx_delta_log_segment_id ON delta_log(segment_id);
CREATE INDEX IF NOT EXISTS idx_memberships_segment_id ON segment_memberships(segment_id);