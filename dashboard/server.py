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

BASE  = Path(__file__).parent          # dashboard/
PDF_DIR = BASE.parent / 'datos'        # Tableros Financieros/datos/
DATA_JSON = BASE / 'data.json'

MONTHS_LONG = ['ENERO','FEBRERO','MARZO','ABRIL','MAYO','JUNIO',
               'JULIO','AGOSTO','SEPTIEMBRE','OCTUBRE','NOVIEMBRE','DICIEMBRE']
MONTHS_SHORT = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']

# Dolar BNA Billete Vendedor (Ultimo dia habil)
RATES_2025 = [1073.5, 1084.25, 1093.5, 1190, 1195, 1215, 1380, 1360, 1400, 1475, 1475, 1480]
RATE_2026_FALLBACK = 1465.0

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
                        if 'Servicios Prestados' in name2 or 'ORDINARIOS' in name2 or 'EXTRAORDINARIOS' in name2: 
                            continue
                        if val2 != 0:
                            if sec not in d['det']: d['det'][sec] = {}
                            d['det'][sec][code_full] = {'name': name2, 'val': val2}

        d['res'] = d['ingresos'] - d['gastos']
        return d
    except Exception as e:
        print(f"  [WARN] Error parsing {path}: {e}")
        return None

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
        'eeuu2026': {'ingresos':[0.0]*12, 'gastos':[0.0]*12}
    }
    if not os.path.exists(path): return result
    try:
        wb = openpyxl.load_workbook(path, data_only=True)
        # AR 2026
        if 'AR 2026' in wb.sheetnames:
            ws = wb['AR 2026']
            ppto_cols = [7, 11, 15, 19, 23, 27, 32, 36, 40, 44, 48, 52]
            rate_cols = [4, 8, 12, 16, 20, 24, 29, 33, 37, 41, 45, 49]
            for m in range(12):
                rv = ws.cell(row=4, column=rate_cols[m]).value
                result['rates_2026'][m] = safe_float(rv, RATE_2026_FALLBACK)
                result['ingresos'][m] = safe_float(ws.cell(row=6, column=ppto_cols[m]).value)
                result['gastos'][m] = abs(safe_float(ws.cell(row=9, column=ppto_cols[m]).value))
                result['resultado'][m] = result['ingresos'][m] - result['gastos'][m]
            
            result['det'] = {}
            for row in range(10, 85):
                code = ws.cell(row=row, column=1).value
                if code and isinstance(code, str) and '/' in code:
                    result['det'][code.strip()] = [abs(safe_float(ws.cell(row=row, column=c).value)) for c in ppto_cols]

            
            area_rows = [10, 18, 25, 42, 0, 55] ; tot_ppto_col = 57 # 0 is placeholder for Finan
            for i, row in enumerate(area_rows):
                if row == 0: continue
                result['areas'][i] = abs(safe_float(ws.cell(row=row, column=tot_ppto_col).value))

        if 'MX 2026' in wb.sheetnames:
            ws = wb['MX 2026']
            for m in range(12):
                c = 7 + m*4
                result['mx2026']['ingresos'][m] = abs(safe_float(ws.cell(row=7,column=c).value))
                result['mx2026']['gastos'][m] = abs(safe_float(ws.cell(row=8,column=c).value))
        if 'EEUU 2026' in wb.sheetnames:
            ws = wb['EEUU 2026']
            for m in range(12):
                c = 8 + m*6
                result['eeuu2026']['ingresos'][m] = abs(safe_float(ws.cell(row=6,column=c).value))
                result['eeuu2026']['gastos'][m] = abs(safe_float(ws.cell(row=9,column=c).value))
    except Exception as e: print(f"Error parse_ppto: {e}")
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
    # PPTO 2026
    ppto = parse_ppto_excel(str(PDF_DIR / 'PPTO.xlsx'))
    r26 = ppto['rates_2026']

    # ARG 2025
    ing25_ars=[]; gas25_ars=[]; det25={}
    for i, m_name in enumerate(MONTHS_LONG):
        d = extract_pdf(str(PDF_DIR / f'{i+1}_{m_name}.pdf'))
        if d:
            ing25_ars.append(d['ingresos']); gas25_ars.append(d['gastos'])
            for sec, codes in d['det'].items():
                if sec not in det25: det25[sec] = {}
                for code, info in codes.items():
                    if code not in det25[sec]: det25[sec][code] = {'name':info['name'],'vals_ars':[0.0]*12}
                    det25[sec][code]['vals_ars'][i] = info['val']
        else: ing25_ars.append(0); gas25_ars.append(0)

    # ARG 2026
    ing26_r_ars=[]; gas26_r_ars=[]; det26={}
    for i in range(12):
        d = extract_pdf(str(PDF_DIR / f'{str(i+1).zfill(2)}-2026.pdf'))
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

        'arg2026': build_country_entry('Argentina 2026', '<img src="https://flagcdn.com/w28/ar.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#6366f1', ing26_r_ars, gas26_r_ars, ppto['ingresos'], ppto['gastos'], det26, r26, ppto['areas']),
        'mx2026': build_country_entry('México 2026', '<img src="https://flagcdn.com/w28/mx.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#f59e0b', [0]*12, [0]*12, ppto['mx2026']['ingresos'], ppto['mx2026']['gastos'], {}, [1]*12),
        'eeuu2026': build_country_entry('EEUU 2026', '<img src="https://flagcdn.com/w28/us.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#ef4444', [0]*12, [0]*12, ppto['eeuu2026']['ingresos'], ppto['eeuu2026']['gastos'], {}, [1]*12),
        'rates': {'2025': RATES_2025, '2026': r26},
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

        # Area with highest budget deviation
        areas_real = d['areas']['real'] # Note: real is [0]*6 in currently server.py, need to fix
        areas_ppto = d['areas']['ppto']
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
        sys.path.append(str(PDF_DIR))
        import generar_dash_analisis
        data['mayores_2025'] = getattr(generar_dash_analisis, 'MAYORES_2025', {})
        data['mayores_2026'] = getattr(generar_dash_analisis, 'MAYORES_2026', {})
        data['salary_details'] = getattr(generar_dash_analisis, 'SALARY_DETAILS', {})
    except: pass

    return clean_json(data)

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs): super().__init__(*args, directory=str(BASE), **kwargs)
    def do_GET(self):
        if self.path in ['/refresh', '/api/refresh']:
            try:
                d = build_data()
                with open(DATA_JSON, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=2)
                self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers()
                self.wfile.write(json.dumps({'ok':True}).encode())
            except Exception as e:
                self.send_response(500); self.end_headers(); self.wfile.write(str(e).encode())
        else: super().do_GET()

if __name__ == '__main__':
    d = build_data()
    with open(DATA_JSON, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=2)
    server = HTTPServer(('127.0.0.1', 8765), Handler)
    print("Serving at http://127.0.0.1:8765")
    threading.Timer(1.0, lambda: webbrowser.open("http://127.0.0.1:8765/index.html")).start()
    server.serve_forever()
