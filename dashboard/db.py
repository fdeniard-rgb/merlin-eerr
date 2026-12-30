"""
Merlin Data Quality — SQLite data model
DB path: datos/merlin.db
"""
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / 'datos' / 'merlin.db'

SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

-- ── Master tables ──────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS countries (
    id       INTEGER PRIMARY KEY,
    code     TEXT    UNIQUE NOT NULL,   -- 'AR', 'MX', 'US'
    name     TEXT    NOT NULL,
    currency TEXT    NOT NULL           -- 'ARS', 'MXN', 'USD'
);

CREATE TABLE IF NOT EXISTS account_sections (
    id           INTEGER PRIMARY KEY,
    country_id   INTEGER NOT NULL REFERENCES countries(id),
    section_code TEXT    NOT NULL,      -- '00_1','00_2','01'...'07','p01'...'p05','e01','e02'
    name_es      TEXT    NOT NULL,
    name_en      TEXT    NOT NULL,
    acct_type    TEXT    NOT NULL CHECK(acct_type IN ('income','expense')),
    sort_order   INTEGER NOT NULL DEFAULT 0,
    UNIQUE(country_id, section_code)
);

CREATE TABLE IF NOT EXISTS accounts (
    id         INTEGER PRIMARY KEY,
    country_id INTEGER NOT NULL REFERENCES countries(id),
    section_id INTEGER NOT NULL REFERENCES account_sections(id),
    code       TEXT    NOT NULL,        -- e.g. '4.1.1/01/01', '4-1-01-00-0000', 'Consulting Income'
    name_es    TEXT    NOT NULL,
    UNIQUE(country_id, code)
);

-- ── Financial data ─────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS pl_monthly (
    id           INTEGER PRIMARY KEY,
    account_id   INTEGER NOT NULL REFERENCES accounts(id),
    year         INTEGER NOT NULL,
    month        INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    amount_local REAL    NOT NULL,      -- ARS / MXN / USD según país
    amount_usd   REAL,
    source_file  TEXT,
    loaded_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    UNIQUE(account_id, year, month)
);

CREATE TABLE IF NOT EXISTS pl_budget (
    id           INTEGER PRIMARY KEY,
    country_id   INTEGER NOT NULL REFERENCES countries(id),
    account_code TEXT    NOT NULL,
    year         INTEGER NOT NULL,
    month        INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    amount_usd   REAL    NOT NULL,
    loaded_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    updated_by   TEXT,
    updated_at   TEXT,
    UNIQUE(country_id, account_code, year, month)
);

-- ── Budget versioning ──────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS budget_versions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    country_id     INTEGER NOT NULL REFERENCES countries(id),
    year           INTEGER NOT NULL,
    version_num    INTEGER NOT NULL,
    label          TEXT    NOT NULL DEFAULT 'Versión 1',
    month_from     INTEGER NOT NULL DEFAULT 1,
    month_to       INTEGER NOT NULL DEFAULT 12,
    effective_date TEXT,
    owner          TEXT    NOT NULL DEFAULT '',
    notes          TEXT    NOT NULL DEFAULT '',
    status         TEXT    NOT NULL DEFAULT 'cargado'
                           CHECK(status IN ('cargado','revisado','aprobado','publicado')),
    reviewed_at    TEXT,
    reviewed_by    TEXT,
    approved_at    TEXT,
    approved_by    TEXT,
    published_at   TEXT,
    published_by   TEXT,
    created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    created_by     TEXT,
    UNIQUE(country_id, year, version_num)
);

CREATE TABLE IF NOT EXISTS pl_budget_history (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    version_id   INTEGER NOT NULL REFERENCES budget_versions(id) ON DELETE CASCADE,
    country_id   INTEGER NOT NULL REFERENCES countries(id),
    account_code TEXT    NOT NULL,
    year         INTEGER NOT NULL,
    month        INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    amount_usd   REAL    NOT NULL DEFAULT 0,
    UNIQUE(version_id, country_id, account_code, year, month)
);

CREATE TABLE IF NOT EXISTS macro_assumptions (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    country_code  TEXT    NOT NULL,
    year          INTEGER NOT NULL,
    month         INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    inflation_pct REAL    NOT NULL DEFAULT 0,
    tc_ars_usd    REAL    NOT NULL DEFAULT 0,
    notes         TEXT,
    updated_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    UNIQUE(country_code, year, month)
);

CREATE INDEX IF NOT EXISTS idx_ppto_hist_ver ON pl_budget_history(version_id, country_id, year);

-- ── Macro data ─────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS exchange_rates (
    id            INTEGER PRIMARY KEY,
    currency_from TEXT    NOT NULL,
    currency_to   TEXT    NOT NULL DEFAULT 'USD',
    year          INTEGER NOT NULL,
    month         INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    rate          REAL    NOT NULL,
    source        TEXT,
    loaded_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    updated_by    TEXT,
    updated_at    TEXT,
    UNIQUE(currency_from, currency_to, year, month)
);

CREATE TABLE IF NOT EXISTS exchange_rates_daily (
    id            INTEGER PRIMARY KEY,
    fecha         TEXT    NOT NULL,
    currency_from TEXT    NOT NULL DEFAULT 'ARS',
    currency_to   TEXT    NOT NULL DEFAULT 'USD',
    rate_compra   REAL,
    rate_venta    REAL    NOT NULL,
    source        TEXT    NOT NULL DEFAULT 'BNA',
    loaded_at     TEXT,
    UNIQUE(fecha, currency_from, currency_to)
);

