import pandas as pd
import os

file_path = r"E:\Mi unidad\ANTIGRAVITY-NOTEBOOKLM\PPTO.xlsx"
output_path = r"E:\Mi unidad\ANTIGRAVITY-NOTEBOOKLM\inspect_ppto.txt"

with open(output_path, 'w', encoding='utf-8') as f:
    try:
        xl = pd.ExcelFile(file_path)
        f.write(f"Sheets: {xl.sheet_names}\n\n")
        for sheet in xl.sheet_names:
            df = pd.read_excel(file_path, sheet_name=sheet, nrows=20)
            f.write(f"--- Sheet: {sheet} (Shape: {df.shape}) ---\n")
            f.write(df.to_string())
            f.write("\n\n")
    except Exception as e:
        f.write(f"Error: {e}")
