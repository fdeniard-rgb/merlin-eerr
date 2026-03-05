import pandas as pd

file_path = r"E:\Mi unidad\ANTIGRAVITY-NOTEBOOKLM\Detalle Sueldos .xlsx"
output_path = r"E:\Mi unidad\ANTIGRAVITY-NOTEBOOKLM\excel_content.txt"
with open(output_path, 'w', encoding='utf-8') as f:
    try:
        xl = pd.ExcelFile(file_path)
        f.write(f"Sheets: {xl.sheet_names}\n")
        for sheet in xl.sheet_names:
            df = pd.read_excel(file_path, sheet_name=sheet)
            f.write(f"\n--- Sheet: {sheet} (Shape: {df.shape}) ---\n")
            f.write(df.dropna(how='all', axis=0).dropna(how='all', axis=1).to_string())
            f.write("\n")
    except Exception as e:
        f.write(f"Error: {e}\n")
