import openpyxl
path = r'e:\Unidades compartidas\ADMINISTRACION-RRHH\ADMINISTRACION\INFORMES CONTABLES\Tableros Financieros\PPTO.xlsx'
wb = openpyxl.load_workbook(path, data_only=True)
ws = wb['AR 2026']

# Check rows 5-12 at column 7 (Ene Ppto USD) and 32 (Jul Ppto USD)
print("=== Key rows at col 7 (Ene Ppto USD) and col 32 (Jul Ppto USD) ===")
for r in range(5, 15):
    v7 = ws.cell(row=r, column=7).value
    v32 = ws.cell(row=r, column=32).value
    v1 = ws.cell(row=r, column=1).value
    v2 = ws.cell(row=r, column=2).value
    print(f"  Row {r}: [{v1}] [{v2}]  col7={v7}  col32={v32}")

# Check row 62
v62_7 = ws.cell(row=62, column=7).value
v62_32 = ws.cell(row=62, column=32).value
v62_1 = ws.cell(row=62, column=1).value
print(f"\n  Row 62: [{v62_1}]  col7={v62_7}  col32={v62_32}")

# Total column 57
print(f"\n=== Total PPTO USD (col 57) ===")
for r in [6, 9, 10, 11, 18, 25, 42, 55, 62]:
    v = ws.cell(row=r, column=57).value
    v1 = ws.cell(row=r, column=1).value
    print(f"  Row {r}: [{v1}]  = {v}")
