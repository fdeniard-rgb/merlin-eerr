#!/usr/bin/env python3
"""
Seed AR sales data for 2025 from Mayores PDFs.
Run from project root: python seed_2025_ventas.py
"""
import sqlite3
from pathlib import Path

DB = Path(__file__).parent / 'datos' / 'merlin.db'

# Approximate BNA ARS/USD monthly rates for 2025
RATES = {
    1: 1070, 2: 1085, 3: 1090, 4: 1095, 5: 1125, 6: 1165,
    7: 1210, 8: 1235, 9: 1260, 10: 1285, 11: 1310, 12: 1340
}

# (name, country_code, industry, segment)
CLIENTS = [
    ("LIFE SEGUROS S.A.", "AR", "insurance", "enterprise"),
    ("MUTUAL FEDERADA 25 DE JUNIO", "AR", "insurance", "mutual"),
    ("SWISS MEDICAL S.A.", "AR", "health", "enterprise"),
    ("BANCO CREDICOOP COOPERATIVO LTDO.", "AR", "banking", "enterprise"),
    ("CENCOSUD S.A.", "AR", "retail", "enterprise"),
    ("RICARDO NINI S.A.", "AR", "other", "sme"),
    ("URBANO EXPRESS ARGENTINA S.A.", "AR", "logistics", "enterprise"),
    ("ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS", "AR", "insurance", "mutual"),
    ("ASOCIACION MUTUAL DEL PERSONAL JERARQUICO", "AR", "insurance", "mutual"),
    ("SEGUROS SURA S.A.", "AR", "insurance", "enterprise"),
    ("ENTERTAINMENT DEPOT S.A.", "AR", "retail", "enterprise"),
    ("CAJA DE SEGUROS S.A.", "AR", "insurance", "enterprise"),
    ("MERCEDES-BENZ CAMIONES Y BUSES ARGENTINA S.A.", "AR", "automotive", "enterprise"),
    ("MAPFRE ARGENTINA SEGUROS S.A.", "AR", "insurance", "enterprise"),
    ("BANCO DE SERVICIOS FINANCIEROS S.A.", "AR", "banking", "enterprise"),
    ("ARTE GRAFICO EDITORIAL ARGENTINO S.A.", "AR", "media", "enterprise"),
    ("BANCO DE GALICIA Y BUENOS AIRES S.A.", "AR", "banking", "enterprise"),
    ("DIRECTV ARGENTINA S.A.", "AR", "telecom", "enterprise"),
    ("ZURICH ASEGURADORA ARGENTINA S.A.", "AR", "insurance", "enterprise"),
    ("LA EQUITATIVA DEL PLATA S.A.", "AR", "insurance", "enterprise"),
    ("BANCO COMAFI S.A.", "AR", "banking", "enterprise"),
    ("BANCO INDUSTRIAL S.A.", "AR", "banking", "enterprise"),
    ("BANCO SUPERVIELLE S.A.", "AR", "banking", "enterprise"),
    ("REFINITIV US LLC", "US", "fintech", "enterprise"),
    ("HSBC BANK ARGENTINA S.A.", "AR", "banking", "enterprise"),
    ("MEDIFARM S.A.", "AR", "health", "enterprise"),
    ("GIRE S.A.", "AR", "fintech", "enterprise"),
    ("BANCO SANTANDER RIO S.A.", "AR", "banking", "enterprise"),
    ("BANCO DE LA PROVINCIA DE BUENOS AIRES", "AR", "banking", "enterprise"),
    ("TELEFONICA MOVILES ARGENTINA S.A.", "AR", "telecom", "enterprise"),
    ("OSDE ORGANIZACION DE SERVICIOS DIRECTOS", "AR", "health", "enterprise"),
    ("SA LA NACION", "AR", "media", "enterprise"),
    ("SANCOR COOPERATIVA DE SEGUROS LIMITADA", "AR", "insurance", "enterprise"),
    ("PREVENCION A.R.T. S.A.", "AR", "insurance", "enterprise"),
    ("BANCO DEL SOL S.A.", "AR", "banking", "enterprise"),
    ("BANCO MACRO S.A.", "AR", "banking", "enterprise"),
    ("EXPERTA SEGUROS S.A.", "AR", "insurance", "enterprise"),
    ("FEDERACION PATRONAL SEGUROS S.A.", "AR", "insurance", "enterprise"),
    ("SEGUROS BERNARDINO RIVADAVIA COOPERATIVA", "AR", "insurance", "enterprise"),
    ("BANCO DE SAN JUAN S.A.", "AR", "banking", "enterprise"),
    ("TARJETA NARANJA S.A.", "AR", "fintech", "enterprise"),
    ("BANCO COLUMBIA S.A.", "AR", "banking", "enterprise"),
    ("ALLIANZ ARGENTINA COMPANIA DE SEGUROS S.A.", "AR", "insurance", "enterprise"),
    ("PAYWAY SAU", "AR", "fintech", "enterprise"),
    ("VERISURE ARGENTINA MONITOREO DE ALARMAS S.A.", "AR", "other", "enterprise"),
    ("NUEVO BANCO DEL CHACO SA", "AR", "banking", "enterprise"),
    ("CENTRAL DE SERVICIOS Y GARANTIAS S.R.L.", "AR", "other", "sme"),
    ("BBVA BANCO FRANCES S.A.", "AR", "banking", "enterprise"),
    ("IQVIA SOLUTIONS ARGENTINA S.A.", "AR", "health", "enterprise"),
    ("DATA QUALITY MEXICO SAPI DE CV", "MX", "other", "subsidiary"),
    ("DATA QUALITY USA LLC", "US", "other", "subsidiary"),
    ("SEGUROS GALICIA S.A.", "AR", "insurance", "enterprise"),
    ("COLON COMPANIA DE SEGUROS S.A.", "AR", "insurance", "enterprise"),
]

