import openpyxl

f = r'E:\Mi unidad\ANTIGRAVITY-NOTEBOOKLM\EERR.xlsx'
wb = openpyxl.load_workbook(f, data_only=True)
print('SHEETS:', wb.sheetnames)

targets = ['ARG 2026', 'MX 2026', 'EEUU 2026']

for tgt in targets:
    if tgt not in wb.sheetnames:
        print(f'\nSheet NOT FOUND: {tgt}')
        continue
    ws = wb[tgt]
    print(f'\n\n{"="*70}')
    print(f'=== Sheet: {tgt} ({ws.max_row} rows x {ws.max_column} cols) ===')
    print(f'{"="*70}')
    for i, row in enumerate(ws.iter_rows(min_row=1, max_row=min(80, ws.max_row), values_only=True)):
        if any(c is not None for c in row):
            print(f'Row {i+1}: {row}')
