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
    UNIQUE(country_id, account_code, year, month)
);

-- ── Macro data ─────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS exchange_rates (
    id            INTEGER PRIMARY KEY,
    currency_from TEXT    NOT NULL,     -- 'ARS', 'MXN'
    currency_to   TEXT    NOT NULL DEFAULT 'USD',
    year          INTEGER NOT NULL,
    month         INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    rate          REAL    NOT NULL,
    source        TEXT,                 -- 'BNA', 'Banxico'
    loaded_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    UNIQUE(currency_from, currency_to, year, month)
);

CREATE TABLE IF NOT EXISTS ipc_monthly (
    id        INTEGER PRIMARY KEY,
    year      INTEGER NOT NULL,
    month     INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    rate_pct  REAL,
    source    TEXT    NOT NULL DEFAULT 'INDEC',
    loaded_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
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

-- ── Audit trail ────────────────────────────────────────────────────────────────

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
    """Return a WAL-mode connection with foreign keys enabled."""
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA journal_mode=WAL')
    con.execute('PRAGMA foreign_keys=ON')
    return con

def init_db():
    """Create schema and seed static master data. Idempotent."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = connect()
    con.executescript(SCHEMA)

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

    con.commit()
    con.close()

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

def upsert_budget(con, country_code, account_code, year, month, amount_usd):
    cid = con.execute('SELECT id FROM countries WHERE code=?', (country_code,)).fetchone()[0]
    con.execute(
        '''INSERT INTO pl_budget(country_id,account_code,year,month,amount_usd)
           VALUES(?,?,?,?,?)
           ON CONFLICT(country_id,account_code,year,month) DO UPDATE SET
             amount_usd=excluded.amount_usd,
             loaded_at=strftime('%Y-%m-%dT%H:%M:%S','now')''',
        (cid, account_code, year, month, amount_usd)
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
