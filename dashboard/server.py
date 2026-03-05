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
PDF_DIR = BASE.parent                  # Tableros Financieros/
DATA_JSON = BASE / 'data.json'

MONTHS_LONG = ['ENERO','FEBRERO','MARZO','ABRIL','MAYO','JUNIO',
               'JULIO','AGOSTO','SEPTIEMBRE','OCTUBRE','NOVIEMBRE','DICIEMBRE']
MONTHS_SHORT = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']

RATES_2025 = [1073.5, 1084.25, 1093.5, 1190, 1195, 1215, 1380, 1360, 1400, 1475, 1475, 1480]
RATE_2026   = 1465.0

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
    '4.2.1/07/00': 'Impst',
}
AREA_MAP = {'Impl':0, 'I&D':1, 'Admin':2, 'Comerc':3, 'Impst':4}

def extract_pdf(path):
    """Parse a monthly P&L PDF and return structured data."""
    import PyPDF2
    d = {'ingresos': 0.0, 'gastos': 0.0, 'res': 0.0,
         'areas': [0,0,0,0,0], 'det': {}}
    if not os.path.exists(path):
        return None
    try:
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join([p.extract_text() or '' for p in reader.pages])
        for line in text.split('\n'):
            for code, k in KEYS.items():
                if code in line:
                    idx = line.find(code)
                    parts = line[:idx].strip().split()
                    if not parts: continue
                    val = parse_num(parts[-1])
                    if k == 'ingresos_ord':
                        d['ingresos'] += abs(val)
                    elif k == 'ingresos_ext':
                        d['ingresos'] += abs(val)
                    elif k == 'gastos':
                        d['gastos'] = abs(val)
                    elif k in AREA_MAP:
                        d['areas'][AREA_MAP[k]] = abs(val)

            # Detail line items
            m_regex = re.search(r'(4\.[12]\.[1]\d?)/(\d{1,2})/(\d{1,2})', line)
            if m_regex:
                prefix = m_regex.group(1)
                sec_part = m_regex.group(2).zfill(2)
                sub = m_regex.group(3).zfill(2)
                code_full = f"{prefix}/{sec_part}/{sub}"
                if prefix == '4.1.1':
                    sec = '00_1'; is_detail = (sub != '00')
                elif prefix == '4.1.2':
                    sec = '00_2'; is_detail = not (sec_part=='00' and sub=='00')
                elif prefix == '4.2.1':
                    sec = sec_part; is_detail = (sub != '00')
                else:
                    is_detail = False
                if is_detail:
                    idx2 = line.find(code_full)
                    left = line[:idx2].strip().split()
                    if left:
                        val2 = parse_num(left[-1])
                        if prefix.startswith('4.1'): val2 = abs(val2)
                        name2 = ' '.join(left[:-1]).strip()
                        if 'Servicios Prestados' in name2: continue
                        if val2 != 0:
                            if sec not in d['det']: d['det'][sec] = {}
                            d['det'][sec][code_full] = {'name': name2, 'val': val2}

        d['res'] = d['ingresos'] - d['gastos']
        return d
    except Exception as e:
        print(f"  [WARN] Error parsing {path}: {e}")
        return None

