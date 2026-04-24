#!/usr/bin/env python3
"""
Servidor local para el Dashboard EERR de Merlin Data Quality.
Fuentes de datos:
  - 2025 Real: PDFs mensuales (1_ENERO.pdf … 12_DICIEMBRE.pdf)
  - 2026 Real: PDFs mensuales (01-2026.pdf … 12-2026.pdf)
  - 2026 Presupuesto: PPTO.xlsx
  - Detalle Sueldos: Detalle Sueldos.xlsx
"""
import json, os, sys, webbrowser, threading, re, math
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

BASE  = Path(__file__).parent          # dashboard/
PDF_DIR = BASE.parent / 'datos'        # Tableros Financieros/datos/
DATA_JSON = BASE / 'data.json'

MONTHS_LONG = ['ENERO','FEBRERO','MARZO','ABRIL','MAYO','JUNIO',
               'JULIO','AGOSTO','SEPTIEMBRE','OCTUBRE','NOVIEMBRE','DICIEMBRE']
MONTHS_SHORT = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']

# Dolar BNA Billete Vendedor — último día hábil de cada mes
# 2024: crawling peg ~2% mensual desde base dic-2023 ~808
RATES_2024 = [824.0, 840.0, 857.0, 875.0, 893.0, 911.0, 929.0, 948.0, 967.0, 987.0, 1007.0, 1064.0]
# 2025: crawling peg hasta abr, luego banda flotante (salto jul)
RATES_2025 = [1073.5, 1084.25, 1093.5, 1190.0, 1195.0, 1215.0, 1380.0, 1360.0, 1400.0, 1475.0, 1475.0, 1480.0]
# 2026: completar con los valores reales del BNA cada fin de mes
RATES_2026_ACTUAL = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
RATE_2026_FALLBACK = 1500.0

# IPC INDEC — variación mensual (%)
IPC_2024 = [20.6, 13.2, 11.0, 8.8, 4.2, 4.6, 4.0, 4.2, 3.5, 2.4, 2.4, 2.7]
IPC_2025 = [2.3,  2.4,  3.7,  3.3, 3.3, 3.7, 2.7, 2.5, 3.5, 2.9, 2.4, 2.7]
IPC_2026 = [2.2,  2.4,  3.7,  0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]  # completar mensualmente

# ──────────── PDF Parsing ────────────
def parse_num(s):
    if not s or str(s) == 'nan': return 0.0
    try:
        s = str(s).strip()
        neg = False
        if '(' in s and ')' in s:
            neg = True
            s = s.replace('(', '').replace(')', '')
        if s.startswith('-'):
            neg = True
            s = s[1:]
        s = s.replace('.', '').replace(',', '.')
        s = re.sub(r'[^\d.]', '', s)
        val = float(s)
        return -val if neg else val
    except:
        return 0.0

KEYS = {
    '4.1.1/00/00': 'ingresos_ord',
    '4.1.2/00/00': 'ingresos_ext',
    '4.2.0/00/00': 'gastos',
    '4.2.1/01/00': 'Impl',
    '4.2.1/02/00': 'I&D',
    '4.2.1/03/00': 'Admin',
    '4.2.1/04/00': 'Comerc',
    '4.2.1/05/00': 'Finan',
    '4.2.1/07/00': 'Impst',
}
AREA_MAP = {'Impl':0, 'I&D':1, 'Admin':2, 'Comerc':3, 'Finan':4, 'Impst':5}

