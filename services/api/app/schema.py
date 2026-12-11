"""Numbered SQLite baseline schema used by repository migrations."""

SCHEMA_SQL = """
                BEGIN IMMEDIATE;
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS portfolios (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    source_label TEXT NOT NULL,
                    snapshot_date TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    is_demo INTEGER NOT NULL DEFAULT 0,
                    current_revision_number INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS holdings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    symbol TEXT NOT NULL,
                    name TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    price REAL,
                    market_value REAL NOT NULL,
                    cost_basis REAL,
                    security_type TEXT NOT NULL,
                    source_security_type TEXT,
                    price_as_of TEXT,
                    supported INTEGER NOT NULL,
                    exclusion_reason TEXT
                );
                CREATE TABLE IF NOT EXISTS history_periods (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    period_end TEXT NOT NULL,
                    beginning_value REAL NOT NULL,
                    ending_value REAL NOT NULL,
                    contributions REAL NOT NULL,
                    withdrawals REAL NOT NULL,
                    fees REAL NOT NULL,
                    benchmark_return REAL
                );
                CREATE TABLE IF NOT EXISTS validation_issues (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    code TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    message TEXT NOT NULL,
                    field TEXT,
                    row_number INTEGER
                );
                CREATE TABLE IF NOT EXISTS daily_return_series (
                    portfolio_id TEXT PRIMARY KEY REFERENCES portfolios(id) ON DELETE CASCADE,
                    evidence_status TEXT NOT NULL,
                    methodology TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    observations INTEGER NOT NULL,
                    return_observations INTEGER NOT NULL,
                    external_flow_dates INTEGER NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    annualized_volatility REAL,
                    max_drawdown REAL
                );
                CREATE TABLE IF NOT EXISTS daily_return_points (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    valuation_date TEXT NOT NULL,
                    account_value TEXT NOT NULL,
                    external_flow TEXT NOT NULL,
                    daily_return REAL,
                    cumulative_return REAL NOT NULL,
                    evidence_status TEXT NOT NULL,
                    UNIQUE(portfolio_id, valuation_date)
                );
                CREATE INDEX IF NOT EXISTS holdings_portfolio_idx ON holdings(portfolio_id);
                CREATE INDEX IF NOT EXISTS history_portfolio_idx ON history_periods(portfolio_id);
                CREATE INDEX IF NOT EXISTS daily_return_points_portfolio_idx
                    ON daily_return_points(portfolio_id, valuation_date);
                CREATE TABLE IF NOT EXISTS portfolio_revisions (
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    revision_number INTEGER NOT NULL CHECK(revision_number >= 1),
                    snapshot_date TEXT NOT NULL,
                    accepted_at TEXT NOT NULL,
                    dashboard_json TEXT NOT NULL,
                    PRIMARY KEY(portfolio_id, revision_number)
                );
                CREATE TABLE IF NOT EXISTS portfolio_cash_flow_resolutions (
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    candidate_fingerprint TEXT NOT NULL,
                    resolution TEXT NOT NULL CHECK(
                        resolution IN ('deposit', 'withdrawal', 'non_external')
                    ),
                    reviewed_at TEXT NOT NULL,
                    PRIMARY KEY(portfolio_id, candidate_fingerprint)
                );
                CREATE TABLE IF NOT EXISTS benchmark_prices (
                    symbol TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    price_date TEXT NOT NULL,
                    adjusted_close REAL NOT NULL CHECK(adjusted_close > 0),
                    fetched_at TEXT NOT NULL,
                    PRIMARY KEY(symbol, provider, price_date)
                );
                CREATE INDEX IF NOT EXISTS benchmark_prices_range_idx
                    ON benchmark_prices(symbol, provider, price_date);
                CREATE INDEX IF NOT EXISTS benchmark_prices_fetched_idx
                    ON benchmark_prices(fetched_at);
                CREATE TABLE IF NOT EXISTS factor_market_prices (
                    symbol TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    price_date TEXT NOT NULL,
                    close REAL NOT NULL CHECK(close > 0),
                    adjusted_close REAL NOT NULL CHECK(adjusted_close > 0),
                    volume REAL NOT NULL CHECK(volume >= 0),
                    dividend_cash REAL NOT NULL CHECK(dividend_cash >= 0),
                    split_factor REAL NOT NULL CHECK(split_factor > 0),
                    fetched_at TEXT NOT NULL,
                    PRIMARY KEY(symbol, provider, price_date)
                );
                CREATE INDEX IF NOT EXISTS factor_market_prices_range_idx
                    ON factor_market_prices(symbol, provider, price_date);
                CREATE TABLE IF NOT EXISTS provider_quota_windows (
                    provider TEXT PRIMARY KEY,
                    hourly_window_start TEXT NOT NULL,
                    hourly_requests INTEGER NOT NULL CHECK(hourly_requests >= 0),
                    daily_window_start TEXT NOT NULL,
                    daily_requests INTEGER NOT NULL CHECK(daily_requests >= 0),
                    blocked_until TEXT,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS demo_history_windows (
                    portfolio_id TEXT PRIMARY KEY REFERENCES portfolios(id) ON DELETE CASCADE,
                    requested_start_date TEXT NOT NULL,
                    requested_end_date TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS frontier_candidates (
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    symbol TEXT NOT NULL,
                    added_at TEXT NOT NULL,
                    PRIMARY KEY(portfolio_id, symbol)
                );
                CREATE TABLE IF NOT EXISTS security_prices (
                    symbol TEXT NOT NULL,
                    provider_symbol TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    price_date TEXT NOT NULL,
                    adjusted_close REAL NOT NULL CHECK(adjusted_close > 0),
                    fetched_at TEXT NOT NULL,
                    PRIMARY KEY(symbol, provider, price_date)
                );
                CREATE INDEX IF NOT EXISTS security_prices_range_idx
                    ON security_prices(symbol, provider, price_date);
                CREATE INDEX IF NOT EXISTS security_prices_fetched_idx
                    ON security_prices(fetched_at);
                CREATE TABLE IF NOT EXISTS security_price_syncs (
                    symbol TEXT NOT NULL,
                    provider_symbol TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    requested_start TEXT NOT NULL,
                    requested_end TEXT NOT NULL,
                    status TEXT NOT NULL,
                    issue_code TEXT,
                    fetched_at TEXT NOT NULL,
                    PRIMARY KEY(symbol, provider)
                );
                CREATE TABLE IF NOT EXISTS security_history_jobs (
                    id TEXT PRIMARY KEY,
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    status TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    input_fingerprint TEXT NOT NULL,
                    requested_start TEXT NOT NULL,
                    requested_end TEXT NOT NULL,
                    requested_at TEXT NOT NULL,
                    started_at TEXT,
                    completed_at TEXT,
                    progress_json TEXT NOT NULL DEFAULT '{}',
                    issue_code TEXT,
                    issue_detail TEXT,
                    next_retry_at TEXT,
                    lease_expires_at TEXT,
                    worker_token TEXT
                );
                CREATE INDEX IF NOT EXISTS security_history_jobs_portfolio_idx
                    ON security_history_jobs(portfolio_id, requested_at DESC);
                CREATE UNIQUE INDEX IF NOT EXISTS security_history_jobs_active_idx
                    ON security_history_jobs(portfolio_id)
                    WHERE status IN ('queued', 'running', 'paused');
                CREATE TABLE IF NOT EXISTS factor_compilations (
                    id TEXT PRIMARY KEY,
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    status TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    model_id TEXT NOT NULL,
                    formula_version TEXT NOT NULL,
                    snapshot_fingerprint TEXT NOT NULL,
                    requested_at TEXT NOT NULL,
                    started_at TEXT,
                    completed_at TEXT,
                    progress_json TEXT NOT NULL,
                    issues_json TEXT NOT NULL,
                    analysis_ready INTEGER NOT NULL DEFAULT 0,
                    rebalance_ready INTEGER NOT NULL DEFAULT 0,
                    previous_model_preserved INTEGER NOT NULL DEFAULT 0,
                    next_retry_at TEXT,
                    lease_expires_at TEXT,
                    worker_token TEXT
                );
                CREATE INDEX IF NOT EXISTS factor_compilations_portfolio_idx
                    ON factor_compilations(portfolio_id, requested_at DESC);
                CREATE UNIQUE INDEX IF NOT EXISTS factor_compilations_active_idx
                    ON factor_compilations(portfolio_id)
                    WHERE status IN ('queued', 'running', 'paused');
                CREATE TABLE IF NOT EXISTS factor_models (
                    portfolio_id TEXT PRIMARY KEY REFERENCES portfolios(id) ON DELETE CASCADE,
                    model_id TEXT NOT NULL,
                    source_label TEXT NOT NULL,
                    as_of_date TEXT NOT NULL,
                    benchmark TEXT NOT NULL,
                    centering TEXT NOT NULL,
                    origin TEXT NOT NULL DEFAULT 'manual_upload',
                    compilation_id TEXT,
                    formula_version TEXT,
                    generated_at TEXT,
                    provider TEXT,
                    schema_version INTEGER NOT NULL DEFAULT 1,
                    source_manifest_json TEXT NOT NULL DEFAULT '[]'
                );
                CREATE TABLE IF NOT EXISTS factor_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    symbol TEXT NOT NULL,
                    name TEXT NOT NULL,
                    profile_kind TEXT NOT NULL,
                    instrument_kind TEXT NOT NULL DEFAULT 'unknown',
                    sector TEXT NOT NULL,
                    theme TEXT NOT NULL,
                    country TEXT NOT NULL,
                    exposures_json TEXT NOT NULL,
                    factor_estimates_json TEXT NOT NULL DEFAULT '[]',
                    UNIQUE(portfolio_id, symbol)
                );
                CREATE INDEX IF NOT EXISTS factor_profiles_portfolio_idx
                    ON factor_profiles(portfolio_id, profile_kind);
                CREATE TABLE IF NOT EXISTS passive_replica_compilations (
                    id TEXT PRIMARY KEY,
                    portfolio_id TEXT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
                    status TEXT NOT NULL,
                    stage TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    catalog_version TEXT NOT NULL,
                    input_fingerprint TEXT NOT NULL,
                    requested_at TEXT NOT NULL,
                    started_at TEXT,
                    completed_at TEXT,
                    issue_json TEXT,
                    progress_json TEXT NOT NULL DEFAULT '{}',
                    next_retry_at TEXT,
                    prior_result_preserved INTEGER NOT NULL DEFAULT 0,
                    lease_expires_at TEXT,
                    worker_token TEXT
                );
                CREATE INDEX IF NOT EXISTS passive_replica_compilations_portfolio_idx
                    ON passive_replica_compilations(portfolio_id, requested_at DESC);
                CREATE UNIQUE INDEX IF NOT EXISTS passive_replica_compilations_active_idx
                    ON passive_replica_compilations(portfolio_id)
                    WHERE status IN ('queued', 'running', 'paused');
                CREATE TABLE IF NOT EXISTS passive_replicas (
                    portfolio_id TEXT PRIMARY KEY REFERENCES portfolios(id) ON DELETE CASCADE,
                    compilation_id TEXT NOT NULL
                        REFERENCES passive_replica_compilations(id) ON DELETE CASCADE,
                    payload_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
"""
