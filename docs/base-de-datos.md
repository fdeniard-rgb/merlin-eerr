# Base de Datos

**Motor**: SQLite 3  
**Archivo**: `datos/merlin.db`  
**Modo**: WAL (Write-Ahead Logging) — `PRAGMA journal_mode=WAL`  
**Foreign keys**: habilitadas — `PRAGMA foreign_keys=ON`  
**Tablas**: 27 + 2 vistas  
**Actualizado**: 2026-11-19

---

## Conexión

```python
# dashboard/db.py
import sqlite3

def connect() -> sqlite3.Connection:
    con = sqlite3.connect(str(DB_PATH))
    con.row_factory = sqlite3.Row       # Acceso por nombre de columna
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA foreign_keys=ON")
    return con
```

La base de datos se inicializa automáticamente al primer `connect()`: ejecuta el SCHEMA completo y las migraciones seguras.

---

## Tablas

### 1. `countries` — Países del grupo

```sql
CREATE TABLE countries (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    code     TEXT NOT NULL UNIQUE,   -- 'AR', 'MX', 'US'
    name     TEXT NOT NULL,
    currency TEXT NOT NULL           -- 'ARS', 'MXN', 'USD'
);
```

Datos predefinidos:

| id | code | name | currency |
|----|------|------|---------|
| 1 | AR | Argentina | ARS |
| 2 | MX | México | MXN |
| 3 | US | Estados Unidos | USD |

---

### 2. `account_sections` — Secciones contables

```sql
CREATE TABLE account_sections (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    country_id  INTEGER NOT NULL REFERENCES countries(id),
    section_code TEXT NOT NULL,   -- '00_1', '01', '02', ..., '07'
    name_es     TEXT NOT NULL,
    name_en     TEXT,
    acct_type   TEXT NOT NULL,    -- 'income' o 'expense'
    sort_order  INTEGER NOT NULL DEFAULT 0
);
```

---

### 3. `accounts` — Cuentas contables

```sql
CREATE TABLE accounts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    country_id  INTEGER NOT NULL REFERENCES countries(id),
    section_id  INTEGER REFERENCES account_sections(id),
    code        TEXT NOT NULL,    -- '4.1.1/01/01'
    name_es     TEXT NOT NULL,
    name_en     TEXT
);
CREATE UNIQUE INDEX idx_accounts_country_code ON accounts(country_id, code);
```

---

### 4. `pl_monthly` — P&L mensual real

```sql
CREATE TABLE pl_monthly (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id    INTEGER NOT NULL REFERENCES accounts(id),
    year          INTEGER NOT NULL,
    month         INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    amount_local  REAL NOT NULL DEFAULT 0,   -- En moneda local (ARS/MXN/USD)
    amount_usd    REAL NOT NULL DEFAULT 0,   -- Convertido a USD
    source_file   TEXT,                      -- Nombre del PDF origen
    loaded_at     TEXT
);
CREATE UNIQUE INDEX idx_pl_monthly_key ON pl_monthly(account_id, year, month);
```

**Vista asociada:**
```sql
CREATE VIEW v_pl_monthly AS
    SELECT m.*, a.code, a.name_es, s.section_code, s.name_es AS section_name,
           s.acct_type, c.code AS country_code, c.currency
    FROM pl_monthly m
    JOIN accounts a ON a.id = m.account_id
    JOIN account_sections s ON s.id = a.section_id
    JOIN countries c ON c.id = a.country_id;
```

---

### 5. `pl_budget` — Presupuesto

```sql
CREATE TABLE pl_budget (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    country_id   INTEGER NOT NULL REFERENCES countries(id),
    account_code TEXT NOT NULL,
    year         INTEGER NOT NULL,
    month        INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    amount_usd   REAL NOT NULL DEFAULT 0,
    updated_by   TEXT,
    updated_at   TEXT
);
CREATE UNIQUE INDEX idx_pl_budget_key ON pl_budget(country_id, account_code, year, month);
```

---

### 6. `exchange_rates` — Tipos de cambio

