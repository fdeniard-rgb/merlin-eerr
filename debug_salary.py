import pandas as pd
import os
import sys

path = r'e:\Unidades compartidas\ADMINISTRACION-RRHH\ADMINISTRACION\INFORMES CONTABLES\Tableros Financieros\Detalle Sueldos .xlsx'
output = r'e:\Unidades compartidas\ADMINISTRACION-RRHH\ADMINISTRACION\INFORMES CONTABLES\Tableros Financieros\debug_sheets.txt'

with open(output, 'w', encoding='utf-8') as f:
    if not os.path.exists(path):
        f.write(f"File not found: {path}")
        sys.exit()
    try:
        xl = pd.ExcelFile(path)
        f.write(f"Sheets: {xl.sheet_names}\n")
        for s in xl.sheet_names:
            df = pd.read_excel(path, sheet_name=s).head(5)
            f.write(f"\nSheet {s}:\n")
            f.write(df.to_string())
            f.write("\n")
    except Exception as e:
        f.write(f"Error: {e}")
