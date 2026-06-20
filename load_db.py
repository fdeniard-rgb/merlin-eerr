"""
Merlin Data Quality - DB loader
Reads all data from existing parsers and loads into datos/merlin.db.

Usage:
    python load_db.py              # full load
    python load_db.py --rates      # exchange rates + IPC only
    python load_db.py --pl         # P&L actuals + budget
    python load_db.py --txns       # transactions (slow)
    python load_db.py --salaries   # salary details
"""

import sys, os, hashlib, traceback

# Force UTF-8 output on Windows
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'dashboard'))

import server   # noqa: E402  (resolved via sys.path at runtime)
import db as DB # noqa: E402

# ── Helpers ────────────────────────────────────────────────────────────────────

def file_md5(path):
    try:
        h = hashlib.md5()
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(65536), b''):
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return None

def log(msg): print(msg)

# ── Exchange rates ─────────────────────────────────────────────────────────────

def load_exchange_rates(con):
    log('\n[1/5] Exchange rates...')
    n = 0
    for year, rates in [(2022, server.RATES_2022), (2023, server.RATES_2023), (2024, server.RATES_2024), (2025, server.RATES_2025)]:
        for mi, rate in enumerate(rates):
            if rate > 0:
                DB.upsert_exchange_rate(con, 'ARS', year, mi+1, rate, 'BNA')
                n += 1
    for mi in range(12):
        r = server.RATES_2026_ACTUAL[mi] if server.RATES_2026_ACTUAL[mi] > 0 else server.RATE_2026_FALLBACK
        DB.upsert_exchange_rate(con, 'ARS', 2026, mi+1, r, 'BNA-estimado')
        n += 1
    for year, rates in [(2025, server.RATES_MXN_USD_2025), (2026, server.RATES_MXN_USD_2026)]:
        for mi, rate in enumerate(rates):
            if rate > 0:
                DB.upsert_exchange_rate(con, 'MXN', year, mi+1, rate, 'Banxico')
                n += 1
    DB.log_load(con, 'server.py-constants', None, 'exchange_rates', None, None, n, 'success')
    log(f'   {n} filas.')

# ── IPC ────────────────────────────────────────────────────────────────────────

def load_ipc(con):
    log('\n[2/5] IPC (INDEC)...')
    n = 0
    for year, rates in [(2022, server.IPC_2022), (2023, server.IPC_2023), (2024, server.IPC_2024), (2025, server.IPC_2025), (2026, server.IPC_2026)]:
        for mi, rate in enumerate(rates):
            if rate > 0:
                DB.upsert_ipc(con, year, mi+1, rate)
                n += 1
    DB.log_load(con, 'server.py-constants', None, 'ipc', None, None, n, 'success')
    log(f'   {n} filas.')

# ── P&L actuals ────────────────────────────────────────────────────────────────

COUNTRY_MAP = {
    'arg2022': ('AR', 2022), 'arg2023': ('AR', 2023),
    'arg2024': ('AR', 2024),
    'arg2025': ('AR', 2025), 'arg2026': ('AR', 2026),
    'mx2025':  ('MX', 2025), 'mx2026':  ('MX', 2026),
    'eeuu2025':('US', 2025), 'eeuu2026':('US', 2026),
}

def load_pl_actuals(con, data):
    log('\n[3/5] P&L actuals...')
    total = 0
    for key, (country, year) in COUNTRY_MAP.items():
        entry = data.get(key)
        if not entry:
            log(f'   {key}: sin datos.')
            continue
        n = 0
        for section_code, accounts in (entry.get('details') or {}).items():
            for code, info in accounts.items():
                vals_local = info.get('vals_ars') or [0.0]*12
                vals_usd   = info.get('vals')     or [None]*12
                name       = info.get('name', code)
                for mi in range(12):
                    local = vals_local[mi] or 0.0
                    usd   = vals_usd[mi]
                    if local != 0.0 or usd:
                        DB.upsert_pl_monthly(
                            con, country, section_code, code, name,
                            year, mi+1, local, usd, source_file=key
                        )
                        n += 1
        DB.log_load(con, key, country, 'pl_actuals', year, None, n, 'success')
        log(f'   {key}: {n} filas.')
        total += n
    log(f'   Total P&L: {total} filas.')

# ── Budget ─────────────────────────────────────────────────────────────────────

def load_budget(con, data):
    log('\n[4/5] Presupuesto 2026...')
    n = 0
    for code, monthly in (data.get('ppto_2026') or {}).items():
        if not isinstance(monthly, list): continue
        for mi, val in enumerate(monthly):
            if val:
                DB.upsert_budget(con, 'AR', code, 2026, mi+1, val)
                n += 1
    for country_key, country_code in [('mx2026','MX'), ('eeuu2026','US')]:
        entry = data.get(country_key, {})
        for flow in ['ingresos', 'gastos']:
            for mi, val in enumerate(entry.get(flow, {}).get('ppto') or []):
                if val:
                    DB.upsert_budget(con, country_code, f'_total_{flow}', 2026, mi+1, val)
                    n += 1
    DB.log_load(con, 'PPTO.xlsx', None, 'budget', 2026, None, n, 'success')
    log(f'   {n} filas.')