```sql
CREATE TABLE exchange_rates (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    currency_from TEXT NOT NULL,   -- 'ARS', 'MXN'
    currency_to   TEXT NOT NULL,   -- 'USD'
    year          INTEGER NOT NULL,
    month         INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    rate          REAL NOT NULL,   -- Unidades de moneda local por 1 USD
    source        TEXT,            -- 'BNA', 'Banxico', 'manual'
    updated_by    TEXT,
    updated_at    TEXT
);
CREATE UNIQUE INDEX idx_exr_key ON exchange_rates(currency_from, currency_to, year, month);
```

Ejemplo de datos:

| currency_from | year | month | rate | source |
|---------------|------|-------|------|--------|
| ARS | 2026 | 1 | 1060.0 | BNA |
| ARS | 2026 | 2 | 1070.5 | BNA |
| MXN | 2026 | 1 | 20.45 | Banxico |
| MXN | 2026 | 4 | 17.47 | Banxico |

---

### 7. `ipc_monthly` — IPC Argentina (INDEC)

```sql
CREATE TABLE ipc_monthly (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    year       INTEGER NOT NULL,
    month      INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    rate_pct   REAL NOT NULL,   -- Variación mensual % (ej: 2.4 = 2.4%)
    source     TEXT,
    updated_by TEXT,
    updated_at TEXT
);
CREATE UNIQUE INDEX idx_ipc_key ON ipc_monthly(year, month);
```

---

### 8. `transactions` — Asientos contables detallados

```sql
CREATE TABLE transactions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    country_id   INTEGER NOT NULL REFERENCES countries(id),
    account_code TEXT NOT NULL,
    year         INTEGER NOT NULL,
    month        INTEGER NOT NULL,
    txn_date     TEXT,
    ref          TEXT,            -- Número de comprobante
    description  TEXT,
    amount_local REAL NOT NULL DEFAULT 0
);
CREATE INDEX idx_txns_key ON transactions(country_id, account_code, year, month);
```

Origen: PDFs `datos/AR/MM-YYYY-Mayores.pdf` (Argentina).

---

### 9. `salary_details` — Nómina detallada

```sql
CREATE TABLE salary_details (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    account_code        TEXT NOT NULL,
    year                INTEGER NOT NULL,
    month               INTEGER NOT NULL,
    employee_name       TEXT NOT NULL,
    amount_bruto        REAL NOT NULL DEFAULT 0,
    amount_no_rem       REAL NOT NULL DEFAULT 0,
    amount_sac          REAL NOT NULL DEFAULT 0,
    amount_vac          REAL NOT NULL DEFAULT 0,
    amount_total        REAL NOT NULL DEFAULT 0,
    amount_complemento  REAL NOT NULL DEFAULT 0,
    area                TEXT NOT NULL DEFAULT '',   -- 'ADM', 'COM', 'DES', 'SOP'
    country_code        TEXT NOT NULL DEFAULT 'AR'
);
CREATE INDEX idx_sal_det_key ON salary_details(country_code, year, month);
CREATE INDEX idx_sal_det_emp ON salary_details(employee_name, country_code);
```

Origen: `datos/AR/Detalle Sueldos.xlsx`

---

### 10. `salary_areas` — Áreas/departamentos

```sql
CREATE TABLE salary_areas (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    code          TEXT NOT NULL,          -- 'ADM', 'COM', 'DES', 'SOP', 'DIR'
    name          TEXT NOT NULL,
    color         TEXT NOT NULL DEFAULT '#1d4ed8',
    country_code  TEXT NOT NULL DEFAULT 'AR',
    parent_code   TEXT,                   -- Para sub-áreas
    sort_order    INTEGER NOT NULL DEFAULT 0,
    is_direction  INTEGER NOT NULL DEFAULT 0,  -- 1 = área de dirección
    division_code TEXT
);
CREATE UNIQUE INDEX idx_sal_areas_key ON salary_areas(code, country_code);
```

Áreas predeterminadas:

| code | name | color |
|------|------|-------|
| ADM | Administración | #1d4ed8 |
| COM | Comercial | #059669 |
| DES | Desarrollo | #7c3aed |
| SOP | Soporte | #d97706 |
| DIR | Dirección | #dc2626 |

---

### 11. `org_divisions` — Divisiones organizacionales

