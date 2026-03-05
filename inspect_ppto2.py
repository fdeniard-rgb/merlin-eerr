import pandas as pd
path = r'e:\Unidades compartidas\ADMINISTRACION-RRHH\ADMINISTRACION\INFORMES CONTABLES\Tableros Financieros\PPTO.xlsx'
xl = pd.ExcelFile(path)
print('Sheets:', xl.sheet_names)
for sheet in ['AR 2026', 'MX 2026', 'EEUU 2026']:
    if sheet in xl.sheet_names:
        df = pd.read_excel(path, sheet_name=sheet, header=None)
        print(f'\n=== {sheet} === Shape: {df.shape}')
        for r in range(min(12, len(df))):
            row_vals = [str(df.iloc[r, c])[:30] for c in range(min(10, df.shape[1]))]
            print(f'  Row {r}: {row_vals}')
        for r in range(12, min(20, len(df))):
            row_vals = [str(df.iloc[r, c])[:30] for c in range(min(10, df.shape[1]))]
            print(f'  Row {r}: {row_vals}')
