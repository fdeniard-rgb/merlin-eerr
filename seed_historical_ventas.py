#!/usr/bin/env python3
"""
Seed AR sales data for 2022, 2023, 2024 from transactions table.
Parses descriptions from Mayores PDFs already loaded into DB.
Run from project root: python seed_historical_ventas.py
"""
import sys, re
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / 'dashboard'))
import db as DB
import server

YEARS = [2022, 2023, 2024]
RATES_BY_YEAR = {
    2022: server.RATES_2022,
    2023: server.RATES_2023,
    2024: server.RATES_2024,
}

# Invoice types to include (positive + negative for credit notes)
INV_TYPES = {'FMP', 'FC', 'NDM', 'ND', 'FCE', 'FCPE', 'NCM', 'NC', 'NCA'}

# Regex: S/TYPE SERIES XXXX-XXXXXXXX CLIENT_NAME
DESC_RE = re.compile(
    r'^S/(\w+)\s+([A-Z])\s+(\d{4}-\d{8})\s+(.+)$',
    re.IGNORECASE
)

# Known full names for truncated descriptions
CLIENT_FULL_NAMES = {
    'ASOCIACI': None,   # prefix to normalize later
}

# Manual normalization for truncated names found in transactions
NORMALIZE = {
    'ASOCIACIÓN MUTUAL DE TRABAJADORES ARGEN': 'ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS',
    'ASOCIACION MUTUAL DE TRABAJADORES ARGEN': 'ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS',
    'ASOCIACIÓN MUTUAL DEL PERSONAL JERÁRQUI': 'ASOCIACION MUTUAL DEL PERSONAL JERARQUICO',
    'ASOCIACION MUTUAL DEL PERSONAL JERÁRQUI': 'ASOCIACION MUTUAL DEL PERSONAL JERARQUICO',
    'ASOCIACION MUTUAL DEL PERSONAL JERARQUI': 'ASOCIACION MUTUAL DEL PERSONAL JERARQUICO',
    'BANCO DE LA PROVINCIA DE BUENOS AIRES S': 'BANCO DE LA PROVINCIA DE BUENOS AIRES',
    'BANCO DE LA PROVINCIA DE BUENOS AIRES S.': 'BANCO DE LA PROVINCIA DE BUENOS AIRES',
    'BANCO DE GALICIA Y BUENOS AIRES S.A.U.': 'BANCO DE GALICIA Y BUENOS AIRES S.A.',
    'FEDERACIÓN PATRONAL SEGUROS S.A.': 'FEDERACION PATRONAL SEGUROS S.A.',
    'SEGUROS BERNARDINO RIVADAVIA COOPERATIVA': 'SEGUROS BERNARDINO RIVADAVIA COOPERATIVA',
    'MUTUAL FEDERADA 25 DE JUNIO SOCIEDAD DE': 'MUTUAL FEDERADA 25 DE JUNIO',
    'NARANJA DIGITAL COMPAÑÍA FINANCIERA SAU': 'TARJETA NARANJA S.A.',
    'NARANJA DIGITAL COMPAÑÍA FINANCIERA SAU': 'TARJETA NARANJA S.A.',
    'NARANJA DIGITAL COMPA??A FINANCIERA SAU': 'TARJETA NARANJA S.A.',
    'BANCO ITAÚ ARGENTINA S.A.': 'BANCO ITAU ARGENTINA S.A.',
    'AUTOSERVICIO MAYORISTA DIARCO SA': 'AUTOSERVICIO MAYORISTA DIARCO S.A.',
}

def normalize_client(name: str) -> str:
    name = name.strip().rstrip('.')
    # Try exact match in normalize map
    if name in NORMALIZE:
        return NORMALIZE[name]
    # Try prefix matches
    for k, v in NORMALIZE.items():
        if name.upper().startswith(k.upper()[:30]):
            return v
    # Remove accents for matching (simple ASCII fold)
    return name