```sql
CREATE TABLE org_divisions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    code           TEXT NOT NULL,
    country_code   TEXT NOT NULL DEFAULT 'AR',
    name           TEXT NOT NULL,
    subtitle       TEXT,
    color_class    TEXT,
    director_emp   TEXT,    -- Nombre exacto del empleado director
    director_title TEXT,
    sort_order     INTEGER NOT NULL DEFAULT 0
);
```

---

### 12. `salary_employees` — Estado de empleados

```sql
CREATE TABLE salary_employees (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_name         TEXT NOT NULL,
    country_code          TEXT NOT NULL DEFAULT 'AR',
    is_active             INTEGER NOT NULL DEFAULT 1,
    proveedor_complemento TEXT,    -- Nombre del proveedor para complementos
    UNIQUE(employee_name, country_code)
);
```

---

### 13. `users` — Usuarios del sistema

```sql
CREATE TABLE users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    email       TEXT NOT NULL UNIQUE,
    name        TEXT,
    picture     TEXT,           -- URL de foto de perfil Google
    google_sub  TEXT,           -- ID único de Google
    role        TEXT NOT NULL DEFAULT 'user',  -- 'user', 'admin', 'superadmin'
    is_active   INTEGER NOT NULL DEFAULT 1,
    mfa_secret  TEXT,           -- Secret TOTP encriptado con Fernet
    mfa_enabled INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT,
    last_login  TEXT,
    created_by  TEXT
);
```

---

### 14. `sessions` — Sesiones activas

```sql
CREATE TABLE sessions (
    token       TEXT PRIMARY KEY,   -- UUID v4
    user_id     INTEGER NOT NULL REFERENCES users(id),
    created_at  TEXT NOT NULL,
    expires_at  TEXT NOT NULL       -- created_at + 8 horas
);
```

---

### 15. `role_permissions` — Permisos por rol

```sql
CREATE TABLE role_permissions (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    role       TEXT NOT NULL,       -- 'user', 'admin'
    resource   TEXT NOT NULL,       -- 'pl_ar', 'budget_mx', 'tc_ipc', etc.
    can_view   INTEGER NOT NULL DEFAULT 0,
    can_edit   INTEGER NOT NULL DEFAULT 0,
    updated_by TEXT,
    updated_at TEXT,
    UNIQUE(role, resource)
);
```

---

### 16. `audit_log` — Auditoría de cambios

```sql
CREATE TABLE audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    user_email  TEXT NOT NULL,
    user_role   TEXT NOT NULL,
    action      TEXT NOT NULL,
    table_name  TEXT,
    record_key  TEXT,
    field       TEXT,
    old_val     TEXT,
    new_val     TEXT,
    details     TEXT    -- JSON adicional
);
```

---

### 17. `data_loads` — Log de cargas de archivos

```sql
CREATE TABLE data_loads (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    source_file    TEXT NOT NULL,
    file_hash      TEXT,            -- SHA-256 del archivo
    country_code   TEXT,
    data_type      TEXT,            -- 'pl_monthly', 'budget', 'salary', etc.
    year           INTEGER,
    month          INTEGER,
    records_count  INTEGER,
    status         TEXT NOT NULL,   -- 'success', 'error'
    error_msg      TEXT,
    loaded_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```

---

### 18. `file_integrity` — Checksums de archivos fuente

```sql
CREATE TABLE file_integrity (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    filepath         TEXT NOT NULL UNIQUE,
    filename         TEXT NOT NULL,
    file_type        TEXT,          -- 'pdf', 'xlsx'
    sha256_hash      TEXT NOT NULL,
    file_size        INTEGER,
    registered_at    TEXT,
    last_verified_at TEXT,
    verified_ok      INTEGER,       -- 1 = hash coincide, 0 = no coincide
    encrypted        INTEGER DEFAULT 0
);
```

---

### 19. `merlin_industries` — Catálogo de industrias

```sql
CREATE TABLE merlin_industries (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    code       TEXT    NOT NULL UNIQUE,           -- slug: 'fintech', 'banking', etc.
    name_es    TEXT    NOT NULL,
    name_en    TEXT    NOT NULL DEFAULT '',
    color      TEXT    NOT NULL DEFAULT '#94a3b8', -- hex para gráficos
    is_active  INTEGER NOT NULL DEFAULT 1,
    created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```