# ── Transactions ───────────────────────────────────────────────────────────────

def load_transactions(con):
    log('\n[5a/5] Transacciones (Mayores PDFs)...')
    cid = con.execute('SELECT id FROM countries WHERE code=?', ('AR',)).fetchone()[0]
    total = 0
    for year in [2022, 2023, 2024, 2025, 2026]:
        for mi in range(12):
            mm   = str(mi+1).zfill(2)
            path = str(server.AR_DIR / f'{mm}-{year}-Mayores.pdf')
            if not os.path.exists(path): continue
            fhash = file_md5(path)
            try:
                codes = [r[0] for r in con.execute(
                    '''SELECT DISTINCT a.code FROM pl_monthly p
                       JOIN accounts a ON a.id=p.account_id
                       JOIN countries c ON c.id=a.country_id
                       WHERE c.code='AR' AND p.year=? AND p.month=?''',
                    (year, mi+1)
                ).fetchall()]
                n = 0
                for code in codes:
                    for t in server.parse_mayores_transactions(path, code):
                        con.execute(
                            '''INSERT OR IGNORE INTO transactions
                               (country_id,account_code,year,month,txn_date,ref,description,amount_local,source_file)
                               VALUES(?,?,?,?,?,?,?,?,?)''',
                            (cid, code, year, mi+1, t.get('date'), t.get('ref'),
                             t.get('desc'), t.get('amount', 0), os.path.basename(path))
                        )
                        n += 1
                DB.log_load(con, os.path.basename(path), 'AR', 'transactions', year, mi+1, n, 'success', file_hash=fhash)
                total += n
                if n: log(f'   {mm}-{year}: {n} txns.')
            except Exception as e:
                DB.log_load(con, os.path.basename(path), 'AR', 'transactions', year, mi+1, 0, 'error', str(e), file_hash=fhash)
    log(f'   Total: {total} transacciones.')

# ── Salaries ───────────────────────────────────────────────────────────────────

def load_salaries(con):
    log('\n[5b/5] Detalle de sueldos...')
    path = str(server.AR_DIR / 'Detalle Sueldos.xlsx')
    if not os.path.exists(path):
        log('   Archivo no encontrado.')
        return
    fhash = file_md5(path)
    total = 0
    for year in [2025, 2026]:
        for mi in range(12):
            salary_codes = [r[0] for r in con.execute(
                '''SELECT DISTINCT a.code FROM pl_monthly p
                   JOIN accounts a ON a.id=p.account_id
                   JOIN countries c ON c.id=a.country_id
                   WHERE c.code='AR' AND p.year=? AND p.month=? AND a.code LIKE '4.2.1/%/01' ''',
                (year, mi+1)
            ).fetchall()]
            for code in salary_codes:
                try:
                    for r in server.parse_sueldos_detail(path, code, str(year), mi):
                        con.execute(
                            '''INSERT OR REPLACE INTO salary_details
                               (account_code,year,month,employee_name,
                                amount_bruto,amount_no_rem,amount_sac,amount_vac,amount_total)
                               VALUES(?,?,?,?,?,?,?,?,?)''',
                            (code, year, mi+1, r['name'],
                             r.get('bruto',0), r.get('no_rem',0),
                             r.get('sac',0),   r.get('vac',0), r.get('total',0))
                        )
                        total += 1
                except Exception:
                    pass
    DB.log_load(con, 'Detalle Sueldos.xlsx', 'AR', 'salaries', None, None, total, 'success', file_hash=fhash)
    log(f'   {total} filas.')

# ── Main ───────────────────────────────────────────────────────────────────────

def run(args):
    do_all    = not any(a in args for a in ['--pl','--rates','--txns','--salaries','--budget'])
    do_rates  = do_all or '--rates'   in args
    do_pl     = do_all or '--pl'      in args
    do_budget = do_all or '--budget'  in args or '--pl' in args
    do_txns   = do_all or '--txns'    in args
    do_sal    = do_all or '--salaries' in args

    log('=== Merlin DB Loader ===')
    log(f'DB: {DB.DB_PATH}')
    DB.init_db()
    log('Schema OK.')

    con = DB.connect()
    try:
        if do_rates:
            load_exchange_rates(con)
            load_ipc(con)
            con.commit()

        if do_pl or do_budget:
            log('\nParsing fuentes de datos...')
            data = server.build_data()
            if do_pl:
                load_pl_actuals(con, data)
                con.commit()
            if do_budget:
                load_budget(con, data)
                con.commit()

        if do_txns:
            load_transactions(con)
            con.commit()

        if do_sal:
            load_salaries(con)
            con.commit()

        log('\n-- Resumen --')
        for table in ['countries','account_sections','accounts','pl_monthly',
                      'pl_budget','exchange_rates','ipc_monthly',
                      'transactions','salary_details','data_loads']:
            c = con.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
            log(f'   {table:<22} {c:>6} filas')

        log('\nCarga completada OK.')

    except Exception:
        con.rollback()
        log('\nError durante la carga:')
        traceback.print_exc()
        sys.exit(1)
    finally:
        con.close()

if __name__ == '__main__':
    run(sys.argv[1:])
