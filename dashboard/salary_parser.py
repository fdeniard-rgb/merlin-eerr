"""Parse datos/AR/Detalle Sueldos.xlsx → salary_details table."""
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / 'datos'

MONTH_MAP = {
    'enero': 1, 'febrero': 2, 'marzo': 3, 'abril': 4,
    'mayo': 5, 'junio': 6, 'julio': 7, 'agosto': 8,
    'septiembre': 9, 'octubre': 10, 'noviembre': 11, 'diciembre': 12,
}

AREA_NAMES = {
    'ADM': 'Administración',
    'COM': 'Comercial',
    'DES': 'Desarrollo',
    'SOP': 'Soporte',
}

AREA_COLORS = {
    'ADM': '#1d4ed8',
    'COM': '#059669',
    'DES': '#7c3aed',
    'SOP': '#d97706',
}


def _parse_sheet(ws, year, month, country_code, valid_areas=None):
    """valid_areas: set of area codes to accept; None = use hardcoded AREA_NAMES."""
    accepted = valid_areas if valid_areas is not None else set(AREA_NAMES.keys())
    records = []
    current_account = None

    for row in ws.iter_rows(values_only=True):
        if not row:
            continue
        raw_acct = row[0]
        raw_name = row[1] if len(row) > 1 else None
        raw_area = row[2] if len(row) > 2 else None

        # Track current account code
        if raw_acct:
            s = str(raw_acct).strip()
            if s.startswith('4.'):
                current_account = s

        # Skip header / missing name
        if not raw_name:
            continue
        name = str(raw_name).strip()
        if name in ('Apellido y Nombre', 'codigo de cuenta'):
            continue

        # Only keep rows with a known area
        area = str(raw_area).strip().upper() if raw_area else ''
        if area not in accepted:
            continue

        def _f(v):
            try:
                return float(v) if v is not None else 0.0
            except (TypeError, ValueError):
                return 0.0

        bruto   = _f(row[3] if len(row) > 3 else None)
        no_rem1 = _f(row[4] if len(row) > 4 else None)
        extra   = _f(row[5] if len(row) > 5 else None)  # SAC / BONO / VAC
        no_rem2 = _f(row[6] if len(row) > 6 else None)

        total_no_rem = no_rem1 + no_rem2
        total = bruto + total_no_rem + extra

        records.append({
            'account_code': current_account or '',
            'year':         year,
            'month':        month,
            'employee_name': name,
            'area':          area,
            'country_code':  country_code,
            'amount_bruto':  bruto,
            'amount_no_rem': total_no_rem,
            'amount_sac':    extra,
            'amount_vac':    0.0,
            'amount_total':  total,
        })

    return records


def parse_ar_excel(filepath=None, valid_areas=None):
    try:
        import openpyxl
    except ImportError:
        print('[SalaryParser] openpyxl not installed')
        return []

    if filepath is None:
        filepath = DATA_DIR / 'AR' / 'Detalle Sueldos.xlsx'
    filepath = Path(filepath)
    if not filepath.exists():
        print(f'[SalaryParser] archivo no encontrado: {filepath}')
        return []

    wb = openpyxl.load_workbook(str(filepath), read_only=True, data_only=True)
    all_records = []
    for sheet_name in wb.sheetnames:
        parts = sheet_name.lower().strip().split()
        if len(parts) < 2:
            continue
        month = MONTH_MAP.get(parts[0])
        if not month:
            continue
        try:
            year = int(parts[1])
        except ValueError:
            continue
        ws = wb[sheet_name]
        recs = _parse_sheet(ws, year, month, 'AR', valid_areas=valid_areas)
        all_records.extend(recs)
    return all_records


def load_into_db(con, records):
    if not records:
        return 0
    # Clear by year/month/country and reload (amounts only)
    for (y, m) in {(r['year'], r['month']) for r in records}:
        con.execute("DELETE FROM salary_details WHERE year=? AND month=? AND country_code='AR'", (y, m))
    count = 0
    for r in records:
        con.execute(
            '''INSERT INTO salary_details
               (account_code, year, month, employee_name, area, country_code,
                amount_bruto, amount_no_rem, amount_sac, amount_vac, amount_total)
               VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
            (r['account_code'], r['year'], r['month'], r['employee_name'],
             r['area'], r['country_code'],
             r['amount_bruto'], r['amount_no_rem'], r['amount_sac'],
             r['amount_vac'], r['amount_total']),
        )
        count += 1
    # Auto-register new employees; preserve area/status of existing ones
    emp_latest_area = {}
    for r in records:
        emp_latest_area[r['employee_name']] = r['area']
    for name, area in emp_latest_area.items():
        con.execute(
            "INSERT INTO salary_employees (employee_name, country_code, is_active, area)"
            " VALUES (?, 'AR', 1, ?)"
            " ON CONFLICT(employee_name, country_code) DO UPDATE SET"
            "   area = CASE WHEN COALESCE(area, '') = '' THEN excluded.area ELSE area END",
            (name, area))
    con.commit()
    return count


def load_all(con):
    """Parse AR Excel and load into DB. Returns record count."""
    rows = con.execute("SELECT code FROM salary_areas WHERE country_code='AR'").fetchall()
    valid_areas = {r[0] for r in rows} if rows else None
    records = parse_ar_excel(valid_areas=valid_areas)
    n = load_into_db(con, records)
    print(f'[SalaryParser] {n} registros cargados en salary_details (áreas: {valid_areas})')
    return n