def run():
    con = DB.connect()
    cid_ar = con.execute('SELECT id FROM countries WHERE code="AR"').fetchone()[0]

    # Build existing client map: normalized_upper -> id
    client_map = {}
    for row in con.execute('SELECT id, name FROM merlin_clients'):
        client_map[row['name'].upper().strip()] = row['id']

    total_inserted = 0
    total_skipped = 0
    new_clients = 0

    for year in YEARS:
        rates = RATES_BY_YEAR[year]

        # Delete existing records for this year
        deleted = con.execute(
            "DELETE FROM merlin_sales WHERE year=? AND entity='AR'", (year,)
        ).rowcount
        if deleted:
            print(f'  Removed {deleted} existing records for {year}')

        rows = con.execute('''
            SELECT year, month, txn_date, ref, description, amount_local
            FROM transactions
            WHERE country_id=? AND account_code="4.1.1/01/01" AND year=?
            ORDER BY month, txn_date, ref
        ''', (cid_ar, year)).fetchall()

        inserted = 0
        skipped = 0

        for row in rows:
            desc = (row['description'] or '').strip()
            m = DESC_RE.match(desc)
            if not m:
                skipped += 1
                continue

            inv_type, series, inv_num, raw_client = m.groups()
            inv_type = inv_type.upper()

            if inv_type not in INV_TYPES:
                skipped += 1
                continue

            client_name = normalize_client(raw_client)
            client_key  = client_name.upper().strip()

            # Try to find client, or create new one
            if client_key not in client_map:
                con.execute(
                    "INSERT INTO merlin_clients (name, country_code, industry, segment, is_active) VALUES (?,?,?,?,1)",
                    (client_name, 'AR', 'other', 'enterprise')
                )
                new_id = con.execute('SELECT last_insert_rowid()').fetchone()[0]
                client_map[client_key] = new_id
                new_clients += 1

            client_id  = client_map[client_key]
            month      = row['month']
            rate       = rates[month - 1]
            amount_ars = row['amount_local'] or 0
            amount_usd = round(amount_ars / rate, 2) if rate else 0
            inv_date   = row['txn_date'] or f'{year}-{month:02d}-01'
            full_inv   = f'{inv_type} {series} {inv_num}'

            # Fix date format if needed (DD/MM/YY → YYYY-MM-DD)
            if inv_date and '/' in inv_date:
                parts = inv_date.split('/')
                if len(parts) == 3:
                    d, mo, yr = parts
                    yr_full = f'20{yr}' if len(yr) == 2 else yr
                    inv_date = f'{yr_full}-{mo.zfill(2)}-{d.zfill(2)}'

            con.execute('''
                INSERT INTO merlin_sales
                    (year, month, invoice_date, entity, client_id, product_type,
                     description, currency, amount_local, amount_usd, invoice_number, is_recurring)
                VALUES (?,?,?,"AR",?,"license_cloud",
                        "Licencia Merlin Cloud","ARS",?,?,?,1)
            ''', (year, month, inv_date, client_id, amount_ars, amount_usd, full_inv))
            inserted += 1

        con.commit()
        total_inserted += inserted
        total_skipped  += skipped

        # Summary per year
        summary = con.execute('''
            SELECT month, COUNT(*) as inv, ROUND(SUM(amount_local)/1e6,1) as ars_m, ROUND(SUM(amount_usd)/1e3,1) as usd_k
            FROM merlin_sales WHERE year=? AND entity="AR"
            GROUP BY month ORDER BY month
        ''', (year,)).fetchall()

        print(f'\n=== {year} ===')
        print(f'  Parsed: {inserted} | Skipped: {skipped}')
        total_ars = total_usd = 0
        for s in summary:
            print(f'  {s["month"]:>2}: {s["inv"]:>3} inv | ARS {s["ars_m"]:>7.1f}M | USD {s["usd_k"]:>6.1f}k')
            total_ars += s['ars_m']
            total_usd += s['usd_k']
        print(f'  TOTAL: ARS {total_ars:.1f}M | USD {total_usd:.1f}k')

    print(f'\nNew clients created: {new_clients}')
    print(f'Total inserted: {total_inserted} | Total skipped: {total_skipped}')
    con.close()

if __name__ == '__main__':
    run()