CREATE TABLE IF NOT EXISTS ipc_monthly (
    id         INTEGER PRIMARY KEY,
    year       INTEGER NOT NULL,
    month      INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    rate_pct   REAL,
    source     TEXT    NOT NULL DEFAULT 'INDEC',
    loaded_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    updated_by TEXT,
    updated_at TEXT,
    UNIQUE(year, month)
);

-- ── Transaction detail ─────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS transactions (
    id           INTEGER PRIMARY KEY,
    country_id   INTEGER NOT NULL REFERENCES countries(id),
    account_code TEXT    NOT NULL,
    year         INTEGER NOT NULL,
    month        INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    txn_date     TEXT,
    ref          TEXT,
    description  TEXT,
    amount_local REAL    NOT NULL,
    source_file  TEXT,
    loaded_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

CREATE INDEX IF NOT EXISTS idx_txn_account ON transactions(country_id, account_code, year, month);

CREATE TABLE IF NOT EXISTS salary_details (
    id            INTEGER PRIMARY KEY,
    account_code  TEXT    NOT NULL,
    year          INTEGER NOT NULL,
    month         INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    employee_name TEXT    NOT NULL,
    amount_bruto  REAL    NOT NULL DEFAULT 0,
    amount_no_rem REAL    NOT NULL DEFAULT 0,
    amount_sac    REAL    NOT NULL DEFAULT 0,
    amount_vac    REAL    NOT NULL DEFAULT 0,
    amount_total  REAL    NOT NULL,
    loaded_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    UNIQUE(account_code, year, month, employee_name)
);

-- ── Salary areas ──────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS salary_areas (
    code         TEXT NOT NULL,
    name         TEXT NOT NULL,
    color        TEXT NOT NULL DEFAULT '#64748b',
    country_code TEXT NOT NULL DEFAULT 'AR',
    PRIMARY KEY (code, country_code)
);

-- ── Org divisions ────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS org_divisions (
    code           TEXT NOT NULL,
    country_code   TEXT NOT NULL DEFAULT 'AR',
    name           TEXT NOT NULL,
    subtitle       TEXT,
    color_class    TEXT NOT NULL DEFAULT 'op',
    director_emp   TEXT,
    director_title TEXT,
    sort_order     INTEGER NOT NULL DEFAULT 0,
    is_active      INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (code, country_code)
);

-- ── Org roles ─────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS org_roles (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    description TEXT,
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

-- ── Células de trabajo ───────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS org_celulas (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    code         TEXT NOT NULL,
    country_code TEXT NOT NULL DEFAULT 'AR',
    name         TEXT NOT NULL,
    description  TEXT,
    purpose      TEXT,
    created_date TEXT,
    end_date     TEXT,
    is_active    INTEGER NOT NULL DEFAULT 1,
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    UNIQUE(code, country_code)
);

CREATE TABLE IF NOT EXISTS org_celula_members (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    celula_id    INTEGER NOT NULL REFERENCES org_celulas(id) ON DELETE CASCADE,
    employee_name TEXT NOT NULL,
    role_in_celula TEXT,
    joined_date  TEXT,
    UNIQUE(celula_id, employee_name)
);

-- ── Salary employees (status) ────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS salary_employees (
    employee_name TEXT NOT NULL,
    country_code  TEXT NOT NULL DEFAULT 'AR',
    is_active     INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (employee_name, country_code)
);

-- ── Audit log ─────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    user_email  TEXT    NOT NULL,
    user_role   TEXT,
    action      TEXT    NOT NULL,
    table_name  TEXT,
    record_key  TEXT,
    field       TEXT,
    old_val     TEXT,
    new_val     TEXT,
    details     TEXT
);

CREATE INDEX IF NOT EXISTS idx_audit_ts    ON audit_log(ts DESC);
CREATE INDEX IF NOT EXISTS idx_audit_user  ON audit_log(user_email);
CREATE INDEX IF NOT EXISTS idx_audit_table ON audit_log(table_name);

-- ── Data loads ─────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS data_loads (
    id            INTEGER PRIMARY KEY,
    source_file   TEXT    NOT NULL,
    file_hash     TEXT,
    country_code  TEXT,
    data_type     TEXT    NOT NULL,   -- 'pl_actuals','budget','exchange_rates','ipc','transactions','salaries'
    year          INTEGER,
    month         INTEGER,
    records_count INTEGER,
    status        TEXT    NOT NULL CHECK(status IN ('success','error','partial')),
    error_msg     TEXT,
    loaded_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

-- ── File integrity ────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS file_integrity (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    filepath         TEXT    NOT NULL UNIQUE,
    filename         TEXT    NOT NULL,
    file_type        TEXT    NOT NULL DEFAULT 'other',
    sha256_hash      TEXT    NOT NULL,
    file_size        INTEGER NOT NULL DEFAULT 0,
    registered_at    TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    last_verified_at TEXT,
    verified_ok      INTEGER,
    encrypted        INTEGER NOT NULL DEFAULT 0
);

-- ── Accounting Auditor Agent runs & checks ───────────────────────────────────

CREATE TABLE IF NOT EXISTS audit_runs (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    trigger_source         TEXT    NOT NULL,  -- 'upload_bp','upload_mayores','upload_salary','manual'
    country_code           TEXT    NOT NULL DEFAULT 'AR',
    year                   INTEGER,
    month                  INTEGER,
    filename               TEXT    NOT NULL DEFAULT '',
    file_hash              TEXT,
    overall_status         TEXT    NOT NULL CHECK(overall_status IN ('OK','WARN','ERROR')),
    total_checks           INTEGER NOT NULL DEFAULT 0,
    ok_count               INTEGER NOT NULL DEFAULT 0,
    warn_count             INTEGER NOT NULL DEFAULT 0,
    error_count            INTEGER NOT NULL DEFAULT 0,
    missing_count          INTEGER NOT NULL DEFAULT 0,
    requires_manual_review INTEGER NOT NULL DEFAULT 0,
    summary_text           TEXT    NOT NULL DEFAULT '',
    triggered_by           TEXT    NOT NULL DEFAULT 'system',
    created_at             TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

CREATE INDEX IF NOT EXISTS idx_audit_runs_period ON audit_runs(country_code, year, month);
CREATE INDEX IF NOT EXISTS idx_audit_runs_status ON audit_runs(overall_status, created_at DESC);

CREATE TABLE IF NOT EXISTS audit_checks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id       INTEGER NOT NULL REFERENCES audit_runs(id) ON DELETE CASCADE,
    period       TEXT    NOT NULL,
    check_type   TEXT    NOT NULL,
    status       TEXT    NOT NULL CHECK(status IN ('OK','WARN','ERROR','MISSING')),
    source_value REAL,
    db_value     REAL,
    diff_pct     REAL,
    detail       TEXT    NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_audit_checks_run ON audit_checks(run_id);

-- ── USA License Sales (manual monthly income entry) ─────────────────────────

CREATE TABLE IF NOT EXISTS us_license_sales (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    year           INTEGER NOT NULL,
    month          INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    client         TEXT    NOT NULL DEFAULT '',
    description    TEXT    NOT NULL DEFAULT '',
    amount_usd     REAL    NOT NULL DEFAULT 0,
    invoice_number TEXT    NOT NULL DEFAULT '',
    created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    updated_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
CREATE INDEX IF NOT EXISTS idx_us_sales_period ON us_license_sales(year, month);

-- ── Mexico License Sales ─────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS mx_license_sales (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    year           INTEGER NOT NULL,
    month          INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    invoice_date   TEXT    NOT NULL DEFAULT '',
    client         TEXT    NOT NULL DEFAULT '',
    rfc_receptor   TEXT    NOT NULL DEFAULT '',
    description    TEXT    NOT NULL DEFAULT '',
    amount_mxn     REAL    NOT NULL DEFAULT 0,
    tc_mxn_usd     REAL    NOT NULL DEFAULT 0,
    amount_usd     REAL    NOT NULL DEFAULT 0,
    invoice_number TEXT    NOT NULL DEFAULT '',
    folio_fiscal   TEXT    NOT NULL DEFAULT '',
    created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    updated_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
CREATE INDEX IF NOT EXISTS idx_mx_sales_period ON mx_license_sales(year, month);

-- ── Merlin Industries ────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS merlin_industries (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    code       TEXT    NOT NULL UNIQUE,
    name_es    TEXT    NOT NULL,
    name_en    TEXT    NOT NULL DEFAULT '',
    color      TEXT    NOT NULL DEFAULT '#94a3b8',
    is_active  INTEGER NOT NULL DEFAULT 1,
    created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

-- ── Merlin Product Sales ─────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS merlin_clients (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL,
    country_code TEXT NOT NULL DEFAULT '',
    industry     TEXT NOT NULL DEFAULT 'other',
    segment      TEXT NOT NULL DEFAULT '',
    is_active    INTEGER NOT NULL DEFAULT 1,
    notes        TEXT NOT NULL DEFAULT '',
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

CREATE TABLE IF NOT EXISTS merlin_sales (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    year           INTEGER NOT NULL,
    month          INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    invoice_date   TEXT NOT NULL DEFAULT '',
    entity         TEXT NOT NULL DEFAULT 'US',
    client_id      INTEGER NOT NULL REFERENCES merlin_clients(id),
    product_type   TEXT NOT NULL DEFAULT 'license_payg',
    description    TEXT NOT NULL DEFAULT '',
    currency       TEXT NOT NULL DEFAULT 'USD',
    amount_local   REAL NOT NULL DEFAULT 0,
    amount_usd     REAL NOT NULL DEFAULT 0,
    invoice_number TEXT NOT NULL DEFAULT '',
    is_recurring   INTEGER NOT NULL DEFAULT 1,
    created_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    updated_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
CREATE INDEX IF NOT EXISTS idx_merlin_sales_period ON merlin_sales(year, month);
CREATE INDEX IF NOT EXISTS idx_merlin_sales_client  ON merlin_sales(client_id);

-- ── Accrued revenue (Ventas devengadas) ───────────────────────────────────────
-- One row per (invoice × recognized_month).  A 12-month license → 12 rows.

CREATE TABLE IF NOT EXISTS merlin_devengo (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_number       TEXT    NOT NULL,
    invoice_date         TEXT    NOT NULL DEFAULT '',
    entity               TEXT    NOT NULL DEFAULT 'AR',
    client_id            INTEGER REFERENCES merlin_clients(id),
    client_name_raw      TEXT    NOT NULL DEFAULT '',
    description          TEXT    NOT NULL DEFAULT '',
    currency             TEXT    NOT NULL DEFAULT 'ARS',
    amount_invoice       REAL    NOT NULL DEFAULT 0,
    period_from          TEXT    NOT NULL DEFAULT '',
    period_to            TEXT    NOT NULL DEFAULT '',
    period_months        INTEGER NOT NULL DEFAULT 1,
    year                 INTEGER NOT NULL,
    month                INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    amount_monthly_local REAL    NOT NULL DEFAULT 0,
    amount_usd           REAL    NOT NULL DEFAULT 0,
    source_file          TEXT    NOT NULL DEFAULT '',
    created_at           TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    UNIQUE(invoice_number, year, month)
);
CREATE INDEX IF NOT EXISTS idx_devengo_period  ON merlin_devengo(year, month);
CREATE INDEX IF NOT EXISTS idx_devengo_client  ON merlin_devengo(client_id);

-- ── Consolidated P&L groups ───────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS cons_groups (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    cons_type   TEXT    NOT NULL DEFAULT 'income' CHECK(cons_type IN ('income','expense')),
    sort_order  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

-- ── Consolidation account mapping ────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS cons_account_map (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    cons_name   TEXT    NOT NULL,
    cons_type   TEXT    NOT NULL DEFAULT 'income' CHECK(cons_type IN ('income','expense')),
    cons_code   INTEGER,
    ar_code     TEXT,
    mx_code     TEXT,
    us_code     TEXT,
    is_interco  INTEGER NOT NULL DEFAULT 0,
    from_entity TEXT,
    to_entity   TEXT,
    sort_order  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

-- ── Users & Sessions ──────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    email       TEXT    NOT NULL UNIQUE,
    name        TEXT    NOT NULL DEFAULT '',
    picture     TEXT,
    google_sub  TEXT    UNIQUE,
    role        TEXT    NOT NULL DEFAULT 'user' CHECK(role IN ('superadmin','admin','user')),
    is_active   INTEGER NOT NULL DEFAULT 1,
    mfa_secret  TEXT,
    mfa_enabled INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    last_login  TEXT,
    created_by  TEXT
);

CREATE TABLE IF NOT EXISTS sessions (
    token       TEXT    PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    expires_at  TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);

CREATE TABLE IF NOT EXISTS role_permissions (
    id         INTEGER PRIMARY KEY,
    role       TEXT    NOT NULL CHECK(role IN ('user','admin')),
    resource   TEXT    NOT NULL,
    can_view   INTEGER NOT NULL DEFAULT 0,
    can_edit   INTEGER NOT NULL DEFAULT 0,
    updated_by TEXT,
    updated_at TEXT,
    UNIQUE(role, resource)
);

-- ── CCT Topes cache ──────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS cct_topes (
    cct_code TEXT PRIMARY KEY,
    tope     REAL NOT NULL,
    fuente   TEXT NOT NULL DEFAULT '',
    url      TEXT NOT NULL DEFAULT '',
    nota     TEXT NOT NULL DEFAULT '',
    saved_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    saved_by TEXT NOT NULL DEFAULT 'auto'
);

-- ── Views ──────────────────────────────────────────────────────────────────────

CREATE VIEW IF NOT EXISTS v_pl_monthly AS
SELECT
    c.code          AS country,
    c.currency      AS local_currency,
    s.section_code,
    s.name_es       AS section_es,
    s.name_en       AS section_en,
    s.acct_type,
    a.code          AS account_code,
    a.name_es       AS account_name,
    p.year,
    p.month,
    p.amount_local,
    p.amount_usd,
    p.source_file,
    p.loaded_at
FROM pl_monthly   p
JOIN accounts        a ON a.id = p.account_id
JOIN account_sections s ON s.id = a.section_id
JOIN countries        c ON c.id = a.country_id;

CREATE VIEW IF NOT EXISTS v_pl_summary AS
SELECT
    country, year, month, acct_type,
    SUM(amount_local) AS total_local,
    SUM(amount_usd)   AS total_usd
FROM v_pl_monthly
GROUP BY country, year, month, acct_type;

CREATE TABLE IF NOT EXISTS transform_rules (
    id           TEXT PRIMARY KEY,          -- e.g. 'rule-espba001'
    rule_json    TEXT NOT NULL,             -- full rule serialized as JSON
    sort_order   INTEGER NOT NULL DEFAULT 0,
    updated_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

CREATE TABLE IF NOT EXISTS app_config (
    key        TEXT PRIMARY KEY,
    value      TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
"""

# ── Section master data ────────────────────────────────────────────────────────
SECTIONS = {
    'AR': [
        ('00_1', 'Ingresos Operativos',         'Operating Revenue',       'income',   1),
        ('00_2', 'Otros Ingresos / Resultados',  'Other Income / Results',  'income',   2),
        ('01',   'Implementación',               'Implementation',          'expense',  3),
        ('02',   'I&D',                          'R&D',                     'expense',  4),
        ('03',   'Administración',               'Administration',          'expense',  5),
        ('04',   'Comercialización',             'Sales & Marketing',       'expense',  6),
        ('05',   'Financieros',                  'Financial',               'expense',  7),
        ('07',   'Impuestos',                    'Taxes',                   'expense',  8),
    ],
    'MX': [
        ('00_1', 'Ingresos Operativos',          'Operating Revenue',       'income',   1),
        ('00_2', 'Otros Ingresos / Resultados',  'Other Income / Results',  'income',   2),
        ('p01',  'Personal',                     'Payroll',                 'expense',  3),
        ('p02',  'Operación',                    'Operations',              'expense',  4),
        ('p03',  'Costo de Ventas',              'Cost of Sales',           'expense',  5),
        ('p05',  'Financieros',                  'Financial',               'expense',  6),
    ],
    'US': [
        ('00_1', 'Ingresos Operativos',          'Operating Revenue',       'income',   1),
        ('e01',  'Servicios Profesionales',      'Professional Services',   'expense',  2),
        ('e02',  'Gastos Operativos',            'Operating Expenses',      'expense',  3),
    ],
}

# ── Connection ─────────────────────────────────────────────────────────────────

def connect():
    """Return a WAL-mode connection with foreign keys enabled.
    isolation_level=None = SQLite autocommit; explicit con.commit() calls
    throughout server.py remain harmless no-ops. This prevents Python 3.12+
    implicit-transaction bugs where PRAGMA journal_mode=WAL starts an
    uncommitted DDL transaction that blocks concurrent writes."""
    con = sqlite3.connect(DB_PATH, timeout=30, isolation_level=None,
                          check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA journal_mode=WAL')
    con.execute('PRAGMA foreign_keys=ON')
    return con

def init_db():
    """Create schema and seed static master data. Idempotent."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = connect()
    con.executescript(SCHEMA)

    # Migrations: add columns that may not exist in older DB versions
    for _sql in [
        "ALTER TABLE merlin_sales ADD COLUMN period_from TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE merlin_sales ADD COLUMN period_to   TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE merlin_sales ADD COLUMN client_name TEXT NOT NULL DEFAULT ''",
    ]:
        try:
            con.execute(_sql)
            con.commit()
        except Exception:
            pass  # column already exists

    # Countries
    con.executemany(
        'INSERT OR IGNORE INTO countries(code,name,currency) VALUES(?,?,?)',
        [('AR','Argentina','ARS'), ('MX','México','MXN'), ('US','EEUU','USD')]
    )

    # Sections
    for country_code, secs in SECTIONS.items():
        cid = con.execute('SELECT id FROM countries WHERE code=?', (country_code,)).fetchone()[0]
        con.executemany(
            '''INSERT OR IGNORE INTO account_sections
               (country_id,section_code,name_es,name_en,acct_type,sort_order)
               VALUES(?,?,?,?,?,?)''',
            [(cid, sc, es, en, at, so) for sc, es, en, at, so in secs]
        )

    # Seed superadmin
    con.execute(
        "INSERT OR IGNORE INTO users(email,name,role) VALUES(?,?,?)",
        ('fdeniard@merlindataquality.com', 'Fernando Deniard', 'superadmin')
    )

    # Seed allowed viewer users
    for email, name in [
        ('slmazares@merlindataquality.com',  'Sabrina Lamazares'),
        ('sframarin@merlindataquality.com',  'Sabrina Framarin'),
        ('econcalves@merlindataquality.com', 'Elvis Goncalves'),
        ('pdisanti@merlindataquality.com',   'Pablo Di Santi'),
    ]:
        con.execute("INSERT OR IGNORE INTO users(email,name,role) VALUES(?,?,'user')", (email, name))

    # Seed default role permissions (INSERT OR IGNORE — won't overwrite customizations)
    defaults = [
        # resource,          user_view, user_edit, admin_view, admin_edit
        ('pl_ar',            1, 0,  1, 0),
        ('pl_mx',            1, 0,  1, 0),
        ('pl_us',            1, 0,  1, 0),
        ('pl_holding',       1, 0,  1, 0),
        ('budget_ar',        1, 0,  1, 1),
        ('budget_mx',        1, 0,  1, 1),
        ('budget_us',        1, 0,  1, 1),
        ('tc_ipc',           1, 0,  1, 1),
        ('cons_map',         1, 0,  1, 1),
        ('admin_db',         0, 0,  0, 0),
    ]
    for res, uv, ue, av, ae in defaults:
        con.execute('INSERT OR IGNORE INTO role_permissions(role,resource,can_view,can_edit) VALUES(?,?,?,?)',
                    ('user',  res, uv, ue))
        con.execute('INSERT OR IGNORE INTO role_permissions(role,resource,can_view,can_edit) VALUES(?,?,?,?)',
                    ('admin', res, av, ae))

    con.commit()

    # Safe column migrations for existing databases
    migrations = [
        ('users',            'mfa_secret',  'TEXT'),
        ('users',            'mfa_enabled', 'INTEGER NOT NULL DEFAULT 0'),
        ('pl_budget',        'updated_by',  'TEXT'),
        ('pl_budget',        'updated_at',  'TEXT'),
        ('exchange_rates',   'updated_by',  'TEXT'),
        ('exchange_rates',   'updated_at',  'TEXT'),
        ('ipc_monthly',      'updated_by',  'TEXT'),
        ('ipc_monthly',      'updated_at',  'TEXT'),
        ('role_permissions', 'updated_by',  'TEXT'),
        ('role_permissions', 'updated_at',  'TEXT'),
        ('cons_account_map', 'group_id',    'INTEGER'),
        ('salary_details',   'area',         'TEXT NOT NULL DEFAULT \'\''),
        ('salary_details',   'country_code', 'TEXT NOT NULL DEFAULT \'AR\''),
        ('salary_areas',     'parent_code',          'TEXT'),
        ('salary_areas',     'sort_order',           'INTEGER NOT NULL DEFAULT 0'),
        ('salary_areas',     'is_direction',         'INTEGER NOT NULL DEFAULT 0'),
        ('salary_details',   'amount_complemento',   'REAL NOT NULL DEFAULT 0'),
        ('salary_employees', 'proveedor_complemento','TEXT'),
        ('salary_employees', 'area',                "TEXT NOT NULL DEFAULT ''"),
        ('salary_areas',     'division_code',        'TEXT'),
        ('us_license_sales',  'invoice_number',       "TEXT NOT NULL DEFAULT ''"),
        ('budget_versions',   'effective_date',       'TEXT'),
        ('budget_versions',   'owner',                "TEXT NOT NULL DEFAULT ''"),
        ('budget_versions',   'status',               "TEXT NOT NULL DEFAULT 'cargado'"),
        ('budget_versions',   'reviewed_at',          'TEXT'),
        ('budget_versions',   'reviewed_by',          'TEXT'),
        ('budget_versions',   'approved_at',          'TEXT'),
        ('budget_versions',   'approved_by',          'TEXT'),
        ('budget_versions',   'published_at',         'TEXT'),
        ('budget_versions',   'published_by',         'TEXT'),
        ('salary_employees',  'role_code',            'TEXT'),
        ('org_divisions',     'is_active',            'INTEGER NOT NULL DEFAULT 1'),
        ('salary_employees',  'legajo',               'TEXT'),
        ('salary_areas',      'manager_emp',          'TEXT'),
        ('salary_employees',  'division_code',        'TEXT'),
        ('salary_areas',      'is_ceo_direct',        'INTEGER NOT NULL DEFAULT 0'),
        ('salary_employees',  'fecha_baja',            'TEXT'),
        ('salary_employees',  'fecha_ingreso',         'TEXT'),
        ('salary_employees',  'domicilio',             'TEXT'),
        ('salary_employees',  'cuil',                  'TEXT'),
        ('salary_employees',  'fecha_nacimiento',      'TEXT'),
        ('salary_employees',  'estado_civil',          'TEXT'),
        ('salary_details',    'concepts_json',         'TEXT'),
        ('salary_employees',  'account_code',          'TEXT'),
        ('merlin_sales',      'tc',                    'REAL'),
    ]
    for tbl, col, defn in migrations:
        try:
            con.execute(f'ALTER TABLE {tbl} ADD COLUMN {col} {defn}')
            con.commit()
        except Exception:
            pass  # column already exists

    # Seed default salary areas if table is empty
    if con.execute("SELECT COUNT(*) FROM salary_areas").fetchone()[0] == 0:
        defaults = [
            ('ADM', 'Administración', '#1d4ed8', 'AR'),
            ('COM', 'Comercial',      '#059669', 'AR'),
            ('DES', 'Desarrollo',     '#7c3aed', 'AR'),
            ('SOP', 'Soporte',        '#d97706', 'AR'),
        ]
        con.executemany(
            "INSERT OR IGNORE INTO salary_areas (code, name, color, country_code) VALUES (?,?,?,?)",
            defaults)
        con.commit()

    # Remove spurious Executive Direction division that duplicates CEO as subordinate
    con.execute("DELETE FROM org_divisions WHERE code='ED'")
    con.commit()

    # Seed org_divisions if empty
    if con.execute("SELECT COUNT(*) FROM org_divisions").fetchone()[0] == 0:
        con.executemany(
            "INSERT OR IGNORE INTO org_divisions"
            " (code,country_code,name,subtitle,color_class,director_emp,director_title,sort_order)"
            " VALUES (?,?,?,?,?,?,?,?)",
            [
                ('OPERACION', 'AR', 'Operación y Producto',   'Innovación de producto y procesos',   'op',   'DI SANTI, PEDRO MARCELO',    'CCIO', 1),
                ('TECNOLOGIA','AR', 'Producción y Tecnología','Innovación de tecnología',             'tech', 'GONCALVES DE ABREU, ELVIS',  'CTO',  2),
                ('NEGOCIO',   'AR', 'Negocio',                'Commercial & Marketing Direction',     'biz',  'LAMAZARES , SABRINA NOEMI',  'CSMO', 3),
            ])
        con.commit()

    # Seed merlin_industries if empty
    if con.execute("SELECT COUNT(*) FROM merlin_industries").fetchone()[0] == 0:
        con.executemany(
            "INSERT OR IGNORE INTO merlin_industries(code,name_es,name_en,color) VALUES(?,?,?,?)",
            [
                ('automotive', 'Automotriz',          'Automotive',   '#f97316'),
                ('banking',    'Banca',                'Banking',      '#3b82f6'),
                ('fintech',    'Fintech',              'Fintech',      '#8b5cf6'),
                ('health',     'Salud',                'Health',       '#10b981'),
                ('healthcare', 'Salud / Healthcare',   'Healthcare',   '#059669'),
                ('insurance',  'Seguros',              'Insurance',    '#06b6d4'),
                ('media',      'Medios',               'Media',        '#f59e0b'),
                ('other',      'Otros',                'Other',        '#94a3b8'),
                ('retail',     'Retail',               'Retail',       '#ec4899'),
                ('telecom',    'Telecomunicaciones',   'Telecom',      '#6366f1'),
                ('utilities',  'Utilities',            'Utilities',    '#84cc16'),
            ])
        con.commit()

    # Seed default roles if empty
    if con.execute("SELECT COUNT(*) FROM org_roles").fetchone()[0] == 0:
        con.executemany(
            "INSERT OR IGNORE INTO org_roles (code, name, description) VALUES (?,?,?)",
            [
                ('CEO',    'Chief Executive Officer',          'Dirección general de la organización'),
                ('CTO',    'Chief Technology Officer',         'Dirección tecnológica y de producto'),
                ('CSMO',   'Chief Sales & Marketing Officer',  'Dirección comercial y marketing'),
                ('CCIO',   'Chief Customer & Innovation Officer', 'Innovación de producto y procesos'),
                ('SR_DEV', 'Senior Developer',                 'Desarrollo de software senior'),
                ('DEV',    'Developer',                        'Desarrollo de software'),
                ('BA',     'Business Analyst',                 'Análisis de negocio y procesos'),
                ('PM',     'Project Manager',                  'Gestión de proyectos'),
                ('QA',     'Quality Analyst',                  'Testing y aseguramiento de calidad'),
                ('SALES',  'Sales Executive',                  'Ejecutivo de ventas'),
                ('CSUP',   'Customer Support',                 'Soporte al cliente'),
                ('ADM',    'Administrativo',                   'Soporte administrativo y back-office'),
                ('DBA',    'Data & BI Analyst',                'Análisis de datos e inteligencia de negocio'),
                ('INFRA',  'Infrastructure Engineer',          'Infraestructura y DevOps'),
            ])
        con.commit()

    # Assign division_code to salary_areas if not set
    div_area_map = {
        'OPERACION':  ['BA', 'SOP', 'PRO', 'TES', 'OPE', 'IT'],
        'TECNOLOGIA': ['DES', 'INF', 'BIG'],
        'NEGOCIO':    ['COM', 'ADM'],
    }
    for div, area_codes in div_area_map.items():
        for ac in area_codes:
            con.execute(
                "UPDATE salary_areas SET division_code=? WHERE code=? AND (division_code IS NULL OR division_code='')",
                (div, ac))
    con.commit()

    # Add name_en to accounts if missing
    try:
        con.execute('ALTER TABLE accounts ADD COLUMN name_en TEXT')
        con.commit()
    except Exception:
        pass

    # Populate English account names (idempotent — only updates NULLs)
    ACCT_EN = {
        # Argentina
        'Abonos y Suscripciones (Amazon) - I & D': 'Subscriptions (Amazon) - R&D',
        'Abonos y Suscripciones Implem':            'Subscriptions - Impl.',
        'Arrendamiento':                            'Rent',
        'BP- Acciones y participaciones':           'Securities & Equity Holdings',
        'Capacitaciones - I & D':                   'Training - R&D',
        'Cargas Sociales - Administración':         'Social Charges - Administration',
        'Cargas Sociales - Comercialización':       'Social Charges - Sales & Mktg',
        'Cargas Sociales Implem.':                  'Social Charges - Impl.',
        'Cargas sociales - I & D':                  'Social Charges - R&D',
        'Combustibe- Administración':               'Fuel - Administration',
        'Comisiones Bancarias':                     'Bank Commissions',
        'Diferencia de Cambio':                     'FX Gain/Loss',
        'Ganancia Sepyme':                          'SME Subsidy Income',
        'Ganancia por LEC':                         'LEC Income',
        'Gastos Contables':                         'Accounting Fees',
        'Gastos Financieros':                       'Financial Expenses',
        'Gastos Varios - Administración':           'Miscellaneous - Administration',
        'Gastos Varios - Comercialización':         'Miscellaneous - Sales & Mktg',
        'Gastos Varios Personal- Administración':   'HR Misc. Expenses - Administration',
        'Honorarios':                               'Professional Fees',
        'Honorarios - Administración':              'Professional Fees - Administration',
        'Honorarios - Comercialización':            'Professional Fees - Sales & Mktg',
        'Honorarios - I & D':                       'Professional Fees - R&D',
        'Honorarios Implem.':                       'Professional Fees - Impl.',
        'Impuesto a los Ingresos Brutos':           'Gross Revenue Tax',
        'Impuestos internos y varios':              'Miscellaneous Taxes',
        'Impuestos y tasas':                        'Taxes & Fees',
        'Ingresos por Consultoría':                 'Consulting Revenue',
        'Insumos Computación - Administración':     'IT Supplies - Administration',
        'Intereses y Gastos bancarios':             'Interest & Bank Charges',
        'Intereses y recargos impositivos':         'Interest & Tax Surcharges',
        'Librería y Papelería - Administración':    'Office Supplies - Administration',
        'Mantenimiento - Administración':           'Maintenance - Administration',
        'Mantenimiento Implem.':                    'Maintenance - Impl.',
        'Medina Prepaga- Administración':           'Health Insurance - Administration',
        'Otros Gastos':                             'Other Expenses',
        'Otros Productos':                          'Other Income',
        'Pago Autónomos':                           'Freelancer Payments',
        'Productos Financieros':                    'Financial Income',
        'Propaganda y Publicidad':                  'Advertising & Promotion',
        'Publicidad - Comercialización':            'Advertising - Sales & Mktg',
        'Refrigerios y Supermercado -Administración': 'Meals & Supplies - Administration',
        'Resultado Bonos':                          'Bond Returns',
        'Resultado por FCI':                        'Mutual Fund Returns',
        'Resultado por tenencia de acciones positivo': 'Equity Holding Gains',
        'Seguros - Administración':                 'Insurance - Administration',
        'Servicio Telefónico':                      'Phone Service',
        'Sistema de Gestión - Administración':      'ERP System - Administration',
        'Sueldos - Administración':                 'Salaries - Administration',
        'Sueldos - Comercialización':               'Salaries - Sales & Mktg',
        'Sueldos y Jornales - I & D':               'Salaries & Wages - R&D',
        'Sueldos y Jornales -Implem.':              'Salaries & Wages - Impl.',
        'Tasa IGJ':                                 'IGJ Registration Fee',
        'Telefonía Fija -Administración':           'Landline - Administration',
        'Telefonía Móvil- Administración':          'Mobile Phone - Administration',
        'Transporte':                               'Transportation',
        'Utilidad Venta Bienes de Uso':             'Fixed Asset Sale Gain',
        'Ventas Licencias Cloud':                   'Cloud License Sales',
        'Ventas de Licencia Merlin Cloud':          'Merlin Cloud License Sales',
        'Viáticos':                                 'Travel Expenses',
        'Viáticos - Administración':                'Travel Expenses - Administration',
        'Viáticos - Comercialización':              'Travel Expenses - Sales & Mktg',
        'Viáticos y Viajes':                        'Travel & Expenses',
        'Zoho y Avast -Implem.':                    'Zoho & Avast - Impl.',
        # Mexico
        'Asimilados a Salarios':                    'Assimilated Salaries',
        'Contratistas Externos':                    'External Contractors',
        'Costo de Ventas':                          'Cost of Sales',
        'Costo de ventas':                          'Cost of Sales',
        'Cuotas y Suscripciones':                   'Dues & Subscriptions',
        'Gasolina y Lubricantes':                   'Fuel & Lubricants',
        'Gastos México - Comercialización':         'Mexico Expenses - Sales & Mktg',
        'Honorarios Profesionales':                 'Professional Fees',
        'Honorarios Profesionales - I & D':         'Professional Fees - R&D',
        'Impuestos y Derechos':                     'Taxes & Duties',
    }
    for name_es, name_en in ACCT_EN.items():
        con.execute('UPDATE accounts SET name_en=? WHERE name_es=? AND (name_en IS NULL OR name_en="")',
                    (name_en, name_es))
    # Fallback: any account without name_en gets name_es as default
    con.execute('UPDATE accounts SET name_en=name_es WHERE name_en IS NULL OR name_en=""')
    con.commit()

    # Ensure every employee in salary_details has a salary_employees row
    con.execute("""
        INSERT OR IGNORE INTO salary_employees (employee_name, country_code, is_active, area)
        SELECT DISTINCT employee_name, country_code, 1, ''
        FROM salary_details
    """)
    # Populate area from latest salary_details where not yet set
    con.execute("""
        UPDATE salary_employees
        SET area = (
            SELECT sd.area FROM salary_details sd
            WHERE sd.employee_name = salary_employees.employee_name
              AND sd.country_code  = salary_employees.country_code
              AND sd.area IS NOT NULL AND sd.area != ''
            ORDER BY sd.year DESC, sd.month DESC
            LIMIT 1
        )
        WHERE COALESCE(area, '') = ''
          AND EXISTS (
            SELECT 1 FROM salary_details sd
            WHERE sd.employee_name = salary_employees.employee_name
              AND sd.country_code  = salary_employees.country_code
              AND sd.area IS NOT NULL AND sd.area != ''
          )
    """)
    con.commit()

    con.close()


# ── Audit log helper ───────────────────────────────────────────────────────────

def log_audit(con, user_email: str, user_role: str, action: str,
              table_name: str = None, record_key: str = None,
              field: str = None, old_val=None, new_val=None, details: str = None):
    con.execute(
        '''INSERT INTO audit_log(user_email, user_role, action, table_name,
                                  record_key, field, old_val, new_val, details)
           VALUES(?,?,?,?,?,?,?,?,?)''',
        (user_email, user_role, action, table_name,
         str(record_key) if record_key is not None else None,
         field,
         str(old_val) if old_val is not None else None,
         str(new_val) if new_val is not None else None,
         details)
    )

# ── Upsert helpers ─────────────────────────────────────────────────────────────

def _get_or_create_account(con, country_code, section_code, code, name_es):
    cid = con.execute('SELECT id FROM countries WHERE code=?', (country_code,)).fetchone()[0]
    sid = con.execute(
        'SELECT id FROM account_sections WHERE country_id=? AND section_code=?', (cid, section_code)
    ).fetchone()[0]
    row = con.execute('SELECT id FROM accounts WHERE country_id=? AND code=?', (cid, code)).fetchone()
    if row:
        return row[0]
    cur = con.execute(
        'INSERT INTO accounts(country_id,section_id,code,name_es) VALUES(?,?,?,?)',
        (cid, sid, code, name_es)
    )
    return cur.lastrowid

def upsert_pl_monthly(con, country_code, section_code, account_code, account_name,
                      year, month, amount_local, amount_usd, source_file=None):
    aid = _get_or_create_account(con, country_code, section_code, account_code, account_name)
    con.execute(
        '''INSERT INTO pl_monthly(account_id,year,month,amount_local,amount_usd,source_file)
           VALUES(?,?,?,?,?,?)
           ON CONFLICT(account_id,year,month) DO UPDATE SET
             amount_local=excluded.amount_local,
             amount_usd  =excluded.amount_usd,
             source_file =excluded.source_file,
             loaded_at   =strftime('%Y-%m-%dT%H:%M:%S','now')''',
        (aid, year, month, amount_local, amount_usd, source_file)
    )

def upsert_exchange_rate(con, currency_from, year, month, rate, source=None):
    con.execute(
        '''INSERT INTO exchange_rates(currency_from,currency_to,year,month,rate,source)
           VALUES(?,?,?,?,?,?)
           ON CONFLICT(currency_from,currency_to,year,month) DO UPDATE SET
             rate=excluded.rate, source=excluded.source,
             loaded_at=strftime('%Y-%m-%dT%H:%M:%S','now')''',
        (currency_from, 'USD', year, month, rate, source)
    )

def upsert_ipc(con, year, month, rate_pct):
    con.execute(
        '''INSERT INTO ipc_monthly(year,month,rate_pct)
           VALUES(?,?,?)
           ON CONFLICT(year,month) DO UPDATE SET
             rate_pct=excluded.rate_pct,
             loaded_at=strftime('%Y-%m-%dT%H:%M:%S','now')''',
        (year, month, rate_pct)
    )

def upsert_budget(con, country_code, account_code, year, month, amount_usd, updated_by=None):
    cid = con.execute('SELECT id FROM countries WHERE code=?', (country_code,)).fetchone()[0]
    now = "strftime('%Y-%m-%dT%H:%M:%S','now')"
    con.execute(
        f'''INSERT INTO pl_budget(country_id,account_code,year,month,amount_usd,updated_by,updated_at)
           VALUES(?,?,?,?,?,?,{now})
           ON CONFLICT(country_id,account_code,year,month) DO UPDATE SET
             amount_usd=excluded.amount_usd,
             updated_by=excluded.updated_by,
             updated_at={now},
             loaded_at={now}''',
        (cid, account_code, year, month, amount_usd, updated_by)
    )

def log_load(con, source_file, country_code, data_type, year, month,
             records_count, status, error_msg=None, file_hash=None):
    con.execute(
        '''INSERT INTO data_loads
           (source_file,file_hash,country_code,data_type,year,month,records_count,status,error_msg)
           VALUES(?,?,?,?,?,?,?,?,?)''',
        (source_file, file_hash, country_code, data_type, year, month,
         records_count, status, error_msg)
    )
