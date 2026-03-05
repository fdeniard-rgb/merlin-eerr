import os
import re
import pandas as pd
import PyPDF2
import json

# Mirroring logic from generar_dash_analisis.py
BASE_DIR = r'e:\Unidades compartidas\ADMINISTRACION-RRHH\ADMINISTRACION\INFORMES CONTABLES\Tableros Financieros'
MONTHS = ['ENERO', 'FEBRERO', 'MARZO', 'ABRIL', 'MAYO', 'JUNIO', 'JULIO', 'AGOSTO', 'SEPTIEMBRE', 'OCTUBRE', 'NOVIEMBRE', 'DICIEMBRE']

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
        # Clean anything else except digits and dot
        s = re.sub(r'[^\d.]', '', s)
        val = float(s)
        return -val if neg else val
    except:
        return 0.0

keys = {
    '4.1.1/00/00': 'ingresos_ord',
    '4.1.2/00/00': 'ingresos_ext',
    '4.2.0/00/00': 'gastos',
    '4.2.1/01/00': 'Impl',
    '4.2.1/02/00': 'I&D',
    '4.2.1/03/00': 'Admin',
    '4.2.1/04/00': 'Comerc',
    '4.2.1/07/00': 'Impst',
}
area_map = {'Impl':0, 'I&D':1, 'Admin':2, 'Comerc':3, 'Impst':4}

def extract_pdf(path):
    if not os.path.exists(path): return None
    d = {'ingresos': 0.0, 'gastos': 0.0, 'res': 0.0, 'areas_ppto': [0,0,0,0,0], 'det': {}}
    try:
        reader = PyPDF2.PdfReader(path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        
        lines = text.split('\n')
        for line in lines:
            for code, k in keys.items():
                if code in line:
                    idx = line.find(code)
                    prefix_text = line[:idx].strip()
                    parts = prefix_text.split()
                    if not parts: continue
                    val_str = parts[-1]
                    val = parse_num(val_str)
                    
                    if k == 'ingresos_ord': d['ingresos'] += abs(val)
                    elif k == 'ingresos_ext': d['ingresos'] += abs(val)
                    elif k == 'gastos': d['gastos'] = abs(val)
                    else: d['areas_ppto'][area_map[k]] = abs(val)
                    
                    # Store detail
                    sec = code.split('/')[1]
                    if sec == '00':
                        if '4.1.1' in code: sec = '00_1'
                        elif '4.1.2' in code: sec = '00_2'
                        else: sec = '00'
                    
                    if sec not in d['det']: d['det'][sec] = {}
                    # Try to get name from the rest of the line
                    name_part = line[idx+len(code):].strip()
                    if name_part.startswith('-'): name_part = name_part[1:].strip()
                    d['det'][sec][code] = {'name': name_part, 'val': abs(val)}
        d['res'] = d['ingresos'] - d['gastos']
        return d
    except Exception as e:
        print(f"Error {path}: {e}")
        return None

def diagnostic():
    print("--- 2025 PDF Check ---")
    found_2025 = 0
    for i, m in enumerate(MONTHS):
        path = os.path.join(BASE_DIR, f'{i+1}_{m}.pdf')
        if os.path.exists(path):
            d = extract_pdf(path)
            if d and d['gastos'] > 0:
                print(f"OK: {os.path.basename(path)} | Ingresos: {d['ingresos']:.0f} | Gastos: {d['gastos']:.0f}")
                found_2025 += 1
            else:
                print(f"FAIL Parsing: {os.path.basename(path)}")
        else:
            print(f"MISSING: {os.path.basename(path)}")
    
    print("\n--- 2026 PDF Check ---")
    path_2026 = os.path.join(BASE_DIR, '01-2026.pdf')
    if os.path.exists(path_2026):
        d = extract_pdf(path_2026)
        if d:
            print(f"OK: 01-2026.pdf | Ingresos: {d['ingresos']:.0f} | Gastos: {d['gastos']:.0f}")
        else:
            print("FAIL Parsing: 01-2026.pdf")
    else:
        print("MISSING: 01-2026.pdf")

if __name__ == "__main__":
    diagnostic()