def extract_pdf(path):
    """Parse a monthly P&L PDF and return structured data in ARS."""
    import PyPDF2
    d = {'ingresos': 0.0, 'gastos': 0.0, 'res': 0.0,
         'areas': [0.0]*6, 'det': {}}
    if not os.path.exists(path):
        return None
    try:
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join([p.extract_text() or '' for p in reader.pages])
        for line in text.split('\n'):
            # Match Section Totals (4.1.1/00/00, 4.1.2/00/00, 4.2.1/00/00)
            for code, k in KEYS.items():
                if code in line:
                    idx = line.find(code)
                    parts = line[:idx].strip().split()
                    if not parts: continue
                    val = parse_num(parts[-1])
                    if k == 'ingresos_ord' or k == 'ingresos_ext':
                        d['ingresos'] += abs(val)
                    elif k == 'gastos':
                        d['gastos'] = abs(val)
                    elif k in AREA_MAP:
                        d['areas'][AREA_MAP[k]] = abs(val)

            # Match Detail line items (e.g. 4.1.2/04/00)
            m_regex = re.search(r'(4\.[12]\.[12]\d?)/(\d{1,2})/(\d{1,2})', line)
            if m_regex:
                prefix = m_regex.group(1)
                sec_part = m_regex.group(2).zfill(2)
                sub = m_regex.group(3).zfill(2)
                code_full = f"{prefix}/{sec_part}/{sub}"
                
                is_detail = False
                if prefix == '4.1.1' and sub != '00':
                    sec = '00_1'; is_detail = True
                elif prefix == '4.1.2' and sec_part != '00':
                    sec = '00_2'; is_detail = True
                elif prefix == '4.2.1' and sub != '00':
                    sec = sec_part; is_detail = True
                
                if is_detail:
                    idx2 = line.find(code_full)
                    left = line[:idx2].strip().split()
                    if left:
                        val2 = parse_num(left[-1])
                        if prefix.startswith('4.1'): val2 = abs(val2)
                        name2 = ' '.join(left[:-1]).strip()
                        if 'Servicios Prestados' in name2: 
                            continue
                        if val2 != 0:
                            if sec not in d['det']: d['det'][sec] = {}
                            d['det'][sec][code_full] = {'name': name2, 'val': val2}

        d['res'] = d['ingresos'] - d['gastos']
        return d
    except Exception as e:
        print(f"  [WARN] Error parsing {path}: {e}")
        return None

def parse_mayores_account(path, account_code, exclude_keywords=None):
    """
    Parse a Mayores PDF and return the net income for an account,
    excluding entries whose description matches any keyword in exclude_keywords.
    Returns the last running credit-saldo tracked across non-excluded entries.
    """
    import PyPDF2
    if exclude_keywords is None:
        exclude_keywords = []
    if not os.path.exists(path):
        return None
    try:
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join([p.extract_text() or '' for p in reader.pages])
        lines = text.split('\n')
        date_re = re.compile(r'^\d{2}/\d{2}/\d{2}\s')
        in_account = False
        last_clean_saldo = None
        for line in lines:
            if not in_account:
                if account_code in line and 'Total de la cuenta' not in line:
                    in_account = True
                continue
            if 'Total de la cuenta' in line and account_code in line:
                break
            if not date_re.match(line):
                continue
            if any(kw.lower() in line.lower() for kw in exclude_keywords):
                continue
            # Running saldo shown as (number) — credit balance = income
            m = re.search(r'\(([\d.]+,\d{2})\)', line)
            if m:
                last_clean_saldo = parse_num(m.group(1))
        return last_clean_saldo
    except Exception as e:
        print(f"  [WARN] parse_mayores_account {path}: {e}")
        return None

MONTHS_ES = [m.title() for m in MONTHS_LONG]
_NUM_PAT = r'\d{1,3}(?:\.\d{3})*,\d{2}'
# Handles both credit accounts (balance in parens) and debit accounts (plain balance)
_TXN_RE  = re.compile(rf'^(\d{{2}}/\d{{2}}/\d{{2}})\s+(\S+)\s+(.+?)\s+({_NUM_PAT})\s+\(?{_NUM_PAT}\)?')

def parse_mayores_transactions(path, account_code):
    """Return list of {date, ref, desc, amount} journal entries for account in a Mayores PDF."""
    import PyPDF2
    if not os.path.exists(path):
        return []
    try:
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join(p.extract_text() or '' for p in reader.pages)
        in_account = False
        entries = []
        for line in text.split('\n'):
            if not in_account:
                if account_code in line and 'Total de la cuenta' not in line:
                    in_account = True
                continue
            if 'Total de la cuenta' in line:
                break
            m = _TXN_RE.match(line.strip())
            if m:
                entries.append({
                    'date': m.group(1), 'ref': m.group(2),
                    'desc': m.group(3).strip(), 'amount': parse_num(m.group(4))
                })
        return entries
    except Exception as e:
        print(f"  [WARN] parse_mayores_transactions {path}: {e}")
        return []