Datos predefinidos (11 industrias):

| code | name_es | name_en | color |
|------|---------|---------|-------|
| automotive | Automotriz | Automotive | #f97316 |
| banking | Banca | Banking | #3b82f6 |
| fintech | Fintech | Fintech | #8b5cf6 |
| health | Salud | Health | #10b981 |
| healthcare | Salud / Healthcare | Healthcare | #059669 |
| insurance | Seguros | Insurance | #06b6d4 |
| media | Medios | Media | #f59e0b |
| other | Otros | Other | #94a3b8 |
| retail | Retail | Retail | #ec4899 |
| telecom | Telecomunicaciones | Telecom | #6366f1 |
| utilities | Utilities | Utilities | #84cc16 |

---

### 20. `merlin_clients` — Clientes comerciales

```sql
CREATE TABLE merlin_clients (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL UNIQUE,
    country_code TEXT NOT NULL DEFAULT 'AR',
    industry     TEXT NOT NULL DEFAULT 'other',  -- código de merlin_industries
    segment      TEXT NOT NULL DEFAULT '',       -- 'Enterprise', 'Mid-Market', 'SMB'
    is_active    INTEGER NOT NULL DEFAULT 1,
    notes        TEXT,
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```

---

### 21. `merlin_sales` — Transacciones de ventas Merlin

```sql
CREATE TABLE merlin_sales (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    year           INTEGER NOT NULL,
    month          INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    invoice_date   TEXT,
    entity         TEXT NOT NULL DEFAULT 'AR',      -- 'AR', 'MX', 'US'
    client_id      INTEGER NOT NULL REFERENCES merlin_clients(id),
    product_type   TEXT NOT NULL DEFAULT 'licencia', -- 'licencia', 'implementacion', 'licencia_payg', etc.
    description    TEXT,
    currency       TEXT NOT NULL DEFAULT 'ARS',     -- 'ARS', 'MXN', 'USD'
    amount_local   REAL NOT NULL DEFAULT 0,
    amount_usd     REAL NOT NULL DEFAULT 0,
    invoice_number TEXT,
    is_recurring   INTEGER NOT NULL DEFAULT 0,      -- 1 = ingreso recurrente
    created_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
CREATE INDEX idx_merlin_sales_period ON merlin_sales(year, month);
CREATE INDEX idx_merlin_sales_client ON merlin_sales(client_id);
```

**Regla NC/NCM**: Las notas de crédito del mismo mes cancelan la FC (se omiten ambas). Las NC de mes diferente (cross-month) se registran como entrada negativa en el mes de la NC.

**Conversión ARS → USD**: `LEFT JOIN exchange_rates ON currency_from='ARS' AND year AND month`. Fallback: 1 500 ARS/USD para 2026.

---

### 22. `us_license_sales` — Ventas USA manuales

```sql
CREATE TABLE us_license_sales (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    year           INTEGER NOT NULL,
    month          INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    client         TEXT NOT NULL DEFAULT '',
    description    TEXT NOT NULL DEFAULT '',
    amount_usd     REAL NOT NULL DEFAULT 0,
    invoice_number TEXT NOT NULL DEFAULT '',
    created_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    updated_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
CREATE INDEX idx_us_sales_period ON us_license_sales(year, month);
```

---

### 23. `merlin_devengo` — Ingresos devengados por período

```sql
CREATE TABLE merlin_devengo (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_number       TEXT    NOT NULL,
    invoice_date         TEXT,
    entity               TEXT    NOT NULL DEFAULT 'AR',
    client_id            INTEGER REFERENCES merlin_clients(id),
    client_name_raw      TEXT,
    description          TEXT,
    currency             TEXT    NOT NULL DEFAULT 'ARS',
    amount_invoice       REAL    NOT NULL DEFAULT 0,
    period_from          TEXT,
    period_to            TEXT,
    period_months        INTEGER NOT NULL DEFAULT 1,
    year                 INTEGER NOT NULL,
    month                INTEGER NOT NULL,
    amount_monthly_local REAL    NOT NULL DEFAULT 0,
    amount_monthly_usd   REAL    NOT NULL DEFAULT 0,
    source_file          TEXT,
    loaded_at            TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    UNIQUE(invoice_number, year, month)
);
```