# ──────────── PPTO Parsing ────────────
def parse_ppto_excel(path):
    """Parse PPTO.xlsx using openpyxl with known cell structure.
    AR 2026 sheet structure (1-based openpyxl):
      Row 3: Header (Cuenta, Denominación, ...)
      Row 6: 4.1.0/00/00 INGRESOS - col 5=Real USD Ene, col 7=Ppto USD Ene
        Pattern: Ppto USD = col 7 + (m * 4) for months 0-11
      Row 10: 4.2.0/00/00 GASTOS (or row 9 for 2026)  
      Area rows: Impl=11, I&D=18, Admin=25, Comerc=42, Impst=55
      Result row: 62
    """
    import openpyxl
    result = {
        'ingresos': [0.0]*12, 'gastos': [0.0]*12, 'resultado': [0.0]*12,
        'areas': [0.0]*5,
    }
    if not os.path.exists(path):
        print(f"  [WARN] PPTO not found: {path}")
        return result
    try:
        wb = openpyxl.load_workbook(path, data_only=True)
        
        # ── AR 2026 ──
        if 'AR 2026' in wb.sheetnames:
            ws = wb['AR 2026']
            print("  [PPTO] Reading AR 2026...")
            ppto_cols = [7, 11, 15, 19, 23, 27, 32, 36, 40, 44, 48, 52]
            rate_cols = [4, 8, 12, 16, 20, 24, 29, 33, 37, 41, 45, 49]
            
            # Extract rates for 2026 if available
            result['rates_2026'] = []
            for m in range(12):
                rc = rate_cols[m]
                rv = ws.cell(row=4, column=rc).value
                result['rates_2026'].append(float(rv) if isinstance(rv, (int, float)) else 1465.0)

            for m in range(12):
                pc = ppto_cols[m]
                # Row 6 = INGRESOS (4.1.0/00/00)
                v = ws.cell(row=6, column=pc).value
                result['ingresos'][m] += float(v) if isinstance(v, (int, float)) else 0.0
                # Row 9 = GASTOS ORDINARIOS (4.2.0/00/00)
                v = ws.cell(row=9, column=pc).value
                result['gastos'][m] += abs(float(v)) if isinstance(v, (int, float)) else 0.0
            
            # Area totals (total PPTO USD column = col 57 for AR 2026 with spacer)
            # Impl=10, I&D=18, Admin=25, Comerc=42, Impst=55
            area_rows = [10, 18, 25, 42, 55]  
            tot_ppto_col = 57
            for i, row in enumerate(area_rows):
                v = ws.cell(row=row, column=tot_ppto_col).value
                result['areas'][i] += abs(float(v)) if isinstance(v, (int, float)) else 0.0
            
            print(f"    AR Ing totals: {[round(x) for x in result['ingresos']]}")
            print(f"    AR Gas totals: {[round(x) for x in result['gastos']]}")
        
        # ── MX 2026 ──
        if 'MX 2026' in wb.sheetnames:
            ws = wb['MX 2026']
            print("  [PPTO] Reading MX 2026...")
            mx_res = {'ingresos': [0.0]*12, 'gastos': [0.0]*12}
            for m in range(12):
                ppto_col = 7 + m * 4
                v = ws.cell(row=7, column=ppto_col).value  # Row 7 for MX ingresos
                mx_res['ingresos'][m] = abs(float(v)) if isinstance(v, (int, float)) else 0.0
                v = ws.cell(row=8, column=ppto_col).value  # Row 8 for MX gastos
                mx_res['gastos'][m] = abs(float(v)) if isinstance(v, (int, float)) else 0.0
            result['mx2026'] = mx_res
        
        # ── EEUU 2026 ──
        if 'EEUU 2026' in wb.sheetnames:
            ws = wb['EEUU 2026']
            print("  [PPTO] Reading EEUU 2026...")
            us_res = {'ingresos': [0.0]*12, 'gastos': [0.0]*12}
            for m in range(12):
                ppto_col = 8 + m * 6  # EEUU has 6 cols per month
                v = ws.cell(row=6, column=ppto_col).value
                us_res['ingresos'][m] = abs(float(v)) if isinstance(v, (int, float)) else 0.0
                v = ws.cell(row=9, column=ppto_col).value
                us_res['gastos'][m] = abs(float(v)) if isinstance(v, (int, float)) else 0.0
            result['eeuu2026'] = us_res
        
        # Recalculate resultado for AR
        for m in range(12):
            result['resultado'][m] = result['ingresos'][m] - result['gastos'][m]
            
    except Exception as e:
        print(f"  [ERR] Error parsing PPTO: {e}")
        import traceback; traceback.print_exc()
    return result