def parse_sueldos_detail(xlsx_path, account_code, year, month_idx):
    """Return list of {name, bruto, no_rem, sac, vac, total} for salary account from Excel."""
    import openpyxl
    if not os.path.exists(xlsx_path):
        return []
    try:
        wb = openpyxl.load_workbook(xlsx_path, data_only=True)
        sheet_name = f"{MONTHS_ES[month_idx]} {year}"
        if sheet_name not in wb.sheetnames:
            return []
        ws = wb[sheet_name]
        code_clean = account_code.strip()
        entries = []
        for row in ws.iter_rows(values_only=True):
            if str(row[0] or '').strip() != code_clean:
                continue
            name = row[1]
            if not name or not isinstance(name, str):
                continue
            bruto  = float(row[3] or 0)
            no_rem = float(row[4] or 0)
            sac    = float(row[5] or 0)
            vac    = float(row[6] or 0)
            if bruto == 0:
                continue
            entries.append({'name': name, 'bruto': bruto, 'no_rem': no_rem,
                            'sac': sac, 'vac': vac, 'total': bruto + no_rem + sac + vac})
        return entries
    except Exception as e:
        print(f"  [WARN] parse_sueldos_detail: {e}")
        return []

def safe_float(v, default=0.0):
    if v is None: return default
    if isinstance(v, (int, float)): return float(v)
    try: return float(v)
    except: return default

def parse_ppto_excel(path):
    import openpyxl
    result = {
        'ingresos': [0.0]*12, 'gastos': [0.0]*12, 'resultado': [0.0]*12,
        'areas': [0.0]*6, 'rates_2026': [RATE_2026_FALLBACK]*12,
        'mx2026': {'ingresos':[0.0]*12, 'gastos':[0.0]*12},
        'eeuu2026': {'ingresos':[0.0]*12, 'gastos':[0.0]*12},
        'det': {}
    }
    if not os.path.exists(path): return result
    try:
        wb = openpyxl.load_workbook(path, data_only=True)
        if 'AR 2026' not in wb.sheetnames: return result
        ws = wb['AR 2026']

        # Column layout (PPTO-2026-AR.xlsx):
        # Each month: Real$=N, RealUSD=N+1, Ppto$=N+2, PptoUSD=N+3
        # Months 1-6:  starts at cols 4,8,12,16,20,24
        # Months 7-12: starts at cols 29,33,37,41,45,49 (col 28 is spacer)
        ppto_usd_cols = [7,  11, 15, 19, 23, 27, 32, 36, 40, 44, 48, 52]
        tc_ppto_cols  = [6,  10, 14, 18, 22, 26, 31, 35, 39, 43, 47, 51]
        tot_col = 57  # Total PPTO 2026 USD column

        # Exchange rates (Ppto TC, row 4)
        for m, c in enumerate(tc_ppto_cols):
            rv = ws.cell(row=4, column=c).value
            result['rates_2026'][m] = safe_float(rv, RATE_2026_FALLBACK)

        # Ingresos ppto USD (row 6 = 4.1.0/00/00)
        for m, c in enumerate(ppto_usd_cols):
            result['ingresos'][m] = safe_float(ws.cell(row=6, column=c).value)

        # Area definitions: (total_row, area_idx, sub_rows_range)
        # Some totals have #REF! → fall back to summing sub-rows
        area_def = [
            (10, 0, range(11, 18)),   # Implementación
            (18, 1, range(19, 25)),   # I&D
            (25, 2, range(26, 42)),   # Administración
            (42, 3, range(43, 50)),   # Comercialización
            (50, 4, range(51, 55)),   # Financieros
            (55, 5, range(56, 61)),   # Impuestos
        ]

        def cell_usd(r, c):
            v = ws.cell(row=r, column=c).value
            if v is None or (isinstance(v, str) and v.startswith('#')): return None
            return safe_float(v)

        # Gastos ppto USD: sum areas, fallback to sub-rows on #REF!
        for m, c in enumerate(ppto_usd_cols):
            total_gas = 0.0
            for area_row, _, subs in area_def:
                v = cell_usd(area_row, c)
                if v is None:
                    v = sum(safe_float(ws.cell(row=sr, column=c).value) for sr in subs)
                total_gas += v
            result['gastos'][m] = total_gas

        result['resultado'] = [i - g for i, g in zip(result['ingresos'], result['gastos'])]

        # Area yearly totals for donut chart
        for area_row, area_idx, subs in area_def:
            v = cell_usd(area_row, tot_col)
            if v is None:
                v = sum(safe_float(ws.cell(row=sr, column=tot_col).value) for sr in subs)
            result['areas'][area_idx] = abs(v)

        # Detail rows for breakdown
        for row in ws.iter_rows(min_row=6, max_row=100):
            code = row[0].value
            if code and isinstance(code, str) and '/' in code.strip():
                code_clean = code.strip()
                vals = [safe_float(ws.cell(row=row[0].row, column=c).value) for c in ppto_usd_cols]
                result['det'][code_clean] = vals

    except Exception as e:
        print(f"Error parse_ppto: {e}")
    return result