Origen: parsing de PDFs de facturas en `datos/AR/INVOICES/` y `datos/EEUU/INVOICES/`.  
Cada factura genera una fila por mes del período de servicio: `amount_monthly_local = amount_invoice / period_months`.

---

### 24. `market_intelligence` — Oportunidad de mercado LATAM

```sql
CREATE TABLE market_intelligence (
    id                        INTEGER PRIMARY KEY AUTOINCREMENT,
    country                   TEXT NOT NULL,
    current_population        INTEGER,
    industry_vertical         TEXT,
    company_count_in_vertical INTEGER,
    estimated_data_density_score TEXT CHECK(estimated_data_density_score IN ('LOW','MEDIUM','HIGH','CRITICAL')),
    market_cagr_next_5_years  REAL,
    data_sources_json         TEXT,  -- JSON
    updated_at                TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```

---

### 25. `competitor_intelligence` — Competidores por mercado

```sql
CREATE TABLE competitor_intelligence (
    id                        INTEGER PRIMARY KEY AUTOINCREMENT,
    country                   TEXT NOT NULL,
    competitor_name           TEXT NOT NULL,
    website_url               TEXT,
    core_services             TEXT,  -- CSV: 'Normalization,Validation,KYC'
    key_executives_json       TEXT,  -- JSON [{name, title, linkedin}]
    local_clients_and_cases_json TEXT,
    updated_at                TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```

---

### 26. `partner_scouting` — Partners potenciales LATAM

```sql
CREATE TABLE partner_scouting (
    id                           INTEGER PRIMARY KEY AUTOINCREMENT,
    country                      TEXT NOT NULL,
    partner_name                 TEXT NOT NULL,
    website_url                  TEXT,
    represented_brands           TEXT,
    target_segments_served       TEXT,
    key_alliance_contact_json    TEXT,  -- JSON {name, title, linkedin}
    partnership_value_proposition TEXT,
    updated_at                   TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```

---

### 20. `cons_groups` — Grupos de consolidación P&L

```sql
CREATE TABLE cons_groups (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    cons_type   TEXT NOT NULL DEFAULT 'income' CHECK(cons_type IN ('income','expense')),
    sort_order  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```

---

### 21. `cons_account_map` — Mapeo de cuentas para consolidación

```sql
CREATE TABLE cons_account_map (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    cons_name   TEXT NOT NULL,         -- Nombre en el consolidado
    cons_type   TEXT NOT NULL,         -- 'income' o 'expense'
    cons_code   TEXT NOT NULL UNIQUE,  -- Código único consolidado
    ar_code     TEXT,                  -- Código equivalente en AR
    mx_code     TEXT,                  -- Código equivalente en MX
    us_code     TEXT,                  -- Código equivalente en US
    is_interco  INTEGER DEFAULT 0,     -- 1 = eliminación intercompany
    from_entity TEXT,                  -- Entidad origen (eliminaciones)
    to_entity   TEXT,                  -- Entidad destino (eliminaciones)
    sort_order  INTEGER NOT NULL DEFAULT 0,
    group_id    INTEGER REFERENCES cons_groups(id)
);
```

---

## Vistas

### `v_pl_monthly`

P&L mensual con toda la información de contexto unida:

```sql
SELECT
    m.id, m.year, m.month, m.amount_local, m.amount_usd, m.source_file,
    a.code AS account_code, a.name_es AS account_name,
    s.section_code, s.name_es AS section_name, s.acct_type,
    c.code AS country_code, c.currency
FROM pl_monthly m
JOIN accounts a ON a.id = m.account_id
JOIN account_sections s ON s.id = a.section_id
JOIN countries c ON c.id = a.country_id
```

### `v_pl_summary`

Resumen mensual agregado por país, sección y tipo:

```sql
SELECT
    c.code AS country_code, s.section_code, s.acct_type,
    m.year, m.month,
    SUM(m.amount_local) AS total_local,
    SUM(m.amount_usd) AS total_usd
FROM pl_monthly m
JOIN accounts a ON a.id = m.account_id
JOIN account_sections s ON s.id = a.section_id
JOIN countries c ON c.id = a.country_id
GROUP BY c.code, s.section_code, m.year, m.month
```