# ──────────── Main Data Builder ────────────
def build_data():
    print("[Merlin] Building data from PDFs + PPTO.xlsx...")

    # ── 2025 Real from PDFs ──
    ing_2025 = []; gas_2025 = []; res_2025 = []; areas_2025 = [0,0,0,0,0]
    det_2025_r = {}
    for i, m_name in enumerate(MONTHS_LONG):
        path = PDF_DIR / f'{i+1}_{m_name}.pdf'
        print(f"  Reading {path.name}...", end=' ')
        d = extract_pdf(str(path))
        if d:
            rate = RATES_2025[i]
            ing_usd = round(d['ingresos'] / rate) if rate else 0
            gas_usd = round(d['gastos'] / rate) if rate else 0
            res_usd = round(d['res'] / rate) if rate else 0
            ing_2025.append(ing_usd)
            gas_2025.append(gas_usd)
            res_2025.append(res_usd)
            for j in range(5):
                areas_2025[j] += round(d['areas'][j] / rate) if rate else 0
            
            # Details (USD)
            for sec, codes in d.get('det', {}).items():
                if sec not in det_2025_r: det_2025_r[sec] = {}
                for code, info in codes.items():
                    if code not in det_2025_r[sec]: det_2025_r[sec][code] = {'name': info['name'], 'vals': [0]*12}
                    det_2025_r[sec][code]['vals'][i] = round(info['val'] / rate) if rate else 0
            
            print(f"OK (Ing: {ing_usd:,} USD, Gas: {gas_usd:,} USD)")
        else:
            ing_2025.append(0); gas_2025.append(0); res_2025.append(0)
            print("MISSING")

    # ── 2026 Presupuesto from PPTO.xlsx ──
    ppto_path = PDF_DIR / 'PPTO.xlsx'
    print(f"  Reading PPTO: {ppto_path.name}...")
    ppto = parse_ppto_excel(str(ppto_path))
    ing_2026_p = [round(v) for v in ppto['ingresos']]
    gas_2026_p = [round(v) for v in ppto['gastos']]
    res_2026_p = [round(v) for v in ppto['resultado']]
    areas_2026_p = [round(v) for v in ppto['areas']]

    # ── 2026 Real from PDFs ──
    ing_2026_r = []; gas_2026_r = []; res_2026_r = []; areas_2026_r = [0,0,0,0,0]
    det_2026_r = {} # { month: { sec: { code: {name, val} } } }
    
    ppto_rates = ppto.get('rates_2026', [RATE_2026]*12)
    
    for i in range(12):
        m_num = str(i+1).zfill(2)
        path = PDF_DIR / f'{m_num}-2026.pdf'
        d = extract_pdf(str(path))
        if d:
            rate = ppto_rates[i] if i < len(ppto_rates) else RATE_2026
            ing_usd = round(d['ingresos'] / rate) if rate else 0
            gas_usd = round(d['gastos'] / rate) if rate else 0
            res_usd = round(d['res'] / rate) if rate else 0
            ing_2026_r.append(ing_usd)
            gas_2026_r.append(gas_usd)
            res_2026_r.append(res_usd)
            for j in range(5):
                areas_2026_r[j] += round(d['areas'][j] / rate) if rate else 0
            
            # Details (USD)
            for sec, codes in d.get('det', {}).items():
                if sec not in det_2026_r: det_2026_r[sec] = {}
                for code, info in codes.items():
                    if code not in det_2026_r[sec]: det_2026_r[sec][code] = {'name': info['name'], 'vals': [0]*12}
                    det_2026_r[sec][code]['vals'][i] = round(info['val'] / rate) if rate else 0
            
            print(f"  {path.name}: OK (Ing: {ing_usd:,} USD - Rate: {rate})")
        else:
            ing_2026_r.append(0); gas_2026_r.append(0); res_2026_r.append(0)

    # ── Build output matching frontend format ──
    data = {
        'arg2025': {
            'ingresos': {'real': ing_2025, 'ppto': ing_2025},
            'gastos':   {'real': gas_2025, 'ppto': gas_2025},
            'resultado':{'real': res_2025, 'ppto': res_2025},
            'areas': {
                'labels': ['Implementación','I&D','Administración','Comercialización','Impuestos'],
                'real': areas_2025, 'ppto': areas_2025
            },
            'totals': {
                'ing_real': sum(ing_2025), 'ing_ppto': sum(ing_2025),
                'gas_real': sum(gas_2025), 'gas_ppto': sum(gas_2025),
                'res_real': sum(res_2025), 'res_ppto': sum(res_2025),
            },
            'label': '🇦🇷 Argentina 2025',
            'subtitle': 'Estado de Resultados Real (PDFs)',
            'color': '#10b981', 'flag': '🇦🇷',
            'details': det_2025_r
        },
        'arg2026': {
            'ingresos': {'real': ing_2026_r, 'ppto': ing_2026_p},
            'gastos':   {'real': gas_2026_r, 'ppto': gas_2026_p},
            'resultado':{'real': res_2026_r, 'ppto': res_2026_p},
            'areas': {
                'labels': ['Implementación','I&D','Administración','Comercialización','Impuestos'],
                'real': areas_2026_r, 'ppto': areas_2026_p
            },
            'totals': {
                'ing_real': sum(ing_2026_r), 'ing_ppto': sum(ing_2026_p),
                'gas_real': sum(gas_2026_r), 'gas_ppto': sum(gas_2026_p),
                'res_real': sum(res_2026_r), 'res_ppto': sum(res_2026_p),
            },
            'label': '🇦🇷 Argentina 2026',
            'subtitle': 'Real vs Presupuesto 2026',
            'color': '#6366f1', 'flag': '🇦🇷',
            'details': det_2026_r
        },
        'mx2026': {
            'ingresos': {'real': [0]*12, 'ppto': [round(x) for x in ppto.get('mx2026',{}).get('ingresos',[0]*12)]},
            'gastos':   {'real': [0]*12, 'ppto': [round(x) for x in ppto.get('mx2026',{}).get('gastos',[0]*12)]},
            'resultado':{'real': [0]*12, 'ppto': [round(p-g) for p,g in zip(ppto.get('mx2026',{}).get('ingresos',[0]*12), ppto.get('mx2026',{}).get('gastos',[0]*12))]},
            'areas': {
                'labels': ['Operación','Marketing','Admin','Comerc','Otros'],
                'real': [0]*5, 'ppto': [round(sum(ppto.get('mx2026',{}).get('gastos',[0]*12))/5)]*5
            },
            'totals': {
                'ing_ppto': sum(ppto.get('mx2026',{}).get('ingresos',[0]*12)),
                'gas_ppto': sum(ppto.get('mx2026',{}).get('gastos',[0]*12)),
                'res_ppto': sum(ppto.get('mx2026',{}).get('ingresos',[0]*12)) - sum(ppto.get('mx2026',{}).get('gastos',[0]*12)),
                'ing_real': 0, 'gas_real': 0, 'res_real': 0
            },
            'label': '🇲🇽 México 2026', 'subtitle': 'Presupuesto 2026', 'color': '#f59e0b', 'flag': '🇲🇽'
        },
        'eeuu2026': {
            'ingresos': {'real': [0]*12, 'ppto': [round(x) for x in ppto.get('eeuu2026',{}).get('ingresos',[0]*12)]},
            'gastos':   {'real': [0]*12, 'ppto': [round(x) for x in ppto.get('eeuu2026',{}).get('gastos',[0]*12)]},
            'resultado':{'real': [0]*12, 'ppto': [round(p-g) for p,g in zip(ppto.get('eeuu2026',{}).get('ingresos',[0]*12), ppto.get('eeuu2026',{}).get('gastos',[0]*12))]},
            'areas': {
                'labels': ['Operación','Marketing','Admin','Comerc','Otros'],
                'real': [0]*5, 'ppto': [round(sum(ppto.get('eeuu2026',{}).get('gastos',[0]*12))/5)]*5
            },
            'totals': {
                'ing_ppto': sum(ppto.get('eeuu2026',{}).get('ingresos',[0]*12)),
                'gas_ppto': sum(ppto.get('eeuu2026',{}).get('gastos',[0]*12)),
                'res_ppto': sum(ppto.get('eeuu2026',{}).get('ingresos',[0]*12)) - sum(ppto.get('eeuu2026',{}).get('gastos',[0]*12)),
                'ing_real': 0, 'gas_real': 0, 'res_real': 0
            },
            'label': '🇺🇸 EEUU 2026', 'subtitle': 'Presupuesto 2026', 'color': '#ef4444', 'flag': '🇺🇸'
        }
    }

    # Add Salary & Mayores if available
    try:
        sys.path.append(str(PDF_DIR))
        import generar_dash_analisis
        data['mayores_2025'] = getattr(generar_dash_analisis, 'MAYORES_2025', {})
        data['salary_details'] = getattr(generar_dash_analisis, 'SALARY_DETAILS', {})
    except Exception as e:
        print(f"  [WARN] Could not import details from generar_dash_analisis: {e}")

    # Clean NaN/Inf
    data = clean_json(data)

    try:
        tot_2025 = data['arg2025']['totals']
        tot_2026 = data['arg2026']['totals']
        print(f"\n  [RESULT] 2025: Ing={tot_2025['ing_real']:,} | Gas={tot_2025['gas_real']:,} | Res={tot_2025['res_real']:,}")
        print(f"  [RESULT] 2026 Real: Ing={tot_2026['ing_real']:,} | Gas={tot_2026['gas_real']:,}")
        print(f"  [RESULT] 2026 Ppto: Ing={tot_2026['ing_ppto']:,} | Gas={tot_2026['gas_ppto']:,}")
    except: pass

    return data