def clean_json(obj):
    if isinstance(obj, dict): return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [clean_json(v) for v in obj]
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj): return 0.0
        return obj
    return obj

def build_data():
    print("[Merlin] Building data...")
    # PPTO 2026 — nuevo archivo PPTO-2026-AR.xlsx
    ppto = parse_ppto_excel(str(PDF_DIR / 'PPTO-2026-AR.xlsx'))
    r26 = ppto['rates_2026']

    # ARG 2025 — archivos MM-2025-BP.pdf
    ing25_ars=[]; gas25_ars=[]; det25={}
    for i in range(12):
        d = extract_pdf(str(PDF_DIR / f'{str(i+1).zfill(2)}-2025-BP.pdf'))
        if d:
            ing25_ars.append(d['ingresos']); gas25_ars.append(d['gastos'])
            for sec, codes in d['det'].items():
                if sec not in det25: det25[sec] = {}
                for code, info in codes.items():
                    if code not in det25[sec]: det25[sec][code] = {'name':info['name'],'vals_ars':[0.0]*12}
                    det25[sec][code]['vals_ars'][i] = info['val']
        else: ing25_ars.append(0); gas25_ars.append(0)

    # Override 2025: usar Mayores para excluir asientos "Servicios a devengar" de 4.1.1/01/01
    for i in range(12):
        _may_path = str(PDF_DIR / f'{str(i+1).zfill(2)}-2025-Mayores.pdf')
        _adj = parse_mayores_account(_may_path, '4.1.1/01/01', ['devengar'])
        if _adj is not None and '00_1' in det25 and '4.1.1/01/01' in det25['00_1']:
            _old = det25['00_1']['4.1.1/01/01']['vals_ars'][i]
            if abs(_old - _adj) > 1:
                det25['00_1']['4.1.1/01/01']['vals_ars'][i] = _adj
                ing25_ars[i] = ing25_ars[i] - _old + _adj
                print(f"  [2025 M{i+1:02d}] 4.1.1/01/01: {_old:>18,.0f} -> {_adj:>18,.0f} ARS (diff {_adj-_old:+,.0f})")

    # ARG 2026 — archivos MM-2026-BP.pdf
    # Para la conversión ARS→USD usamos BNA billete vendedor real cuando está disponible
    r26_bna = [RATES_2026_ACTUAL[i] if RATES_2026_ACTUAL[i] > 0 else r26[i] for i in range(12)]
    ing26_r_ars=[]; gas26_r_ars=[]; det26={}
    for i in range(12):
        d = extract_pdf(str(PDF_DIR / f'{str(i+1).zfill(2)}-2026-BP.pdf'))
        if d:
            ing26_r_ars.append(d['ingresos']); gas26_r_ars.append(d['gastos'])
            for sec, codes in d['det'].items():
                if sec not in det26: det26[sec] = {}
                for code, info in codes.items():
                    if code not in det26[sec]: det26[sec][code] = {'name':info['name'],'vals_ars':[0.0]*12}
                    det26[sec][code]['vals_ars'][i] = info['val']
        else: ing26_r_ars.append(0); gas26_r_ars.append(0)

    # Process into JSON structure
    def build_country_entry(label, flag, color, ing_r, gas_r, ing_p, gas_p, details, rates, areas=None):
        def to_usd(arr, rr): return [round(v/r) if (v and r) else 0 for v,r in zip(arr, rr)]
        ing_r_usd = to_usd(ing_r, rates); gas_r_usd = to_usd(gas_r, rates)
        # For details USD
        for sec in details:
            for code in details[sec]:
                details[sec][code]['vals'] = to_usd(details[sec][code]['vals_ars'], rates)
        
        return {
            'label': label, 'flag': flag, 'color': color,
            'ingresos': {'real_ars': ing_r, 'real': ing_r_usd, 'ppto': ing_p},
            'gastos': {'real_ars': gas_r, 'real': gas_r_usd, 'ppto': gas_p},
            'resultado': {'real': [i-g for i,g in zip(ing_r_usd, gas_r_usd)], 'ppto': [i-g for i,g in zip(ing_p, gas_p)]},
            'details': details,
            'areas': {'labels': ['Implementación','I&D','Administración','Comercialización','Financieros','Impuestos'], 'ppto': areas or [0]*6, 'real': [0]*6},
            'totals': {'ing_real': sum(ing_r_usd), 'gas_real': sum(gas_r_usd), 'res_real': sum(ing_r_usd)-sum(gas_r_usd), 'ing_ppto': sum(ing_p), 'gas_ppto': sum(gas_p), 'res_ppto': sum(ing_p)-sum(gas_p)}
        }

    data = {
        'ppto_2026': ppto.get('det', {}),
        'arg2025': build_country_entry('Argentina 2025', '<img src="https://flagcdn.com/w28/ar.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#10b981', ing25_ars, gas25_ars, [round(x/r) for x,r in zip(ing25_ars, RATES_2025)], [round(x/r) for x,r in zip(gas25_ars, RATES_2025)], det25, RATES_2025),

        'arg2026': build_country_entry('Argentina 2026', '<img src="https://flagcdn.com/w28/ar.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#6366f1', ing26_r_ars, gas26_r_ars, ppto['ingresos'], ppto['gastos'], det26, r26_bna, ppto['areas']),
        'mx2026': build_country_entry('México 2026', '<img src="https://flagcdn.com/w28/mx.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#f59e0b', [0]*12, [0]*12, ppto['mx2026']['ingresos'], ppto['mx2026']['gastos'], {}, [1]*12),
        'eeuu2026': build_country_entry('EEUU 2026', '<img src="https://flagcdn.com/w28/us.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#ef4444', [0]*12, [0]*12, ppto['eeuu2026']['ingresos'], ppto['eeuu2026']['gastos'], {}, [1]*12),
        'rates': {'2024': RATES_2024, '2025': RATES_2025, '2026': r26},
        'ipc':   {'2024': IPC_2024,   '2025': IPC_2025,   '2026': IPC_2026},
        'insights': []
    }

    # --- Insight Generation ---
    def generate_insights(c_id):
        ins = []
        d = data[c_id]
        ing = d['ingresos']['real']
        gas = d['gastos']['real']
        valid_m = [i for i, v in enumerate(gas) if v > 0]
        if not valid_m: return []
        
        last_m = valid_m[-1]
        if last_m > 0:
            prev_m = last_m - 1
            mom_gas = (gas[last_m] - gas[prev_m]) / gas[prev_m] if gas[prev_m] > 0 else 0
            color = "red" if mom_gas > 0.1 else ("yellow" if mom_gas >= 0 else "green")
            trend = "incremento" if mom_gas >= 0 else "reducción"
            m_name = MONTHS_SHORT[last_m]
            ins.append({
                'text': f"Variación de Gastos MoM ({m_name}): {trend} del {abs(mom_gas)*100:.1f}%",
                'type': color,
                'detail': f"Comparado con {MONTHS_SHORT[prev_m]}"
            })

        # Calculate real areas from details if available
        if d['details']:
            real_areas = [0.0]*6
            area_to_idx = {'01':0, '02':1, '03':2, '04':3, '05':4, '07':5}
            for sec, codes in d['details'].items():
                if sec in area_to_idx:
                    idx = area_to_idx[sec]
                    for code, info in codes.items():
                        real_areas[idx] += sum(info['vals'])
            d['areas']['real_ytd'] = real_areas

        top_ing_m = valid_m[ing.index(max([ing[i] for i in valid_m]))]
        ins.append({
            'text': f"Mes de máximos ingresos: {MONTHS_LONG[top_ing_m]} ({max(ing):,.0f} USD)",
            'type': "blue"
        })
        
        return ins

    data['insights'] = {
        'arg2025': generate_insights('arg2025'),
        'arg2026': generate_insights('arg2026')
    }

    try:
        sys.path.append(str(BASE.parent))
        import generar_dash_analisis
        data['mayores_2025'] = getattr(generar_dash_analisis, 'MAYORES_2025', {})
        data['mayores_2026'] = getattr(generar_dash_analisis, 'MAYORES_2026', {})
        data['salary_details'] = getattr(generar_dash_analisis, 'SALARY_DETAILS', {})
    except Exception as e:
        print(f"Error importing generar_dash_analisis: {e}")

    return clean_json(data)

