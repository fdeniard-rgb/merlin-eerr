"""
Seed latam_projection_config and latam_projection_model tables.
Anchored to 2025 consolidated holding actuals provided by Fernando Deniard.
Run once; subsequent runs update values (ON CONFLICT DO UPDATE).
"""
import sys, os, datetime
sys.path.insert(0, os.path.dirname(__file__))
import db

con = db.connect()
now = datetime.datetime.utcnow().isoformat()

con.executescript('''
CREATE TABLE IF NOT EXISTS latam_projection_config (
    param_key   TEXT PRIMARY KEY,
    param_label TEXT NOT NULL,
    param_group TEXT NOT NULL,
    param_value REAL NOT NULL DEFAULT 0,
    param_unit  TEXT NOT NULL DEFAULT 'number',
    sort_order  INTEGER DEFAULT 99,
    updated_at  TEXT,
    updated_by  TEXT DEFAULT 'system'
);

CREATE TABLE IF NOT EXISTS latam_projection_model (
    year          INTEGER PRIMARY KEY,
    rev_mult      REAL    NOT NULL,
    ebitda_margin REAL    NOT NULL,
    sm_pct        REAL    NOT NULL,
    ev_multiple   INTEGER NOT NULL,
    phase         TEXT    NOT NULL,
    updated_at    TEXT,
    updated_by    TEXT DEFAULT 'system'
);
''')

# ── Scalar params ─────────────────────────────────────────────────────────────
# (param_key, param_label, param_group, param_value, param_unit, sort_order)
PARAMS = [
    # Base 2025 actuals — consolidado holding AR + MX
    ('ebitda_2025_usd',       'EBITDA 2025 USD (holding consolidado)',      'base',       797151.0,  'usd',   1),
    ('ebitda_margin_2025',    'Margen EBITDA 2025 (% consolidado)',          'base',         22.3,  'pct',   2),
    ('revenue_2025_usd',      'Revenue 2025 USD (holding consolidado)',      'base',      3574217.0,  'usd',   3),
    ('sm_pct_2025',           'S&M % del Revenue 2025',                     'base',         11.0,  'pct',   4),
    ('clients_active_2025',   'Clientes activos portfolio 2025',             'base',           74,  'count', 5),
    ('clients_billed_2025',   'Clientes facturados 2025',                   'base',           53,  'count', 6),
    ('ar_client_growth_pct',  'Crecimiento orgánico clientes AR (%/año)',   'base',         12.0,  'pct',   7),
    # Avg ticket por país
    ('avg_ticket_argentina',  'Ticket Promedio Argentina (USD/año)',         'avg_ticket', 40000.0,  'usd',  10),
    ('avg_ticket_brazil',     'Ticket Promedio Brasil (USD/año)',            'avg_ticket', 72000.0,  'usd',  11),
    ('avg_ticket_mexico',     'Ticket Promedio México (USD/año)',            'avg_ticket', 65000.0,  'usd',  12),
    ('avg_ticket_colombia',   'Ticket Promedio Colombia (USD/año)',          'avg_ticket', 38000.0,  'usd',  13),
    ('avg_ticket_chile',      'Ticket Promedio Chile (USD/año)',             'avg_ticket', 52000.0,  'usd',  14),
    ('avg_ticket_peru',       'Ticket Promedio Perú (USD/año)',              'avg_ticket', 28000.0,  'usd',  15),
    ('avg_ticket_ecuador',    'Ticket Promedio Ecuador (USD/año)',           'avg_ticket', 22000.0,  'usd',  16),
    ('avg_ticket_uruguay',    'Ticket Promedio Uruguay (USD/año)',           'avg_ticket', 42000.0,  'usd',  17),
    ('avg_ticket_paraguay',   'Ticket Promedio Paraguay (USD/año)',          'avg_ticket', 16000.0,  'usd',  18),
    # Tasas de captura SAM por año (% del SAM firmado ese año)
    ('capture_rate_2026',     'Tasa captura SAM 2026 (%)',                  'capture',     1.5,  'pct',  20),
    ('capture_rate_2027',     'Tasa captura SAM 2027 (%)',                  'capture',     2.2,  'pct',  21),
    ('capture_rate_2028',     'Tasa captura SAM 2028 (%)',                  'capture',     3.1,  'pct',  22),
    ('capture_rate_2029',     'Tasa captura SAM 2029 (%)',                  'capture',     4.1,  'pct',  23),
    ('capture_rate_2030',     'Tasa captura SAM 2030 (%)',                  'capture',     5.2,  'pct',  24),
    ('capture_rate_2031',     'Tasa captura SAM 2031 (%)',                  'capture',     6.3,  'pct',  25),
]

for key, label, group, value, unit, order in PARAMS:
    con.execute('''
        INSERT INTO latam_projection_config
            (param_key, param_label, param_group, param_value, param_unit, sort_order, updated_at)
        VALUES (?,?,?,?,?,?,?)
        ON CONFLICT(param_key) DO UPDATE SET
            param_label=excluded.param_label,
            param_group=excluded.param_group,
            param_value=excluded.param_value,
            param_unit=excluded.param_unit,
            sort_order=excluded.sort_order,
            updated_at=excluded.updated_at
    ''', (key, label, group, value, unit, order, now))

# ── Projection model (year by year) ──────────────────────────────────────────
# Anchored to ebitda_2025=22.3% — margin compresses during S&M LATAM ramp, recovers with scale
# rev_mult = revenue multiplier over 2025 consolidated base ($3.57M)
MODEL = [
    # year, rev_mult, ebitda_margin_pct, sm_pct, ev_multiple, phase
    (2025, 1.00,  22.3,  11.0,  12, 'Base'),
    (2026, 1.31,  12.0,  22.0,  10, 'GTM LATAM'),
    (2027, 1.96,  14.0,  25.0,  12, 'Expansión'),
    (2028, 3.06,  19.0,  22.0,  15, 'Escalada'),
    (2029, 4.44,  24.0,  18.0,  18, 'Posición'),
    (2030, 6.13,  28.0,  15.0,  22, 'Cosecha'),
    (2031, 8.32,  32.0,  14.0,  25, 'Exit-ready'),
]

for year, rev_mult, ebitda_m, sm, ev, phase in MODEL:
    con.execute('''
        INSERT INTO latam_projection_model
            (year, rev_mult, ebitda_margin, sm_pct, ev_multiple, phase, updated_at)
        VALUES (?,?,?,?,?,?,?)
        ON CONFLICT(year) DO UPDATE SET
            rev_mult=excluded.rev_mult,
            ebitda_margin=excluded.ebitda_margin,
            sm_pct=excluded.sm_pct,
            ev_multiple=excluded.ev_multiple,
            phase=excluded.phase,
            updated_at=excluded.updated_at
    ''', (year, rev_mult, ebitda_m, sm, ev, phase, now))

con.commit()

# Verify
cfg_count = con.execute('SELECT COUNT(*) FROM latam_projection_config').fetchone()[0]
mdl_count = con.execute('SELECT COUNT(*) FROM latam_projection_model').fetchone()[0]
print(f'[OK] Seeded {cfg_count} projection params + {mdl_count} model years')

ar_clients = con.execute('SELECT COUNT(*) FROM merlin_clients WHERE is_active=1').fetchone()[0]
billed_2025 = con.execute(
    'SELECT COUNT(DISTINCT client_id) FROM merlin_sales WHERE year=2025'
).fetchone()[0]
print(f'     Active clients portfolio: {ar_clients} | Billed 2025: {billed_2025}')

con.close()
