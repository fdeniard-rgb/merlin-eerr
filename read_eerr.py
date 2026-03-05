import openpyxl

f = r'E:\Mi unidad\ANTIGRAVITY-NOTEBOOKLM\EERR.xlsx'
wb = openpyxl.load_workbook(f, data_only=True)
print('SHEETS:', wb.sheetnames)

# Read 2025 sheet
target = None
for s in wb.sheetnames:
    if '2025' in s:
        target = s
        break

if target is None:
    print('No 2025 sheet found. Showing all sheets:')
    for s in wb.sheetnames:
        print(' -', s)
else:
    ws = wb[target]
    print(f'\n=== Sheet: {target} ({ws.max_row} rows x {ws.max_column} cols) ===\n')
    for i, row in enumerate(ws.iter_rows(min_row=1, max_row=ws.max_row, values_only=True)):
        if any(c is not None for c in row):
            print(f'Row {i+1}:', row)