def clean_json(obj):
    if isinstance(obj, dict):
        return {str(k): clean_json(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [clean_json(v) for v in obj]
    elif isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return 0.0
    return obj

def save_data_json(data):
    with open(DATA_JSON, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"[OK] data.json saved ({DATA_JSON.stat().st_size:,} bytes)")

# ──────────── HTTP Server ────────────
class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(BASE), **kwargs)

    def do_GET(self):
        if self.path in ['/refresh', '/api/refresh']:
            self.handle_refresh()
        elif self.path in ['/refresh_detailed', '/api/refresh_detailed']:
            self.handle_refresh_detailed()
        else:
            super().do_GET()

    def do_POST(self):
        if self.path in ['/refresh', '/api/refresh']:
            self.handle_refresh()
        elif self.path in ['/refresh_detailed', '/api/refresh_detailed']:
            self.handle_refresh_detailed()

    def handle_refresh(self):
        try:
            data = build_data()
            save_data_json(data)
            body = json.dumps({'ok': True, 'message': 'Datos actualizados correctamente'}).encode()
            self.send_response(200)
        except Exception as e:
            body = json.dumps({'ok': False, 'error': str(e)}).encode()
            self.send_response(500)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', len(body))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)

    def handle_refresh_detailed(self):
        try:
            import subprocess
            script_path = PDF_DIR / 'generar_dash_analisis.py'
            print(f"[Merlin] Ejecutando reporte detallado: {script_path}")
            res = subprocess.run([sys.executable, str(script_path)], capture_output=True, text=True)
            if res.returncode == 0:
                body = json.dumps({'ok': True, 'message': 'Reporte detallado actualizado con éxito'}).encode()
            else:
                body = json.dumps({'ok': False, 'error': res.stderr}).encode()
            self.send_response(200)
        except Exception as e:
            body = json.dumps({'ok': False, 'error': str(e)}).encode()
            self.send_response(500)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', len(body))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass

PORT = 8765

if __name__ == '__main__':
    print(f"[Merlin Dashboard] Leyendo datos iniciales...")
    print(f"  PDF Dir: {PDF_DIR}")
    print(f"  PPTO: {PDF_DIR / 'PPTO.xlsx'}")
    try:
        data = build_data()
        save_data_json(data)
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback; traceback.print_exc()
        sys.exit(1)

    server = HTTPServer(('127.0.0.1', PORT), Handler)
    url = f'http://127.0.0.1:{PORT}/index.html'
    print(f"\n[Merlin Dashboard] Servidor en {url}")
    print(f"[Merlin Dashboard] Ctrl+C para detener")
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[Merlin Dashboard] Servidor detenido.")