# (year, month, date, client_name, amount_ars, invoice_number, description)
SALES_AR = [
    # === JAN 2025 (rate 1070) ===
    (2025,1,"2025-01-17","LIFE SEGUROS S.A.",104200000.0,"FMP 0002-00000371","Licencia Merlin Cloud"),
    (2025,1,"2025-01-21","MUTUAL FEDERADA 25 DE JUNIO",207999.88,"ND 0002-00000008","Licencia Merlin Cloud"),
    (2025,1,"2025-01-21","MUTUAL FEDERADA 25 DE JUNIO",106666.61,"ND 0002-00000009","Licencia Merlin Cloud"),
    (2025,1,"2025-01-21","SWISS MEDICAL S.A.",2273136.0,"NDM 0002-00000071","Licencia Merlin Cloud"),
    (2025,1,"2025-01-22","BANCO CREDICOOP COOPERATIVO LTDO.",54573750.0,"FMP 0002-00000370","Licencia Merlin Cloud"),
    (2025,1,"2025-01-27","RICARDO NINI S.A.",526783.95,"FC 0002-00001302","Licencia Merlin Cloud"),
    (2025,1,"2025-01-27","URBANO EXPRESS ARGENTINA S.A.",5640000.0,"FMP 0002-00000372","Licencia Merlin Cloud"),
    (2025,1,"2025-01-27","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",1298267.0,"FC 0002-00000129","Licencia Merlin Cloud"),
    (2025,1,"2025-01-30","ASOCIACION MUTUAL DEL PERSONAL JERARQUICO",9124750.0,"FC 0002-00000130","Licencia Merlin Cloud"),
    (2025,1,"2025-01-31","SEGUROS SURA S.A.",72461250.0,"FMP 0002-00000373","Licencia Merlin Cloud"),
    # === FEB 2025 (rate 1085) ===
    (2025,2,"2025-02-05","ENTERTAINMENT DEPOT S.A.",77364000.0,"FC 0002-00001303","Licencia Merlin Cloud"),
    (2025,2,"2025-02-06","CAJA DE SEGUROS S.A.",837900.0,"NDM 0002-00000072","Licencia Merlin Cloud"),
    (2025,2,"2025-02-07","MERCEDES-BENZ CAMIONES Y BUSES ARGENTINA S.A.",37651250.0,"FMP 0002-00000374","Licencia Merlin Cloud"),
    (2025,2,"2025-02-11","LIFE SEGUROS S.A.",650000.0,"NDM 0002-00000073","Licencia Merlin Cloud"),
    (2025,2,"2025-02-11","MAPFRE ARGENTINA SEGUROS S.A.",1333000.0,"NDM 0002-00000074","Licencia Merlin Cloud"),
    (2025,2,"2025-02-12","BANCO DE SERVICIOS FINANCIEROS S.A.",445500.0,"NDM 0002-00000075","Licencia Merlin Cloud"),
    (2025,2,"2025-02-12","ARTE GRAFICO EDITORIAL ARGENTINO S.A.",1978375.0,"NDM 0002-00000076","Licencia Merlin Cloud"),
    (2025,2,"2025-02-27","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",1557920.0,"FC 0002-00000131","Licencia Merlin Cloud"),
    (2025,2,"2025-02-27","URBANO EXPRESS ARGENTINA S.A.",5640000.0,"FMP 0002-00000375","Licencia Merlin Cloud"),
    (2025,2,"2025-02-28","ASOCIACION MUTUAL DEL PERSONAL JERARQUICO",9029125.0,"FC 0002-00000132","Licencia Merlin Cloud"),
    # === MAR 2025 (rate 1090) ===
    (2025,3,"2025-03-01","CENCOSUD S.A.",16170000.0,"FMP 0002-00000376","Licencia Merlin Cloud"),
    (2025,3,"2025-03-07","RICARDO NINI S.A.",636677.42,"FC 0002-00001304","Licencia Merlin Cloud"),
    (2025,3,"2025-03-14","BANCO DE GALICIA Y BUENOS AIRES S.A.",134112052.39,"FMP 0002-00000377","Licencia Merlin Cloud"),
    (2025,3,"2025-03-19","DIRECTV ARGENTINA S.A.",1433453.0,"FMP 0002-00000378","Licencia Merlin Cloud"),
    (2025,3,"2025-03-27","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",1557920.0,"FC 0002-00000133","Licencia Merlin Cloud"),
    (2025,3,"2025-03-28","ZURICH ASEGURADORA ARGENTINA S.A.",49185000.0,"FMP 0002-00000379","Licencia Merlin Cloud"),
    (2025,3,"2025-03-31","ASOCIACION MUTUAL DEL PERSONAL JERARQUICO",187000.0,"ND s/n","Licencia Merlin Cloud"),
    (2025,3,"2025-03-31","ENTERTAINMENT DEPOT S.A.",1242000.0,"ND s/n","Licencia Merlin Cloud"),
    # === APR 2025 (rate 1095) ===
    (2025,4,"2025-04-07","LA EQUITATIVA DEL PLATA S.A.",23010750.0,"FC 0002-00001305","Licencia Merlin Cloud"),
    (2025,4,"2025-04-08","BANCO DE GALICIA Y BUENOS AIRES S.A.",5984001.93,"NDM 0002-00000077","Licencia Merlin Cloud"),
    (2025,4,"2025-04-10","URBANO EXPRESS ARGENTINA S.A.",9000000.0,"FMP 0002-00000380","Licencia Merlin Cloud"),
    (2025,4,"2025-04-10","URBANO EXPRESS ARGENTINA S.A.",10000000.0,"FMP 0002-00000381","Licencia Merlin Cloud"),
    (2025,4,"2025-04-15","BANCO COMAFI S.A.",9225000.0,"FMP 0002-00000382","Licencia Merlin Cloud"),
    (2025,4,"2025-04-22","DIRECTV ARGENTINA S.A.",1439704.0,"FC 0002-00001306","Licencia Merlin Cloud"),
    (2025,4,"2025-04-23","RICARDO NINI S.A.",372064.0,"FC 0002-00001307","Licencia Merlin Cloud"),
    (2025,4,"2025-04-24","BANCO INDUSTRIAL S.A.",29875000.0,"FMP 0002-00000383","Licencia Merlin Cloud"),
    (2025,4,"2025-04-28","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",1557920.0,"FC 0002-00000134","Licencia Merlin Cloud"),
    (2025,4,"2025-04-30","BANCO SUPERVIELLE S.A.",83187500.0,"FMP 0002-00000384","Licencia Merlin Cloud"),
    (2025,4,"2025-04-30","LA EQUITATIVA DEL PLATA S.A.",1349250.0,"ND s/n","Licencia Merlin Cloud"),
    # === MAY 2025 (rate 1125) ===
    (2025,5,"2025-05-07","REFINITIV US LLC",14925000.0,"FCE E 0003-00000016","Licencia Merlin Cloud - Exportacion"),
    (2025,5,"2025-05-07","HSBC BANK ARGENTINA S.A.",7290000.0,"FMP 0002-00000385","Licencia Merlin Cloud"),
    (2025,5,"2025-05-08","RICARDO NINI S.A.",405494.10,"FC 0002-00001308","Licencia Merlin Cloud"),
    (2025,5,"2025-05-23","ZURICH ASEGURADORA ARGENTINA S.A.",4365000.0,"NDM s/n","Licencia Merlin Cloud"),
    (2025,5,"2025-05-26","MEDIFARM S.A.",19720000.0,"FMP 0002-00000386","Licencia Merlin Cloud"),
    (2025,5,"2025-05-27","GIRE S.A.",19720000.0,"FMP 0002-00000387","Licencia Merlin Cloud"),
    (2025,5,"2025-05-27","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",1557920.0,"FC 0002-00000136","Licencia Merlin Cloud"),
    (2025,5,"2025-05-28","URBANO EXPRESS ARGENTINA S.A.",11000000.0,"FMP 0002-00000388","Licencia Merlin Cloud"),
    (2025,5,"2025-05-28","URBANO EXPRESS ARGENTINA S.A.",56811250.0,"FMP 0002-00000389","Licencia Merlin Cloud"),
    (2025,5,"2025-05-29","BANCO SANTANDER RIO S.A.",86715000.0,"FMP 0002-00000390","Licencia Merlin Cloud"),
    (2025,5,"2025-05-30","BANCO DE LA PROVINCIA DE BUENOS AIRES",2491468.46,"FC 0002-00000137","Licencia Merlin Cloud"),
    # === JUN 2025 (rate 1165) ===
    (2025,6,"2025-06-04","RICARDO NINI S.A.",382800.0,"FC 0002-00001309","Licencia Merlin Cloud"),
    (2025,6,"2025-06-12","DIRECTV ARGENTINA S.A.",225150000.0,"FMP 0002-00000391","Licencia Merlin Cloud"),
    (2025,6,"2025-06-17","DIRECTV ARGENTINA S.A.",1555512.0,"FC 0002-00001310","Licencia Merlin Cloud"),
    (2025,6,"2025-06-26","BANCO SANTANDER RIO S.A.",1845000.0,"NDM s/n","Licencia Merlin Cloud"),
    (2025,6,"2025-06-27","URBANO EXPRESS ARGENTINA S.A.",11000000.0,"FMP 0002-00000392","Licencia Merlin Cloud"),
    (2025,6,"2025-06-27","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",1557920.0,"FC 0002-00000140","Licencia Merlin Cloud"),
    (2025,6,"2025-06-30","TELEFONICA MOVILES ARGENTINA S.A.",250756800.0,"FMP 0002-00000393","Licencia Merlin Cloud"),
    (2025,6,"2025-06-30","OSDE ORGANIZACION DE SERVICIOS DIRECTOS",86450000.0,"FMP 0002-00000394","Licencia Merlin Cloud"),
    # === JUL 2025 (rate 1210) ===
    (2025,7,"2025-07-02","RICARDO NINI S.A.",327126.80,"FC A 0002-00001311","Licencia Merlin Cloud"),
    (2025,7,"2025-07-02","SA LA NACION",20080000.0,"FMP A 0002-00000395","Licencia Merlin Cloud"),
    (2025,7,"2025-07-16","DIRECTV ARGENTINA S.A.",670320.0,"FC A 0002-00001312","Licencia Merlin Cloud"),
    (2025,7,"2025-07-17","GIRE S.A.",187560.86,"NDM A 0002-00000080","Licencia Merlin Cloud"),
    (2025,7,"2025-07-18","SANCOR COOPERATIVA DE SEGUROS LIMITADA",47558875.0,"FMP A 0002-00000396","Licencia Merlin Cloud"),
    (2025,7,"2025-07-18","PREVENCION A.R.T. S.A.",47558875.0,"FC B 0002-00000145","Licencia Merlin Cloud"),
    (2025,7,"2025-07-28","URBANO EXPRESS ARGENTINA S.A.",11000000.0,"FMP A 0002-00000397","Licencia Merlin Cloud"),
    (2025,7,"2025-07-28","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",1557920.0,"FC B 0002-00000146","Licencia Merlin Cloud"),
    (2025,7,"2025-07-31","BANCO DEL SOL S.A.",87885300.0,"FC A 0002-00001313","Licencia Merlin Cloud"),
    (2025,7,"2025-07-31","BANCO MACRO S.A.",112693560.0,"FMP A 0002-00000398","Licencia Merlin Cloud"),
    # === AUG 2025 (rate 1235) ===
    (2025,8,"2025-08-05","RICARDO NINI S.A.",386244.10,"FC A 0002-00001314","Licencia Merlin Cloud"),
    (2025,8,"2025-08-05","BANCO DE LA PROVINCIA DE BUENOS AIRES",2448211.93,"FC B 0002-00000147","Licencia Merlin Cloud"),
    (2025,8,"2025-08-06","OSDE ORGANIZACION DE SERVICIOS DIRECTOS",3150000.0,"NDM A 0002-00000082","Licencia Merlin Cloud"),
    (2025,8,"2025-08-14","MUTUAL FEDERADA 25 DE JUNIO",7440695.04,"FC B 0002-00000149","Licencia Merlin Cloud"),
    (2025,8,"2025-08-20","EXPERTA SEGUROS S.A.",4601300.0,"FC A 0002-00001315","Licencia Merlin Cloud"),
    (2025,8,"2025-08-26","FEDERACION PATRONAL SEGUROS S.A.",89050000.0,"FMP A 0002-00000399","Licencia Merlin Cloud"),
    (2025,8,"2025-08-27","DIRECTV ARGENTINA S.A.",155289.71,"ND A 0002-00000012","Licencia Merlin Cloud"),
    (2025,8,"2025-08-27","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",2064285.12,"FC B 0002-00000150","Licencia Merlin Cloud"),
    (2025,8,"2025-08-27","URBANO EXPRESS ARGENTINA S.A.",11000000.0,"FMP A 0002-00000400","Licencia Merlin Cloud"),
    (2025,8,"2025-08-29","SEGUROS BERNARDINO RIVADAVIA COOPERATIVA",55145000.0,"FMP A 0002-00000401","Licencia Merlin Cloud"),
    (2025,8,"2025-08-29","BANCO DE SAN JUAN S.A.",89577000.0,"FMP A 0002-00000402","Licencia Merlin Cloud"),
    (2025,8,"2025-08-29","TARJETA NARANJA S.A.",117149500.0,"FMP A 0002-00000403","Licencia Merlin Cloud"),
    (2025,8,"2025-08-29","CAJA DE SEGUROS S.A.",42098500.0,"FMP A 0002-00000404","Licencia Merlin Cloud"),
    # === SEP 2025 (rate 1260) ===
    (2025,9,"2025-09-01","BANCO DE SERVICIOS FINANCIEROS S.A.",28356000.0,"FMP A 0002-00000405","Licencia Merlin Cloud"),
    (2025,9,"2025-09-02","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",2102942.15,"FC B 0002-00000151","Licencia Merlin Cloud"),
    (2025,9,"2025-09-04","BANCO COLUMBIA S.A.",51205000.0,"FMP A 0002-00000406","Licencia Merlin Cloud"),
    (2025,9,"2025-09-04","RICARDO NINI S.A.",363354.75,"FC A 0002-00001316","Licencia Merlin Cloud"),
    (2025,9,"2025-09-09","MUTUAL FEDERADA 25 DE JUNIO",8075392.56,"FC B 0002-00000152","Licencia Merlin Cloud"),
    (2025,9,"2025-09-09","BANCO DE LA PROVINCIA DE BUENOS AIRES",2088522.31,"FC B 0002-00000153","Licencia Merlin Cloud"),
    (2025,9,"2025-09-11","ALLIANZ ARGENTINA COMPANIA DE SEGUROS S.A.",121975000.0,"FMP A 0002-00000407","Licencia Merlin Cloud"),
    (2025,9,"2025-09-18","PAYWAY SAU",79076250.0,"FMP A 0002-00000408","Licencia Merlin Cloud"),
    (2025,9,"2025-09-22","BANCO CREDICOOP COOPERATIVO LTDO.",56812500.0,"FMP A 0002-00000409","Licencia Merlin Cloud"),
    (2025,9,"2025-09-25","EXPERTA SEGUROS S.A.",4841600.0,"FMP A 0002-00000410","Licencia Merlin Cloud"),
    (2025,9,"2025-09-26","BANCO DE SAN JUAN S.A.",1998000.0,"NDM A 0002-00000083","Licencia Merlin Cloud"),
    (2025,9,"2025-09-26","TELEFONICA MOVILES ARGENTINA S.A.",9608189.38,"NDM A 0002-00000084","Licencia Merlin Cloud"),
    (2025,9,"2025-09-29","URBANO EXPRESS ARGENTINA S.A.",12000000.0,"FMP A 0002-00000411","Licencia Merlin Cloud"),
    (2025,9,"2025-09-29","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",2144037.55,"FC B 0002-00000155","Licencia Merlin Cloud"),
    (2025,9,"2025-09-29","DIRECTV ARGENTINA S.A.",46931567.19,"NDM A 0002-00000085","Licencia Merlin Cloud"),
    (2025,9,"2025-09-30","MUTUAL FEDERADA 25 DE JUNIO",748036.36,"ND B 0002-00000011","Licencia Merlin Cloud"),
    (2025,9,"2025-09-30","PREVENCION A.R.T. S.A.",2387125.0,"ND B 0002-00000012","Licencia Merlin Cloud"),
    (2025,9,"2025-09-30","FEDERACION PATRONAL SEGUROS S.A.",325000.0,"NDM A 0002-00000086","Licencia Merlin Cloud"),
    (2025,9,"2025-09-30","TARJETA NARANJA S.A.",871000.0,"NDM A 0002-00000087","Licencia Merlin Cloud"),
    (2025,9,"2025-09-30","VERISURE ARGENTINA MONITOREO DE ALARMAS S.A.",22287000.0,"FMP A 0002-00000412","Licencia Merlin Cloud"),
    # === OCT 2025 (rate 1285) ===
    (2025,10,"2025-10-02","BANCO DE SERVICIOS FINANCIEROS S.A.",30232500.0,"FMP A 0002-00000413","Licencia Merlin Cloud"),
    (2025,10,"2025-10-02","NUEVO BANCO DEL CHACO SA",10875000.0,"FMP A 0002-00000414","Licencia Merlin Cloud"),
    (2025,10,"2025-10-02","MUTUAL FEDERADA 25 DE JUNIO",8217066.12,"FC B 0002-00000156","Licencia Merlin Cloud"),
    (2025,10,"2025-10-03","RICARDO NINI S.A.",408001.0,"FC A 0002-00001317","Licencia Merlin Cloud"),
    (2025,10,"2025-10-09","ARTE GRAFICO EDITORIAL ARGENTINO S.A.",23170875.0,"FMP A 0002-00000415","Licencia Merlin Cloud"),
    (2025,10,"2025-10-09","BANCO DE LA PROVINCIA DE BUENOS AIRES",2010550.41,"FC B 0002-00000157","Licencia Merlin Cloud"),
    (2025,10,"2025-10-17","CENTRAL DE SERVICIOS Y GARANTIAS S.R.L.",10188750.0,"FC A 0002-00001318","Licencia Merlin Cloud"),
    (2025,10,"2025-10-22","EXPERTA SEGUROS S.A.",5393400.0,"FMP A 0002-00000416","Licencia Merlin Cloud"),
    (2025,10,"2025-10-27","URBANO EXPRESS ARGENTINA S.A.",13140000.0,"FMP A 0002-00000417","Licencia Merlin Cloud"),
    (2025,10,"2025-10-27","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",2189062.34,"FC B 0002-00000158","Licencia Merlin Cloud"),
    (2025,10,"2025-10-28","BANCO COLUMBIA S.A.",2793000.0,"NDM A 0002-00000088","Licencia Merlin Cloud"),
    (2025,10,"2025-10-28","BANCO DE SERVICIOS FINANCIEROS S.A.",1876500.0,"NDM A 0002-00000089","Licencia Merlin Cloud"),
    (2025,10,"2025-10-28","MUTUAL FEDERADA 25 DE JUNIO",141673.55,"ND B 0002-00000013","Licencia Merlin Cloud"),
    (2025,10,"2025-10-28","MUTUAL FEDERADA 25 DE JUNIO",368351.24,"ND B 0002-00000014","Licencia Merlin Cloud"),
    (2025,10,"2025-10-30","BANCO CREDICOOP COOPERATIVO LTDO.",32310000.0,"FMP A 0002-00000418","Licencia Merlin Cloud"),
    (2025,10,"2025-10-31","BBVA BANCO FRANCES S.A.",246120000.0,"FMP A 0002-00000419","Licencia Merlin Cloud"),
    # === NOV 2025 (rate 1310) ===
    (2025,11,"2025-11-04","ARTE GRAFICO EDITORIAL ARGENTINO S.A.",23887500.0,"FMP A 0002-00000420","Licencia Merlin Cloud"),
    (2025,11,"2025-11-06","RICARDO NINI S.A.",590103.25,"FC A 0002-00001319","Licencia Merlin Cloud"),
    (2025,11,"2025-11-10","BANCO DE LA PROVINCIA DE BUENOS AIRES",2193816.20,"FC B 0002-00000159","Licencia Merlin Cloud"),
    (2025,11,"2025-11-14","SWISS MEDICAL S.A.",157753200.0,"FMP A 0002-00000421","Licencia Merlin Cloud"),
    (2025,11,"2025-11-25","EXPERTA SEGUROS S.A.",5162000.0,"FMP A 0002-00000422","Licencia Merlin Cloud"),
    (2025,11,"2025-11-26","BANCO DE SERVICIOS FINANCIEROS S.A.",1146750.0,"NDM A 0002-00000090","Licencia Merlin Cloud"),
    (2025,11,"2025-11-26","ALLIANZ ARGENTINA COMPANIA DE SEGUROS S.A.",5950000.0,"NDM A 0002-00000091","Licencia Merlin Cloud"),
    (2025,11,"2025-11-27","URBANO EXPRESS ARGENTINA S.A.",13140000.0,"FMP A 0002-00000423","Licencia Merlin Cloud"),
    (2025,11,"2025-11-27","IQVIA SOLUTIONS ARGENTINA S.A.",11062500.0,"FC A 0002-00001320","Licencia Merlin Cloud"),
    (2025,11,"2025-11-27","ASOCIACION MUTUAL DEL PERSONAL JERARQUICO",25075000.0,"FC B 0002-00000160","Licencia Merlin Cloud"),
    (2025,11,"2025-11-27","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",2239410.78,"FC B 0002-00000161","Licencia Merlin Cloud"),
    (2025,11,"2025-11-27","DATA QUALITY MEXICO SAPI DE CV",62500500.0,"FCE E 0003-00000017","Licencia Merlin Cloud - Exportacion"),
    (2025,11,"2025-11-27","DATA QUALITY USA LLC",87210000.0,"FCE E 0003-00000019","Licencia Merlin Cloud - Exportacion"),
    (2025,11,"2025-11-28","SANCOR COOPERATIVA DE SEGUROS LIMITADA",2901398.14,"FC A 0002-00001321","Licencia Merlin Cloud"),
    # === DEC 2025 (rate 1340) ===
    (2025,12,"2025-12-02","BANCO DE SERVICIOS FINANCIEROS S.A.",30753750.0,"FMP A 0002-00000424","Licencia Merlin Cloud"),
    (2025,12,"2025-12-10","RICARDO NINI S.A.",703097.45,"FC A 0002-00001322","Licencia Merlin Cloud"),
    (2025,12,"2025-12-10","BANCO DE LA PROVINCIA DE BUENOS AIRES",2592594.05,"FC B 0002-00000162","Licencia Merlin Cloud"),
    (2025,12,"2025-12-18","CENCOSUD S.A.",23345000.0,"FMP A 0002-00000425","Licencia Merlin Cloud"),
    (2025,12,"2025-12-18","SEGUROS GALICIA S.A.",133487500.0,"FMP A 0002-00000426","Licencia Merlin Cloud"),
    (2025,12,"2025-12-18","OSDE ORGANIZACION DE SERVICIOS DIRECTOS",115787500.0,"FMP A 0002-00000427","Licencia Merlin Cloud"),
    (2025,12,"2025-12-22","EXPERTA SEGUROS S.A.",5251000.0,"FMP A 0002-00000428","Licencia Merlin Cloud"),
    (2025,12,"2025-12-26","CAJA DE SEGUROS S.A.",68124450.0,"FMP A 0002-00000429","Licencia Merlin Cloud"),
    (2025,12,"2025-12-26","COLON COMPANIA DE SEGUROS S.A.",619634.09,"FC A 0002-00001323","Licencia Merlin Cloud"),
    (2025,12,"2025-12-26","ASOCIACION MUTUAL DE TRABAJADORES ARGENTINOS",2295396.05,"FC B 0002-00000163","Licencia Merlin Cloud"),
    (2025,12,"2025-12-29","URBANO EXPRESS ARGENTINA S.A.",13140000.0,"FMP A 0002-00000430","Licencia Merlin Cloud"),
    (2025,12,"2025-12-30","MERCEDES-BENZ CAMIONES Y BUSES ARGENTINA S.A.",54564650.0,"FMP A 0002-00000431","Licencia Merlin Cloud"),
    (2025,12,"2025-12-30","BANCO COMAFI S.A.",44250000.0,"FMP A 0002-00000432","Licencia Merlin Cloud"),
    (2025,12,"2025-12-30","SWISS MEDICAL S.A.",5329500.0,"NDM A 0002-00000092","Licencia Merlin Cloud"),
    (2025,12,"2025-12-30","VERISURE ARGENTINA MONITOREO DE ALARMAS S.A.",1534250.0,"NDM A 0002-00000093","Licencia Merlin Cloud"),
    (2025,12,"2025-12-30","CAJA DE SEGUROS S.A.",1924955.65,"NDM A 0002-00000094","Licencia Merlin Cloud"),
    (2025,12,"2025-12-30","MAPFRE ARGENTINA SEGUROS S.A.",96162000.0,"FMP A 0002-00000433","Licencia Merlin Cloud"),
]