---

## Índices

```sql
-- Cuentas
CREATE UNIQUE INDEX idx_accounts_country_code ON accounts(country_id, code);

-- P&L mensual
CREATE UNIQUE INDEX idx_pl_monthly_key ON pl_monthly(account_id, year, month);

-- Presupuesto
CREATE UNIQUE INDEX idx_pl_budget_key ON pl_budget(country_id, account_code, year, month);

-- Tipo de cambio
CREATE UNIQUE INDEX idx_exr_key ON exchange_rates(currency_from, currency_to, year, month);

-- IPC
CREATE UNIQUE INDEX idx_ipc_key ON ipc_monthly(year, month);

-- Transacciones
CREATE INDEX idx_txns_key ON transactions(country_id, account_code, year, month);

-- Salarios
CREATE INDEX idx_sal_det_key ON salary_details(country_code, year, month);
CREATE INDEX idx_sal_det_emp ON salary_details(employee_name, country_code);

-- Áreas
CREATE UNIQUE INDEX idx_sal_areas_key ON salary_areas(code, country_code);

-- Empleados
UNIQUE(employee_name, country_code) en salary_employees

-- Ventas USA
CREATE INDEX idx_us_sales_period ON us_license_sales(year, month);
```

---

## Funciones de upsert

```python
# db.py

upsert_pl_monthly(con, account_id, year, month, local, usd, source)
    # INSERT OR REPLACE INTO pl_monthly

upsert_exchange_rate(con, currency_from, currency_to, year, month, rate, source)
    # INSERT OR REPLACE INTO exchange_rates

upsert_ipc(con, year, month, rate_pct, source)
    # INSERT OR REPLACE INTO ipc_monthly

upsert_budget(con, country_id, account_code, year, month, amount_usd)
    # INSERT OR REPLACE INTO pl_budget

log_audit(con, user_email, user_role, action, table_name, record_key, field, old_val, new_val)
    # INSERT INTO audit_log

log_load(con, source_file, file_hash, country_code, data_type, year, month, records, status, error)
    # INSERT INTO data_loads
```

---

## Migraciones

Las migraciones se ejecutan automáticamente en cada `connect()` usando `ALTER TABLE ... ADD COLUMN`. Son idempotentes (falla silenciosamente si la columna ya existe):

```python
migrations = [
    ('users',            'mfa_secret',           'TEXT'),
    ('users',            'mfa_enabled',           'INTEGER NOT NULL DEFAULT 0'),
    ('salary_details',   'amount_complemento',    'REAL NOT NULL DEFAULT 0'),
    ('salary_areas',     'division_code',         'TEXT'),
    ('us_license_sales', 'invoice_number',        "TEXT NOT NULL DEFAULT ''"),
    # ... etc.
]
for tbl, col, defn in migrations:
    try:
        con.execute(f'ALTER TABLE {tbl} ADD COLUMN {col} {defn}')
    except:
        pass  # Columna ya existe
```

Para agregar una nueva columna a una tabla existente, solo hay que agregar una entrada a esta lista y reiniciar el servidor.

---

## Consultas frecuentes útiles

```sql
-- Ver P&L mensual de Argentina 2026
SELECT account_code, year, month, amount_usd
FROM v_pl_monthly
WHERE country_code='AR' AND year=2026
ORDER BY section_code, account_code, month;

-- Ver tipos de cambio ARS/USD
SELECT year, month, rate FROM exchange_rates
WHERE currency_from='ARS' ORDER BY year, month;

-- Ver ventas USA 2026
SELECT year, month, client, invoice_number, amount_usd
FROM us_license_sales WHERE year=2026 ORDER BY month;

-- Ver últimas cargas de datos
SELECT source_file, status, loaded_at, records_count
FROM data_loads ORDER BY loaded_at DESC LIMIT 20;

-- Ver log de auditoría reciente
SELECT ts, user_email, action, table_name, old_val, new_val
FROM audit_log ORDER BY ts DESC LIMIT 50;

-- Ver empleados activos por área
SELECT area, COUNT(*) as headcount
FROM salary_details
WHERE year=2026 AND month=4 AND country_code='AR'
GROUP BY area;
```
