#!/usr/bin/env python3
"""
Deduplicate merlin_clients:
  - Reassign merlin_sales.client_id from duplicate → canonical
  - Delete duplicate client rows
  - Optionally rename canonical to cleanest version

Run from project root: python dedup_clients.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'dashboard'))
import db as DB

# keep_id → [duplicate_ids_to_merge, ...]
# canonical name comes from the keep_id row unless RENAME overrides it
MERGE = {
    # ALLIANZ
    55: [13],
    # ARTE GRAFICO EDITORIAL
    34: [75],
    # ASOCIACION MUTUAL DE TRABAJADORES
    27: [18],
    # ASOCIACION MUTUAL DEL PERSONAL
    28: [19],
    # BANCO COLUMBIA
    54: [4],
    # BANCO COMAFI
    39: [68],
    # BANCO CREDICOOP
    2:  [73],
    # BANCO DE GALICIA (S.A. absorbs S.A.U.)
    35: [1],
    # BANCO DE SERVICIOS FINANCIEROS
    6:  [85],
    # BANCO DEL SOL
    48: [98],
    # BANCO INDUSTRIAL
    40: [77],
    # BANCO MACRO
    49: [91],
    # BANCO SANTANDER RIO
    43: [71],
    # BANCO SUPERVIELLE
    3:  [78],
    # BBVA
    59: [96],
    # CAJA DE SEGUROS
    31: [72],
    # CENCOSUD
    26: [69],
    # COLON
    63: [9],
    # DIRECTV
    36: [92],
    # ENTERTAINMENT DEPOT
    30: [65],
    # GIRE
    21: [82],
    # HSBC
    42: [86],
    # LA EQUITATIVA DEL PLATA
    38: [11],
    # LIFE SEGUROS
    8:  [104],
    # MAPFRE
    33: [106],
    # MEDIFARM
    16: [93],
    # MERCEDES-BENZ CAMIONES Y BUSES (absorbs old MERCEDES-BENZ ARGENTINA)
    32: [67, 66],
    # OSDE
    45: [95],
    # PREVENCION ART
    47: [88],
    # RICARDO NINI
    23: [70],
    # SEGUROS SURA
    29: [81],
    # SWISS MEDICAL
    25: [102],
    # TARJETA NARANJA (absorbs "NARANJA DIGITAL" mapping)
    53: [105],
    # TELEFONICA
    44: [87],
    # URBANO EXPRESS
    15: [74],
    # ZURICH (all variants merged)
    37: [107, 12],
}

# Optional renames for canonical records (to fix encoding or normalize format)
RENAME = {
    55:  'ALLIANZ ARGENTINA COMPANIA DE SEGUROS S.A.',
    34:  'ARTE GRAFICO EDITORIAL ARGENTINO S.A.',
    54:  'BANCO COLUMBIA S.A.',
    39:  'BANCO COMAFI S.A.',
    2:   'BANCO CREDICOOP COOPERATIVO LTDO.',
    35:  'BANCO DE GALICIA Y BUENOS AIRES S.A.',
    6:   'BANCO DE SERVICIOS FINANCIEROS S.A.',
    48:  'BANCO DEL SOL S.A.',
    40:  'BANCO INDUSTRIAL S.A.',
    49:  'BANCO MACRO S.A.',
    43:  'BANCO SANTANDER RIO S.A.',
    3:   'BANCO SUPERVIELLE S.A.',
    59:  'BBVA BANCO FRANCES S.A.',
    31:  'CAJA DE SEGUROS S.A.',
    26:  'CENCOSUD S.A.',
    63:  'COLON COMPANIA DE SEGUROS S.A.',
    36:  'DIRECTV ARGENTINA S.A.',
    30:  'ENTERTAINMENT DEPOT S.A.',
    21:  'GIRE S.A.',
    42:  'HSBC BANK ARGENTINA S.A.',
    38:  'LA EQUITATIVA DEL PLATA S.A.',
    8:   'LIFE SEGUROS S.A.',
    33:  'MAPFRE ARGENTINA SEGUROS S.A.',
    16:  'MEDIFARM S.A.',
    32:  'MERCEDES-BENZ CAMIONES Y BUSES ARGENTINA S.A.',
    27:  'ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS',
    28:  'ASOCIACION MUTUAL DEL PERSONAL JERARQUICO',
    45:  'OSDE ORGANIZACION DE SERVICIOS DIRECTOS',
    47:  'PREVENCION A.R.T. S.A.',
    23:  'RICARDO NINI S.A.',
    29:  'SEGUROS SURA S.A.',
    25:  'SWISS MEDICAL S.A.',
    53:  'TARJETA NARANJA S.A.',
    44:  'TELEFONICA MOVILES ARGENTINA S.A.',
    15:  'URBANO EXPRESS ARGENTINA S.A.',
    37:  'ZURICH ASEGURADORA ARGENTINA S.A.',
}


def run():
    con = DB.connect()

    total_sales_moved = 0
    total_deleted     = 0

    for keep_id, dup_ids in MERGE.items():
        keep_name = con.execute(
            'SELECT name FROM merlin_clients WHERE id=?', (keep_id,)
        ).fetchone()
        if not keep_name:
            print(f'[WARN] keep_id {keep_id} not found — skipping')
            continue
        keep_name = keep_name['name']

        for dup_id in dup_ids:
            dup_name = con.execute(
                'SELECT name FROM merlin_clients WHERE id=?', (dup_id,)
            ).fetchone()
            if not dup_name:
                continue
            dup_name = dup_name['name']

            # Reassign sales
            n = con.execute(
                'UPDATE merlin_sales SET client_id=? WHERE client_id=?',
                (keep_id, dup_id)
            ).rowcount
            total_sales_moved += n

            # Delete duplicate client
            con.execute('DELETE FROM merlin_clients WHERE id=?', (dup_id,))
            total_deleted += 1
            print(f'  Merged [{dup_id}] {dup_name[:55]} -> [{keep_id}] ({n} sales)')

    # Apply renames to canonical records
    for client_id, new_name in RENAME.items():
        con.execute(
            'UPDATE merlin_clients SET name=? WHERE id=?',
            (new_name, client_id)
        )

    con.commit()

    # Summary
    total_clients = con.execute('SELECT COUNT(*) FROM merlin_clients').fetchone()[0]
    total_sales   = con.execute('SELECT COUNT(*) FROM merlin_sales').fetchone()[0]

    print(f'\nDone.')
    print(f'  Duplicates deleted : {total_deleted}')
    print(f'  Sales reassigned   : {total_sales_moved}')
    print(f'  Clients remaining  : {total_clients}')
    print(f'  Total sales        : {total_sales}')

    # Show final client list
    print('\n=== Final client list ===')
    rows = con.execute('''
        SELECT c.id, c.name, c.country_code,
               COUNT(s.id) as n,
               GROUP_CONCAT(DISTINCT s.year) as years
        FROM merlin_clients c
        LEFT JOIN merlin_sales s ON s.client_id=c.id
        GROUP BY c.id ORDER BY c.name
    ''').fetchall()
    for r in rows:
        print(f'  [{r["id"]:3}] {r["name"][:60]:<60} | {r["country_code"]} | {r["n"]:>3} sales | {r["years"]}')

    con.close()


if __name__ == '__main__':
    run()