def run():
    con = sqlite3.connect(DB)
    con.execute("PRAGMA foreign_keys = ON")
    cur = con.cursor()

    # 1. Insert exchange rates for 2025 (ARS→USD)
    print("Inserting 2025 exchange rates...")
    for month, rate in RATES.items():
        cur.execute("""
            INSERT OR REPLACE INTO exchange_rates
                (currency_from, currency_to, year, month, rate, source)
            VALUES ('ARS','USD',2025,?,?,?)
        """, (month, rate, 'BNA-approx-2025'))
    con.commit()

    # 2. Ensure all clients exist (match by name)
    print("Upserting clients...")
    added = 0
    client_id_map = {}  # name -> id

    # Load existing clients
    for row in cur.execute("SELECT id, name FROM merlin_clients"):
        client_id_map[row[1].upper()] = row[0]

    for (name, country, industry, segment) in CLIENTS:
        key = name.upper()
        if key not in client_id_map:
            cur.execute("""
                INSERT INTO merlin_clients (name, country_code, industry, segment, is_active)
                VALUES (?, ?, ?, ?, 1)
            """, (name, country, industry, segment))
            client_id_map[key] = cur.lastrowid
            added += 1
    con.commit()
    print(f"  Added {added} new clients. Total mapped: {len(client_id_map)}")

    # 3. Delete existing 2025 AR merlin_sales
    cur.execute("DELETE FROM merlin_sales WHERE year = 2025 AND entity = 'AR'")
    deleted = cur.rowcount
    print(f"  Removed {deleted} existing 2025 AR sales rows.")
    con.commit()

    # 4. Insert all 2025 AR sales
    inserted = 0
    missing_clients = set()
    for (year, month, date, client_name, amount_ars, inv_num, desc) in SALES_AR:
        key = client_name.upper()
        if key not in client_id_map:
            missing_clients.add(client_name)
            continue
        cid = client_id_map[key]
        rate = RATES[month]
        amount_usd = round(amount_ars / rate, 2)
        cur.execute("""
            INSERT INTO merlin_sales
                (year, month, invoice_date, entity, client_id, product_type,
                 description, currency, amount_local, amount_usd, invoice_number,
                 is_recurring)
            VALUES (?,?,?,'AR',?,'license_cloud',?,
                    'ARS',?,?,?,1)
        """, (year, month, date, cid, desc, amount_ars, amount_usd, inv_num))
        inserted += 1
    con.commit()

    if missing_clients:
        print(f"  WARNING: clients not found in DB: {missing_clients}")

    print(f"  Inserted {inserted} sales records for 2025 AR.")

    # 5. Summary
    cur.execute("""
        SELECT month,
               COUNT(*) as invoices,
               ROUND(SUM(amount_local)/1e6,1) as ars_m,
               ROUND(SUM(amount_usd)/1e3,1) as usd_k
        FROM merlin_sales
        WHERE year=2025 AND entity='AR'
        GROUP BY month ORDER BY month
    """)
    print("\n  Month  | Inv | ARS(M)  | USD(k)")
    print("  -------|-----|---------|-------")
    total_ars = 0
    total_usd = 0
    for row in cur.fetchall():
        m, inv, ars, usd = row
        total_ars += ars
        total_usd += usd
        print(f"  {m:>5}  | {inv:>3} | {ars:>7.1f} | {usd:>6.1f}")
    print(f"  TOTAL  |     | {total_ars:>7.1f} | {total_usd:>6.1f}")

    con.close()
    print("\nDone.")


if __name__ == "__main__":
    run()