class Handler(SimpleHTTPRequestHandler):
    pass
    def do_GET(self):
        if self.path in ['/refresh', '/api/refresh']:
            try:
                d = build_data()
                with open(DATA_JSON, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=2)
                self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers()
                self.wfile.write(json.dumps({'ok':True}).encode())
            except Exception as e:
                self.send_response(500); self.end_headers(); self.wfile.write(str(e).encode())
        elif self.path.startswith('/txns'):
            try:
                params = parse_qs(urlparse(self.path).query)
                year    = params.get('year',    ['2025'])[0]
                account = params.get('account', [''])[0]
                from_m  = int(params.get('from', ['0'])[0])
                to_m    = int(params.get('to',  ['11'])[0])
                is_salary = bool(re.match(r'4\.2\.1/\d+/01$', account.strip()))
                sueldos_path = str(PDF_DIR / 'Detalle Sueldos.xlsx')
                result = {}
                for mi in range(from_m, to_m + 1):
                    mm = str(mi + 1).zfill(2)
                    if is_salary:
                        entries = parse_sueldos_detail(sueldos_path, account, year, mi)
                    else:
                        entries = parse_mayores_transactions(str(PDF_DIR / f'{mm}-{year}-Mayores.pdf'), account)
                    if entries:
                        result[str(mi)] = entries
                resp = json.dumps({'ok': True, 'is_salary': is_salary, 'data': result}, ensure_ascii=False)
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(resp.encode('utf-8'))
            except Exception as e:
                self.send_response(500); self.end_headers(); self.wfile.write(str(e).encode())
        else: super().do_GET()

if __name__ == '__main__':
    d = build_data()
    with open(DATA_JSON, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=2)
    # Serve from merlin-eerr root instead of dashboard/
    server_dir = str(BASE.parent)
    server = HTTPServer(('127.0.0.1', 8765), lambda *args, **kwargs: Handler(*args, directory=server_dir, **kwargs))
    print(f"Serving at http://127.0.0.1:8765")
    print(f"Main Dashboard: http://127.0.0.1:8765/dashboard/index.html")
    print(f"Analysis Dashboard: http://127.0.0.1:8765/dashboard_analisis.html")
    threading.Timer(1.0, lambda: webbrowser.open("http://127.0.0.1:8765/dashboard/index.html")).start()
    server.serve_forever()
