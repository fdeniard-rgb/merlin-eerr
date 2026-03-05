import pandas as pd
import os
import re

BASE_DIR = r'e:\Unidades compartidas\ADMINISTRACION-RRHH\ADMINISTRACION\INFORMES CONTABLES\Tableros Financieros'

def test_salary():
    path = os.path.join(BASE_DIR, 'Detalle Sueldos.xlsx')
    if not os.path.exists(path):
        print("Sueldos file not found")
        return
    xl = pd.ExcelFile(path)
    print("Sheets in Sueldos:", xl.sheet_names)
    for sheet_name in xl.sheet_names:
        print(f"\n--- Testing sheet: {sheet_name}")
        df = pd.read_excel(path, sheet_name=sheet_name)
        print("First 5 rows (raw):")
        print(df.head(5))
        
        header_row_idx = -1
        for i, row in df.iterrows():
            if any(str(v).lower() == 'codigo de cuenta' for v in row.values):
                header_row_idx = i
                break
        
        if header_row_idx == -1:
            print("HEADER 'codigo de cuenta' NOT FOUND in this sheet")
        else:
            print(f"Header found at row {header_row_idx}")

def test_ppto():
    path = os.path.join(BASE_DIR, 'PPTO.xlsx')
    if not os.path.exists(path):
        print("PPTO file not found")
        return
    xl = pd.ExcelFile(path)
    print("\nSheets in PPTO:", xl.sheet_names)
    for sheet in ['AR 2026', 'MX 2026', 'EEUU 2026']:
        if sheet not in xl.sheet_names:
            print(f"Sheet {sheet} not found")
            continue
        df = pd.read_excel(path, sheet_name=sheet, header=None)
        header_row = -1
        for r in range(min(12, len(df))):
            if 'Cuenta' in str(df.iloc[r, 0]):
                header_row = r
                break
        if header_row == -1:
            print(f"HEADER 'Cuenta' NOT FOUND in sheet {sheet}")
        else:
            print(f"Header for {sheet} found at row {header_row}")
            if sheet in ['AR 2026', 'MX 2026', 'EEUU 2026']:
                print(f"\nRow data with indices for {sheet}:")
                row_data = df.iloc[header_row + 2] 
                for i, v in enumerate(row_data):
                    if i < 20: # Just first 20 columns to keep it clean
                        print(f"[{i}] {v}")


def parse_num(s):
    if not s or str(s) == 'nan': return 0
    try:
        s = str(s).replace('.', '').replace(',', '.')
        return float(s)
    except: return 0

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

def test_pdf():
    import PyPDF2
    path = os.path.join(BASE_DIR, '01-2026.pdf')
    if not os.path.exists(path):
        print("\n01-2026.pdf NOT FOUND")
        return
    print(f"\n--- Testing PDF: {path}")
    d = {'ingresos': 0.0, 'gastos': 0.0, 'res': 0.0, 'areas_ppto': [0,0,0,0,0], 'det': {}}
    try:
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join([p.extract_text() for p in reader.pages])
        found_any = False
        for line in text.split('\n'):
            for code, k in keys.items():
                if code in line:
                    idx = line.find(code)
                    val_str = line[:idx].strip().split()[-1]
                    val = parse_num(val_str)
                    print(f"Match: {code} -> {k} | Row: {line[:50]}... | Val: {val}")
                    if k == 'ingresos_ord': d['ingresos'] += abs(val)
                    elif k == 'ingresos_ext': d['ingresos'] += abs(val)
                    elif k == 'gastos': d['gastos'] = val
                    else: d['areas_ppto'][area_map[k]] += val
                    found_any = True
        print("Final PDF test result:", d)
    except Exception as e:
        print(f"Error testing PDF: {e}")

if __name__ == "__main__":
    test_salary()
    test_ppto()
    test_pdf()
