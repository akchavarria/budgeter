-- Budget Tracker Schema
-- All timestamps stored as ISO 8601 text (YYYY-MM-DD or YYYY-MM-DD HH:MM:SS)
-- Monetary amounts stored as INTEGER cents to avoid floating-point issues

PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

-- Key/value app configuration
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Income sources: "My Salary", "Partner's Salary", etc.
CREATE TABLE IF NOT EXISTS income_source (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    owner TEXT NOT NULL CHECK (owner IN ('me', 'partner')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Actual income per source per pay date
CREATE TABLE IF NOT EXISTS income_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL REFERENCES income_source(id),
    month TEXT NOT NULL,  -- YYYY-MM (derived from pay_date for grouping)
    pay_date TEXT,  -- YYYY-MM-DD (specific pay date)
    gross_amount INTEGER NOT NULL,  -- cents
    net_amount INTEGER,  -- cents, nullable
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(source_id, pay_date)
);

-- 12-month forward projections per source
CREATE TABLE IF NOT EXISTS income_projection (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL REFERENCES income_source(id),
    month TEXT NOT NULL,  -- YYYY-MM
    gross_amount INTEGER NOT NULL,  -- cents
    net_amount INTEGER,  -- cents, nullable
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(source_id, month)
);

-- Major categories (top-level grouping)
CREATE TABLE IF NOT EXISTS category_major (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    sort_order INTEGER NOT NULL DEFAULT 0
);

-- Granular categories, each belongs to a major category
CREATE TABLE IF NOT EXISTS category (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    major_category_id INTEGER NOT NULL REFERENCES category_major(id),
    is_active INTEGER NOT NULL DEFAULT 1,
    UNIQUE(name, major_category_id)
);

-- Monthly budget period
CREATE TABLE IF NOT EXISTS budget_month (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    month TEXT NOT NULL UNIQUE,  -- YYYY-MM
    my_income INTEGER NOT NULL DEFAULT 0,  -- cents, total for me this month
    partner_income INTEGER NOT NULL DEFAULT 0,  -- cents, total for partner
    partner_contribution INTEGER NOT NULL DEFAULT 0,  -- cents, calculated share
    total_budget INTEGER NOT NULL DEFAULT 0,  -- cents
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'active', 'closed')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Weekly periods within a month
CREATE TABLE IF NOT EXISTS budget_week (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    month_id INTEGER NOT NULL REFERENCES budget_month(id),
    week_number INTEGER NOT NULL,  -- 1-based within the month
    start_date TEXT NOT NULL,  -- YYYY-MM-DD
    end_date TEXT NOT NULL,  -- YYYY-MM-DD
    num_days INTEGER NOT NULL,
    budget_amount INTEGER NOT NULL DEFAULT 0,  -- cents, proportional to days
    actual_amount INTEGER NOT NULL DEFAULT 0,  -- cents, sum of transactions
    surplus_deficit INTEGER NOT NULL DEFAULT 0,  -- cents, budget - actual
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    closed_at TEXT,
    UNIQUE(month_id, week_number)
);

-- Recurring bill templates
CREATE TABLE IF NOT EXISTS bill_schedule (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    amount INTEGER NOT NULL,  -- cents
    cadence TEXT NOT NULL CHECK (cadence IN ('monthly', 'weekly', 'annual')),
    day_of_month INTEGER,  -- legacy, use anchor_date instead
    day_of_week INTEGER,  -- legacy, use anchor_date instead
    every_n INTEGER NOT NULL DEFAULT 1,  -- every N periods (e.g. every_n=3 for quarterly)
    anchor_date TEXT,  -- YYYY-MM-DD reference date for scheduling
    pct_increase REAL,  -- expected annual % increase (optional)
    category_id INTEGER REFERENCES category(id),
    budget_owner TEXT NOT NULL DEFAULT 'joint' CHECK (budget_owner IN ('joint', 'personal', 'partner')),
    is_active INTEGER NOT NULL DEFAULT 1,
    description_pattern TEXT,  -- pattern to match in bank descriptions
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Generated expected bills for a specific month
CREATE TABLE IF NOT EXISTS expected_bill (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    schedule_id INTEGER NOT NULL REFERENCES bill_schedule(id),
    month_id INTEGER NOT NULL REFERENCES budget_month(id),
    week_id INTEGER REFERENCES budget_week(id),
    expected_date TEXT NOT NULL,  -- YYYY-MM-DD
    expected_amount INTEGER NOT NULL,  -- cents
    actual_amount INTEGER,  -- cents, filled when matched
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'matched', 'skipped', 'overdue')),
    matched_transaction_id INTEGER REFERENCES "transaction"(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- All financial transactions
CREATE TABLE IF NOT EXISTS "transaction" (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,  -- YYYY-MM-DD
    description TEXT NOT NULL,
    amount INTEGER NOT NULL,  -- cents (positive = expense, negative = income/refund)
    category_id INTEGER REFERENCES category(id),
    week_id INTEGER REFERENCES budget_week(id),
    month_id INTEGER REFERENCES budget_month(id),
    budget_owner TEXT NOT NULL DEFAULT 'joint' CHECK (budget_owner IN ('joint', 'personal', 'partner')),
    expected_bill_id INTEGER REFERENCES expected_bill(id),
    source TEXT DEFAULT 'manual' CHECK (source IN ('manual', 'csv_import')),
    csv_import_id INTEGER REFERENCES csv_import(id),
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Savings buckets
CREATE TABLE IF NOT EXISTS savings_bucket (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    target_amount INTEGER,  -- cents, nullable (no target = ongoing)
    planned_monthly INTEGER NOT NULL DEFAULT 0,  -- cents per month
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Savings deposits/withdrawals per bucket per month
CREATE TABLE IF NOT EXISTS savings_entry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bucket_id INTEGER NOT NULL REFERENCES savings_bucket(id),
    month_id INTEGER NOT NULL REFERENCES budget_month(id),
    planned_amount INTEGER NOT NULL DEFAULT 0,  -- cents
    actual_amount INTEGER NOT NULL DEFAULT 0,  -- cents
    notes TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE(bucket_id, month_id)
);

-- CSV import history
CREATE TABLE IF NOT EXISTS csv_import (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename TEXT NOT NULL,
    account_label TEXT,  -- user-assigned label for this account/card
    imported_at TEXT NOT NULL DEFAULT (datetime('now')),
    row_count INTEGER NOT NULL DEFAULT 0,
    matched_count INTEGER NOT NULL DEFAULT 0,
    categorized_count INTEGER NOT NULL DEFAULT 0
);

-- Remembered column mappings per account label
CREATE TABLE IF NOT EXISTS csv_column_map (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_label TEXT NOT NULL UNIQUE,
    date_column TEXT NOT NULL,
    description_column TEXT NOT NULL,
    amount_column TEXT NOT NULL,
    date_format TEXT NOT NULL DEFAULT '%Y-%m-%d',
    amount_negate INTEGER NOT NULL DEFAULT 0,  -- 1 if bank uses negative for debits
    skip_header_rows INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Auto-categorization rules
CREATE TABLE IF NOT EXISTS category_rule (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern TEXT NOT NULL,  -- substring or regex to match against description
    category_id INTEGER NOT NULL REFERENCES category(id),
    is_regex INTEGER NOT NULL DEFAULT 0,
    priority INTEGER NOT NULL DEFAULT 0,  -- higher = checked first
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Budget line items for the budget builder
CREATE TABLE IF NOT EXISTS budget_line_item (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    daily_rate INTEGER NOT NULL DEFAULT 0,  -- cents per day
    category_id INTEGER REFERENCES category(id),
    budget_owner TEXT NOT NULL DEFAULT 'joint' CHECK (budget_owner IN ('joint', 'personal', 'partner')),
    is_active INTEGER NOT NULL DEFAULT 1,
    sort_order INTEGER NOT NULL DEFAULT 0
);

-- Migration tracking
CREATE TABLE IF NOT EXISTS schema_migration (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    applied_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_transaction_date ON "transaction"(date);
CREATE INDEX IF NOT EXISTS idx_transaction_week ON "transaction"(week_id);
CREATE INDEX IF NOT EXISTS idx_transaction_month ON "transaction"(month_id);
CREATE INDEX IF NOT EXISTS idx_transaction_category ON "transaction"(category_id);
CREATE INDEX IF NOT EXISTS idx_transaction_owner ON "transaction"(budget_owner);
CREATE INDEX IF NOT EXISTS idx_expected_bill_month ON expected_bill(month_id);
CREATE INDEX IF NOT EXISTS idx_expected_bill_status ON expected_bill(status);
CREATE INDEX IF NOT EXISTS idx_budget_week_month ON budget_week(month_id);
CREATE INDEX IF NOT EXISTS idx_income_history_source ON income_history(source_id);
CREATE INDEX IF NOT EXISTS idx_category_major ON category(major_category_id);
CREATE INDEX IF NOT EXISTS idx_category_rule_pattern ON category_rule(pattern);
