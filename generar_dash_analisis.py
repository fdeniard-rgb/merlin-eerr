import os
import PyPDF2
import json
import re
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATOS_DIR = os.path.join(BASE_DIR, 'datos')
OUT_HTML = os.path.join(BASE_DIR, 'dashboard_analisis.html')

MONTHS = ['ENERO', 'FEBRERO', 'MARZO', 'ABRIL', 'MAYO', 'JUNIO', 'JULIO', 'AGOSTO', 'SEPTIEMBRE', 'OCTUBRE', 'NOVIEMBRE', 'DICIEMBRE']
MONTHS_SHORT = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']

RATES_2025 = [1073.5, 1084.25, 1093.5, 1190, 1195, 1215, 1380, 1360, 1400, 1475, 1475, 1480]
RATE_2026_01 = 1465.0

# Inflación IPC Argentina (Datos oficiales INDEC)
IPC_2025 = [2.2, 2.4, 3.7, 2.8, 1.5, 1.6, 1.9, 1.9, 2.1, 2.3, 2.5, 2.8]
IPC_2026 = [2.9, 2.9, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]

ALL_ACCOUNT_NAMES = {}

def parse_mayores(paths):
    if isinstance(paths, str): paths = [paths]
    data = {}
    for path in paths:
        if not os.path.exists(path): continue
        try:
            reader = PyPDF2.PdfReader(path)
            current_code = None
            re_account = re.compile(r'(\d\.\d\.\d/\d{2}/\d{2})')
            re_trans = re.compile(r'^(\d{2}/\d{2}/\d{2})\s+([\d.]+)\s+(.*)')
            for page in reader.pages:
                lines = page.extract_text().split('\n')
                for line in lines:
                    line = line.strip()
                    if not line: continue
                    m_acc = re_account.search(line)
                    if m_acc:
                        if "Total de la cuenta" in line: current_code = None
                        else:
                            current_code = m_acc.group(1)
                            if current_code not in data: data[current_code] = {}
                        continue
                    if current_code:
                        m_tr = re_trans.match(line)
                        if m_tr:
                            date_str, asiento, rest = m_tr.groups()
                            val_matches = list(re.finditer(r'(-?[\d.]*,\d{2})', rest))
                            if val_matches:
                                concept = rest[:val_matches[0].start()].strip()
                                vals = [float(m.group(0).replace('.','').replace(',','.')) for m in val_matches]
                                _, m_str, _ = date_str.split('/')
                                m_idx = int(m_str) - 1
                                if m_idx not in data[current_code]: data[current_code][m_idx] = []
                                data[current_code][m_idx].append({
                                    'date': date_str, 'asiento': asiento, 'concept': concept,
                                    'val': vals[0] if vals[0] != 0 else (vals[1] if len(vals)>1 else 0)
                                })
        except: pass
    return data

MAYORES_2025 = parse_mayores(os.path.join(DATOS_DIR, 'Mayores Enero-Diciembre 2025.pdf'))
MAYORES_2026 = parse_mayores([
    os.path.join(DATOS_DIR, 'Mayores Enero 2026.pdf'),
    os.path.join(DATOS_DIR, 'Mayores Febrero 2026.pdf')
])

def parse_salary_excel(path):
    data = {} # {year: {month_idx: {acc: details}}}
    if not os.path.exists(path): return data
    try:
        xl = pd.ExcelFile(path)
        for sheet_name in xl.sheet_names:
            # Guess year/month from sheet name
            # Format usually "Ene 26", "Feb 26", "Set 25", etc.
            # Default to 2026 Jan if not found
            y, m_idx = 2026, 0 
            name_norm = sheet_name.replace('.','').lower()
            if '25' in name_norm: y = 2025
            elif '26' in name_norm: y = 2026
            
            for i, mn in enumerate(['ene','feb','mar','abr','may','jun','jul','ago','set','sep','oct','nov','dic']):
                if mn in name_norm:
                    m_idx = i if i < 9 else (i-1) # Handle sep/set duplicates
                    break
            
            df = pd.read_excel(path, sheet_name=sheet_name, header=None)
            header_row_idx = -1
            for i, row in df.iterrows():
                vals = [str(v).lower().strip() for v in row.values]
                if 'codigo de cuenta' in vals or 'apellido y nombre' in vals:
                    header_row_idx = i
                    break
            
            if header_row_idx == -1: 
                continue
            
            df.columns = df.iloc[header_row_idx]
            df = df.iloc[header_row_idx+1:].reset_index(drop=True)
            df.columns = [str(c).strip().lower() for c in df.columns]
            
            # If the first column is nan or missing a name, assume it's the account code
            if df.columns[0] == 'nan' or df.columns[0] == '':
                cols = list(df.columns)
                cols[0] = 'codigo de cuenta'
                df.columns = cols
            
            if y not in data: data[y] = {}
            if m_idx not in data[y]: data[y][m_idx] = {}
            
            for _, row in df.iterrows():
                acc = ''
                if 'codigo de cuenta' in row:
                    v = row['codigo de cuenta']
                    if isinstance(v, pd.Series): acc = str(v.iloc[0]).strip()
                    else: acc = str(v).strip()
                
                name = ''
                if 'apellido y nombre' in row:
                    v = row['apellido y nombre']
                    if isinstance(v, pd.Series): name = str(v.iloc[0]).strip()
                    else: name = str(v).strip()

                if re.match(r'\d\.\d\.\d/\d{2}/\d{2}', acc) and name and name.lower() != 'nan':
                    total = 0
                    # Sum all compensation columns, handling potential duplicate names
                    for col_name, val in zip(df.columns, row.values):
                        c_str = str(col_name).strip().lower()
                        if c_str in ['bruto', 'no rem.', 'bono', 'sac', 'vacaciones', 'premios']:
                            try:
                                total += float(val) if pd.notnull(val) else 0
                            except:
                                pass
                    
                    if acc not in data[y][m_idx]: data[y][m_idx][acc] = []
                    data[y][m_idx][acc].append({'name': name, 'val': total})
                    if name: ALL_ACCOUNT_NAMES[acc] = name # Keep track for labels
    except Exception as e:
        print(f"Error parsing Excel: {e}")
    return data

SALARY_DETAILS = parse_salary_excel(os.path.join(DATOS_DIR, 'Detalle Sueldos.xlsx'))

def parse_ppto_excel(path):
    all_budget = {} # { account_code: [month0_val, month1_val, ... month11_val] }
    if not os.path.exists(path): return all_budget
    try:
        xl = pd.ExcelFile(path)
        for sheet in ['AR 2026', 'MX 2026', 'EEUU 2026']:
            if sheet not in xl.sheet_names: continue
            df = pd.read_excel(path, sheet_name=sheet, header=None)
            header_row = -1
            for r in range(min(12, len(df))):
                if 'Cuenta' in str(df.iloc[r, 0]):
                    header_row = r
                    break
            if header_row == -1: continue
            
            for r in range(header_row + 1, len(df)):
                code = str(df.iloc[r, 0]).strip()
                if not code or code == 'nan' or code == 'Cuenta': continue
                
                # Check if it's a valid account code pattern
                if not re.match(r'(\d\.\d\.\d/\d{2}/\d{2})', code):
                    # Some codes might be just 4.1.0/00/00
                    if not re.match(r'\d\.\d\.\d/\d{2}/\d{2}', code):
                        pass # Continue anyway, we'll try to use it
                
                if code not in all_budget:
                    all_budget[code] = [0.0] * 12
                
                name = str(df.iloc[r, 1]).strip()
                if 'Servicios Prestados' in name: continue
                if name and name.lower() != 'nan':
                    ALL_ACCOUNT_NAMES[code] = name
                
                for m in range(12):
                    # AR/MX usually have 4 columns per month (Real P/D, Ppto P/D)
                    # EEUU seems to have 6 columns per month (Real P/D, %, Ppto P/D, %)
                    if 'EEUU' in sheet:
                        col_idx = 7 + m * 6
                    else:
                        col_idx = 6 + m * 4
                        
                    if col_idx < df.shape[1]:
                        val = df.iloc[r, col_idx]
                        try:
                            all_budget[code][m] += float(val) if pd.notnull(val) else 0.0
                        except:
                            pass
    except Exception as e:
        print(f"Error parsing PPTO: {e}")
    return all_budget

PPTO_2026 = parse_ppto_excel(os.path.join(DATOS_DIR, 'PPTO.xlsx'))

def parse_num(s):
    if not s or str(s) == 'nan': return 0.0
    try:
        s = str(s).strip()
        neg = False
        if '(' in s and ')' in s:
            neg = True
            s = s.replace('(', '').replace(')', '')
        if s.startswith('-'):
            neg = True
            s = s[1:]
        
        s = s.replace('.', '').replace(',', '.')
        # Remove any non-numeric except dot
        s = re.sub(r'[^\d.]', '', s)
        val = float(s)
        return -val if neg else val
    except:
        return 0.0

def clean_data(obj):
    if isinstance(obj, dict):
        return {k: clean_data(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [clean_data(v) for v in obj]
    elif isinstance(obj, float):
        import math
        if math.isnan(obj) or math.isinf(obj):
            return 0.0
    return obj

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
AREA_KEY_MAP_PY = { '01': 'Impl', '02': 'I&D', '03': 'Admin', '04': 'Comerc', '07': 'Impst' }

# Map for sections based on the prefix
parent_names = {
    '01': 'Implementación',
    '02': 'Investigación y Desarrollo',
    '03': 'Administración',
    '04': 'Comercialización',
    '05': 'Financieros',
    '07': 'Impuestos'
}

I18N_DICT = {
    'es': {
        'title': '📊 Reporte Detallado Mensual (PDFs)',
        'filters': 'FILTROS',
        'currency': 'Moneda:',
        'year': 'Año:',
        'month': 'Mes:',
        'language': 'Idioma:',
        'all': 'Todos',
        'jan': 'Ene',
        'kpi_ing_ord': 'Ingresos por Venta de Licencias',
        'kpi_ing_ext': 'Ingresos Extraordinarios',
        'kpi_exp': 'Gastos Operativos',
        'kpi_net': 'EBITDA (Resultado Neto)',
        'kpi_mar': 'Margen EBITDA s/Ventas',
        'sec_results': 'Resultados Consolidados',
        'sec_chart1': 'Ingresos vs Gastos Mensuales',
        'sec_chart2': 'Composición Gastos',
        'sec_rates': 'Tipo de Cambio (BNA Vendedor - Cierre de Mes)',
        'sec_table': 'Reporte Detallado de Gastos por Área (Grid Mensual)',
        'sec_table_ppto': 'Reporte Detallado del Presupuesto',
        'col_code': 'Código',
        'col_concept': 'Concepto',
        'tot_exp': 'TOTAL GASTOS (Detallado)',
        'exp_of': 'GASTOS DE',
        'lbl_rev': 'Ingresos',
        'lbl_exp': 'Gastos',
        'months': ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic'],
        'short_areas': ['Impl','I&D','Admin','Comerc','Impuestos'],
        'mod_details_for': 'Detalles para',
        'mod_amount': 'Monto',
        'mod_total_sum': 'Suma Total',
        'mod_transactions': 'Transacciones',
        'mod_close': 'Cerrar',
        'mod_date': 'Fecha',
        'mod_asiento': 'Asiento',
        'mod_concept': 'Concepto',
        'mod_no_data': 'No se encontraron registros.',
        'col_ppto': 'PPT (Periodo)',
        'col_var': 'Var %',
        'areas': {
            '00_1': 'Ingresos Ordinarios',
            '00_2': 'Ingresos Extraordinarios',
            '01': 'Implementación',
            '02': 'Investigación y Desarrollo',
            '03': 'Administración',
            '04': 'Comercialización',
            '05': 'Financieros',
            '07': 'Impuestos'
        }
    },
    'en': {
        'title': '📊 Detailed Monthly Report (PDFs)',
        'filters': 'FILTERS',
        'currency': 'Currency:',
        'year': 'Year:',
        'month': 'Month:',
        'language': 'Language:',
        'all': 'All',
        'jan': 'Jan',
        'kpi_ing_ord': 'License Sales Revenue',
        'kpi_ing_ext': 'Extraordinary Revenue',
        'kpi_exp': 'Operating Expenses',
        'kpi_net': 'EBITDA (Net Income)',
        'kpi_mar': 'EBITDA Margin on Sales',
        'sec_results': 'Consolidated Results',
        'sec_chart1': 'Monthly Revenue vs Expenses',
        'sec_chart2': 'Expense Composition',
        'sec_rates': 'Exchange Rate (BNA Ask - Month End)',
        'sec_table': 'Detailed Area Expense Report (Monthly Grid)',
        'sec_table_ppto': 'Detailed Budget Report',
        'col_code': 'Code',
        'col_concept': 'Concept',
        'tot_exp': 'TOTAL EXPENSES (Detailed)',
        'exp_of': 'EXPENSES OF',
        'lbl_rev': 'Revenue',
        'lbl_exp': 'Expenses',
        'months': ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'],
        'short_areas': ['Impl','R&D','Admin','Sales','Taxes'],
        'mod_details_for': 'Details for',
        'mod_amount': 'Amount',
        'mod_total_sum': 'Total Sum',
        'mod_transactions': 'Transactions',
        'mod_close': 'Close',
        'mod_date': 'Date',
        'mod_asiento': 'Entry',
        'mod_concept': 'Concept',
        'mod_no_data': 'No records found.',
        'col_ppto': 'BGT (Period)',
        'col_var': 'Var %',
        'areas': {
            '00_1': 'Ordinary Incomes',
            '00_2': 'Extraordinary Incomes',
            '01': 'Implementation',
            '02': 'Research & Development',
            '03': 'Administration',
            '04': 'Commercialization',
            '05': 'Financials',
            '07': 'Taxes'
        },
        'accounts': {
            "Viáticos - Comercialización": "Travel - Sales",
            "Honorarios - I & D": "Fees - R&D",
            "Pago Autónomos": "Freelance Payments",
            "Impuesto a los Ingresos Brutos": "Gross Income Tax",
            "Seguros - Administración": "Insurance - Admin",
            "Sueldos - Administración": "Salaries - Admin",
            "Viáticos - Administración": "Travel - Admin",
            "Zoho y Avast -Implem.": "Zoho & Avast - Impl.",
            "Medina Prepaga- Administración": "Prepaid Medicine - Admin",
            "Capacitaciones - I & D": "Training - R&D",
            "Sueldos - Comercialización": "Salaries - Sales",
            "Honorarios Profesionales - I & D": "Professional Fees - R&D",
            "Cargas Sociales - Comercialización": "Social Security - Sales",
            "Honorarios Implem.": "Fees - Impl.",
            "Intereses y recargos impositivos": "Tax Interest and Surcharges",
            "Honorarios - Administración": "Fees - Admin",
            "Combustibe- Administración": "Fuel - Admin",
            "Resultado por FCI": "Mutual Fund Results",
            "Impuestos internos y varios": "Internal and Misc. Taxes",
            "Librería y Papelería - Administración": "Stationery - Admin",
            "Gastos Varios Personal- Administración": "Misc. Personnel Expenses - Admin",
            "Ganancia por LEC": "LEC Profit",
            "Cargas Sociales - Administración": "Social Security - Admin",
            "Costo de ventas": "Cost of Sales",
            "Publicidad - Comercialización": "Advertising - Sales",
            "Utilidad Venta Bienes de Uso": "Profit on Sale of Fixed Assets",
            "Insumos Computación - Administración": "Computer Supplies - Admin",
            "Telefonía Fija -Administración": "Landline Phone - Admin",
            "Ganancia Sepyme": "Sepyme Profit",
            "Ventas de Licencia Merlin Cloud": "Merlin Cloud License Sales",
            "Impuestos y tasas": "Taxes & Fees",
            "Sueldos y Jornales - I & D": "Salaries & Wages - R&D",
            "Telefonía Móvil- Administración": "Mobile Phone - Admin",
            "Mantenimiento - Administración": "Maintenance - Admin",
            "Abonos y Suscripciones (Amazon) - I & D": "Subscriptions (Amazon) - R&D",
            "Mantenimiento Implem.": "Maintenance - Impl.",
            "Diferencia de Cambio": "Exchange Difference",
            "Sueldos y Jornales -Implem.": "Salaries & Wages - Impl.",
            "Gastos Varios - Administración": "Misc. Expenses - Admin",
            "Cargas sociales - I & D": "Social Security - R&D",
            "Resultado Bonos": "Bonds Result",
            "Honorarios - Comercialización": "Fees - Sales",
            "Gastos Varios - Comercialización": "Misc. Expenses - Sales",
            "Cargas Sociales Implem.": "Social Security - Impl.",
            "Intereses y Gastos bancarios": "Bank Interest & Charges",
            "Abonos y Suscripciones Implem": "Subscriptions - Impl.",
            "Sistema de Gestión - Administración": "Management System - Admin",
            "Refrigerios y Supermercado -Administración": "Refreshments & Grocery - Admin",
            "Gastos México - Comercialización": "Mexico Expenses - Sales"
        }
    },
    'pt': {
        'title': '📊 Relatório Mensal Detalhado (PDFs)',
        'filters': 'FILTROS',
        'currency': 'Moeda:',
        'year': 'Ano:',
        'month': 'Mês:',
        'language': 'Idioma:',
        'all': 'Todos',
        'jan': 'Jan',
        'kpi_ing_ord': 'Receitas de Licenças',
        'kpi_ing_ext': 'Receitas Extraordinárias',
        'kpi_exp': 'Despesas Op.',
        'kpi_net': 'EBITDA (Resultado)',
        'kpi_mar': 'Margem EBITDA s/Vendas',
        'sec_results': 'Resultados Consolidados',
        'sec_chart1': 'Receitas vs Despesas Mensais',
        'sec_chart2': 'Composição de Despesas',
        'sec_rates': 'Taxa de Câmbio (BNA Venda - Fim do Mês)',
        'sec_table': 'Relatório Detalhado de Despesas por Área (Grade Mensal)',
        'sec_table_ppto': 'Relatório Detalhado do Orçamento',
        'col_code': 'Código',
        'col_concept': 'Conceito',
        'tot_exp': 'TOTAL DESPESAS (Detalhado)',
        'exp_of': 'DESPESAS DE',
        'lbl_rev': 'Receitas',
        'lbl_exp': 'Despesas',
        'months': ['Jan','Fev','Mar','Abr','Mai','Jun','Jul','Ago','Set','Out','Nov','Dez'],
        'short_areas': ['Impl','P&D','Admin','Vendas','Impostos'],
        'mod_details_for': 'Detalhes para',
        'mod_amount': 'Valor',
        'mod_total_sum': 'Soma Total',
        'mod_transactions': 'Transações',
        'mod_close': 'Fechar',
        'mod_date': 'Data',
        'mod_asiento': 'Assento',
        'mod_concept': 'Conceito',
        'mod_no_data': 'Nenhum registro encontrado.',
        'col_ppto': 'ORC (Período)',
        'col_var': 'Var %',
        'areas': {
            '00_1': 'Receitas Ordinárias',
            '00_2': 'Receitas Extraordinárias',
            '01': 'Implementação',
            '02': 'Pesquisa e Dev.',
            '03': 'Administração',
            '04': 'Comercialização',
            '05': 'Financeiro',
            '07': 'Impostos'
        },
        'accounts': {
            "Viáticos - Comercialización": "Viagens - Vendas",
            "Honorarios - I & D": "Honorários - P&D",
            "Pago Autónomos": "Pagamento a Autônomos",
            "Impuesto a los Ingresos Brutos": "Imposto sobre Receita Bruta",
            "Seguros - Administración": "Seguros - Admin",
            "Sueldos - Administración": "Salários - Admin",
            "Viáticos - Administración": "Viagens - Admin",
            "Zoho y Avast -Implem.": "Zoho e Avast - Impl.",
            "Medina Prepaga- Administración": "Plano de Saúde - Admin",
            "Capacitaciones - I & D": "Treinamentos - P&D",
            "Sueldos - Comercialización": "Salários - Vendas",
            "Honorarios Profesionales - I & D": "Honorários Profissionais - P&D",
            "Cargas Sociales - Comercialización": "Encargos Sociais - Vendas",
            "Honorarios Implem.": "Honorários - Impl.",
            "Intereses y recargos impositivos": "Juros e Multas Fiscais",
            "Honorarios - Administración": "Honorários - Admin",
            "Combustibe- Administración": "Combustível - Admin",
            "Resultado por FCI": "Resultado de Fundos de Investimento",
            "Impuestos internos y varios": "Impostos Internos e Diversos",
            "Librería y Papelería - Administración": "Papelaria - Admin",
            "Gastos Varios Personal- Administración": "Despesas Diversas com Pessoal - Admin",
            "Ganancia por LEC": "Lucro LEC",
            "Cargas Sociales - Administración": "Encargos Sociais - Admin",
            "Costo de ventas": "Custo de Vendas",
            "Publicidad - Comercialización": "Publicidade - Vendas",
            "Utilidad Venta Bienes de Uso": "Lucro na Venda de Ativos Imobilizados",
            "Insumos Computación - Administración": "Suprimentos de Informática - Admin",
            "Telefonía Fija -Administración": "Telefonia Fixa - Admin",
            "Ganancia Sepyme": "Lucro Sepyme",
            "Ventas de Licencia Merlin Cloud": "Vendas de Licença Merlin Cloud",
            "Impuestos y tasas": "Impostos e Taxas",
            "Sueldos y Jornales - I & D": "Salários e Ordenados - P&D",
            "Telefonía Móvil- Administración": "Telefonia Móvel - Admin",
            "Mantenimiento - Administración": "Manutenção - Admin",
            "Abonos y Suscripciones (Amazon) - I & D": "Assinaturas (Amazon) - P&D",
            "Mantenimiento Implem.": "Manutenção - Impl.",
            "Diferencia de Cambio": "Variação Cambial",
            "Sueldos y Jornales -Implem.": "Salários e Ordenados - Impl.",
            "Gastos Varios - Administración": "Despesas Diversas - Admin",
            "Cargas sociales - I & D": "Encargos Sociais - P&D",
            "Resultado Bonos": "Resultado em Títulos",
            "Honorarios - Comercialización": "Honorários - Vendas",
            "Gastos Varios - Comercialización": "Despesas Diversas - Vendas",
            "Cargas Sociales Implem.": "Encargos Sociais - Impl.",
            "Intereses y Gastos bancarios": "Juros e Despesas Bancárias",
            "Abonos y Suscripciones Implem": "Assinaturas - Impl.",
            "Sistema de Gestión - Administración": "Sistema de Gestão - Admin",
            "Refrigerios y Supermercado -Administración": "Lanches e Supermercado - Admin",
            "Gastos México - Comercialización": "Despesas México - Vendas"
        }
    }
}

def extract_pdf(path):
    d = {'ingresos': 0.0, 'gastos': 0.0, 'res': 0.0, 'areas_ppto': [0,0,0,0,0], 'det': {}}
    if not os.path.exists(path):
        return None
    try:
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join([p.extract_text() for p in reader.pages])
        for line in text.split('\n'):
            # Extract main metrics
            for code, k in keys.items():
                if code in line:
                    idx = line.find(code)
                    val = parse_num(line[:idx].strip().split()[-1])
                    if k == 'ingresos_ord':
                        d['ingresos'] += abs(val)
                    elif k == 'ingresos_ext':
                        d['ingresos'] += abs(val)
                    elif k == 'gastos':
                        d['gastos'] = val
                    else:
                        d['areas_ppto'][area_map[k]] += val
            
            # Extract line item details: 4.1.X or 4.2.1/XX/YY
            m_regex = re.search(r'(4\.[12]\.[1]\d?)/(\d{1,2})/(\d{1,2})', line)
            if m_regex:
                prefix = m_regex.group(1)
                sec_part = m_regex.group(2).zfill(2)
                sub = m_regex.group(3).zfill(2)
                code_full = f"{prefix}/{sec_part}/{sub}"
                
                if prefix == '4.1.1':
                    sec = '00_1'
                    is_detail = (sub != '00')
                elif prefix == '4.1.2':
                    sec = '00_2'
                    is_detail = not (sec_part == '00' and sub == '00')
                elif prefix == '4.2.1':
                    sec = sec_part
                    is_detail = (sub != '00')
                else:
                    is_detail = False

                if is_detail:
                    idx = line.find(code_full)
                    left_part = line[:idx].strip()
                    parts = left_part.split()
                    if parts:
                        val = parse_num(parts[-1])
                        if prefix.startswith('4.1'): # Ingresos
                            val = abs(val)
                        name = ' '.join(parts[:-1]).strip()
                        if 'Servicios Prestados' in name: continue
                        if val != 0:
                            if sec not in d['det']:
                                d['det'][sec] = {}
                            d['det'][sec][code_full] = {'name': name, 'val': val}
                            if name:
                                ALL_ACCOUNT_NAMES[code_full] = name

        d['res'] = d['ingresos'] - d['gastos']
        return d
    except Exception as e:
        print(f"Error reading {path}: {e}")
        return None

def convert_det(det, rate):
    if not rate: return {}
    new_det = {}
    for sec, items in det.items():
        new_det[sec] = {}
        for code, info in items.items():
            new_det[sec][code] = {'name': info['name'], 'val': info['val'] / rate}
    return new_det

# Process Years
data_ars_2025 = {'ingresos': [], 'gastos': [], 'res': [], 'areas': [], 'det': []}
data_usd_2025 = {'ingresos': [], 'gastos': [], 'res': [], 'areas': [], 'det': []}

for i, m in enumerate(MONTHS):
    path = os.path.join(DATOS_DIR, f'{i+1}_{m}.pdf')
    d = extract_pdf(path)
    if not d:
        d = {'ingresos': 0.0, 'gastos': 0.0, 'res': 0.0, 'areas_ppto': [0,0,0,0,0], 'det': {}}
    
    rate = RATES_2025[i]
    data_ars_2025['ingresos'].append(d['ingresos'])
    data_ars_2025['gastos'].append(d['gastos'])
    data_ars_2025['res'].append(d['res'])
    data_ars_2025['areas'].append(d['areas_ppto'])
    data_ars_2025['det'].append(d['det'])
    
    data_usd_2025['ingresos'].append(d['ingresos']/rate if rate else 0)
    data_usd_2025['gastos'].append(d['gastos']/rate if rate else 0)
    data_usd_2025['res'].append(d['res']/rate if rate else 0)
    data_usd_2025['areas'].append([v/rate for v in d['areas_ppto']] if rate else [0]*5)
    data_usd_2025['det'].append(convert_det(d['det'], rate))

# Process 2026 Real (iterate over 12 months)
data_ars_2026 = {'ingresos': [], 'gastos': [], 'res': [], 'areas': [], 'det': []}
data_usd_2026 = {'ingresos': [], 'gastos': [], 'res': [], 'areas': [], 'det': []}

for i in range(12):
    m_num = str(i+1).zfill(2)
    path = os.path.join(DATOS_DIR, f'{m_num}-2026.pdf')
    d = extract_pdf(path)
    if not d:
        d = {'ingresos': 0.0, 'gastos': 0.0, 'res': 0.0, 'areas_ppto': [0,0,0,0,0], 'det': {}}
    
    rate = RATE_2026_01 # Assuming static for now, or could use monthly rates if available
    
    data_ars_2026['ingresos'].append(d['ingresos'])
    data_ars_2026['gastos'].append(d['gastos'])
    data_ars_2026['res'].append(d['res'])
    data_ars_2026['areas'].append(d['areas_ppto'])
    data_ars_2026['det'].append(d['det'])
    
    data_usd_2026['ingresos'].append(d['ingresos']/rate if rate else 0)
    data_usd_2026['gastos'].append(d['gastos']/rate if rate else 0)
    data_usd_2026['res'].append(d['res']/rate if rate else 0)
    data_usd_2026['areas'].append([v/rate for v in d['areas_ppto']] if rate else [0]*5)
    data_usd_2026['det'].append(convert_det(d['det'], rate))

def prepare_ppto_structured(raw_ppto, all_names):
    res_usd = {
        'ingresos': [0.0]*12, 'gastos': [0.0]*12, 'res': [0.0]*12,
        'areas': [[0.0]*5 for _ in range(12)],
        'det': [{} for _ in range(12)]
    }
    for code, m_vals in raw_ppto.items():
        m_regex = re.search(r'(4\.[12]\.[12])/(\d{2})/(\d{2})', code)
        if not m_regex: continue
        prefix = m_regex.group(1)
        sec_part = m_regex.group(2)
        sub = m_regex.group(3)
        
        if prefix == '4.1.1': sec = '00_1'; is_detail = (sub != '00')
        elif prefix == '4.1.2': sec = '00_2'; is_detail = not (sec_part == '00' and sub == '00')
        elif prefix == '4.2.1': 
            sec = sec_part
            is_detail = (sub != '00')
        else: continue

        for i in range(12):
            v = m_vals[i]
            if v == 0: continue
            if is_detail:
                if sec not in res_usd['det'][i]: res_usd['det'][i][sec] = {}
                name = all_names.get(code, code)
                res_usd['det'][i][sec][code] = {'name': name, 'val': abs(v)}
            
            # Aggregate totals for KPIs
            if prefix.startswith('4.1'):
                res_usd['ingresos'][i] += abs(v)
            elif prefix == '4.2.0' or prefix == '4.2.1':
                if prefix == '4.2.1' and sub != '00':
                    res_usd['gastos'][i] += abs(v)
                    area_name = AREA_KEY_MAP_PY.get(sec)
                    if area_name in area_map:
                        res_usd['areas'][i][area_map[area_name]] += abs(v)
    
    for i in range(12):
        res_usd['res'][i] = res_usd['ingresos'][i] - res_usd['gastos'][i]
    return res_usd

data_usd_ppto_2026 = prepare_ppto_structured(PPTO_2026, ALL_ACCOUNT_NAMES)

# Simple ARS conversion for PPTO using current rate or 1:1 if not available
def convert_ppto_to_ars(ppto_usd, rate):
    res_ars = json.loads(json.dumps(ppto_usd))
    for i in range(12):
        res_ars['ingresos'][i] *= rate
        res_ars['gastos'][i] *= rate
        res_ars['res'][i] *= rate
        res_ars['areas'][i] = [v * rate for v in res_ars['areas'][i]]
        for sec in res_ars['det'][i]:
            for code in res_ars['det'][i][sec]:
                res_ars['det'][i][sec][code]['val'] *= rate
    return res_ars

data_ars_ppto_2026 = convert_ppto_to_ars(data_usd_ppto_2026, RATE_2026_01)

full_data = {
    'real': {
        'ars': {'2025': data_ars_2025, '2026': data_ars_2026},
        'usd': {'2025': data_usd_2025, '2026': data_usd_2026},
    },
    'ppto': {
        'ars': {'2026': data_ars_ppto_2026},
        'usd': {'2026': data_usd_ppto_2026},
    },
    'mayores_2025': MAYORES_2025,
    'salary_details': SALARY_DETAILS
}
full_data = clean_data(full_data)

html = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>Merlin Data Quality | EERR Histórico Detallado</title>
<script src="https://cdn.tailwindcss.com"></script>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2.2.0"></script>
<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@400;600;700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet"/>
<style>
/* ANTIGRAVITY UI SYSTEM FOR MERLIN EERR (ANALYSIS) */
:root {{
  --m-blue: #3475fb;
  --m-dark: #0B0E14;
  --m-bg: #0B0E14;
  --m-glass: rgba(11, 14, 20, 0.7);
  --m-glass-hover: rgba(11, 14, 20, 0.85);
  --m-brd: rgba(255, 255, 255, 0.2);
  --m-txt: #e2e8f0;
  --m-txt-bright: #ffffff;
  --m-mut: #94a3b8;
  --m-coral: #ff2a5f;
  --m-cyan: #28DFFD;
}}
.light-theme {{
  --m-bg: #ffffff;
  --m-dark: #f1f5f9;
  --m-glass: rgba(255, 255, 255, 0.95);
  --m-glass-hover: rgba(255, 255, 255, 1);
  --m-brd: rgba(0, 0, 0, 0.22);
  --m-txt: #0f172a;
  --m-txt-bright: #000000;
  --m-mut: #475569;
  --m-blue: #2563eb;
  --m-coral: #b91c1c;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  font-family: 'Inter', sans-serif;
  background-color: var(--m-bg);
  background-image: 
    radial-gradient(circle at 0% 0%, rgba(52, 117, 251, 0.08) 0%, transparent 40%),
    radial-gradient(circle at 100% 100%, rgba(52, 117, 251, 0.05) 0%, transparent 40%);
  background-attachment: fixed;
  color: var(--m-txt);
  min-height: 100vh;
}}
h1, h2, h3, .f-mont {{ font-family: 'Montserrat', sans-serif; color: var(--m-txt-bright); }}

/* Scrollbar */
::-webkit-scrollbar {{ width: 8px; height: 8px; }}
::-webkit-scrollbar-track {{ background: rgba(0, 0, 0, 0.2); }}
::-webkit-scrollbar-thumb {{ background: rgba(255, 255, 255, 0.1); border-radius: 4px; }}
::-webkit-scrollbar-thumb:hover {{ background: var(--m-blue); }}

.header-bg {{
  background: rgba(11, 14, 20, 0.8);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--m-brd);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.4);
}}

.card {{
  background: var(--m-glass);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  border: 1px solid var(--m-brd);
  border-top: 1px solid rgba(255, 255, 255, 0.3);
  border-radius: 12px;
  padding: 20px;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 20px 40px rgba(0, 0, 0, 0.6);
  margin-bottom: 24px;
}}
.card:hover {{
  transform: translateY(-2px);
  box-shadow: 0 30px 60px rgba(0, 0, 0, 0.7), 0 0 20px rgba(52, 117, 251, 0.15);
  border-color: rgba(52, 117, 251, 0.4);
  background: var(--m-glass-hover);
}}

.kpi-title {{ font-size: 11px; color: var(--m-mut); font-weight: 700; text-transform: uppercase; letter-spacing: 1px; min-height: 28px; }}
.kpi-value {{ font-family: 'Montserrat'; font-size: 26px; font-weight: 800; color: var(--m-txt-bright); margin: 4px 0; }}
.s-title {{ font-family: 'Montserrat'; font-size: 18px; font-weight: 800; color: var(--m-txt-bright); margin-bottom: 16px; letter-spacing: -0.02em; }}

.btn {{
  padding: 8px 16px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.2s;
  border: 1px solid transparent;
  font-family: 'Montserrat';
}}
.btn-off {{
  background: rgba(255, 255, 255, 0.05);
  color: var(--m-mut);
  border: 1px solid var(--m-brd);
}}
.btn-off:hover {{ background: rgba(255, 255, 255, 0.1); color: #fff; }}
.btn-on {{
  background: linear-gradient(135deg, var(--m-blue) 0%, #1e5cef 100%);
  color: #fff;
  box-shadow: 0 0 10px rgba(52, 117, 251, 0.3);
}}

select {{
  font-family: 'Inter';
  font-size: 12px;
  padding: 6px;
  border-radius: 6px;
  border: 1px solid var(--m-brd);
  background: var(--m-dark);
  color: #fff;
  outline: none;
}}
.light-theme select {{
  background: #ffffff;
}}

/* Animations */
.fade-in {{
  animation: fade-in-from-bottom 400ms ease-out forwards;
}}
.stagger-1 {{ animation-delay: 50ms; }}
.stagger-2 {{ animation-delay: 100ms; }}
.stagger-3 {{ animation-delay: 150ms; }}
.stagger-4 {{ animation-delay: 200ms; }}

@keyframes fade-in-from-bottom {{
  from {{ opacity: 0; transform: translateY(8px); }}
  to   {{ opacity: 1; transform: translateY(0); }}
}}

/* Detailed Table */
.det-table {{ width: 100%; border-collapse: collapse; font-size: 12px; white-space: nowrap; }}
.det-table th {{
  padding: 12px;
  border-bottom: 2px solid var(--m-blue);
  color: var(--m-mut);
  font-family: 'Montserrat';
  font-size: 11px;
  text-align: right;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  background: rgba(0, 0, 0, 0.2);
}}
.det-table td {{ padding: 10px; border-bottom: 1px solid rgba(255, 255, 255, 0.05); text-align: right; color: var(--m-txt); }}
.det-table th:first-child, .det-table td:first-child {{ text-align: left; }}

.row-header {{
  font-weight: 700;
  background: rgba(52, 117, 251, 0.05);
  color: var(--m-txt-bright);
  font-size: 13px;
  cursor: pointer;
  user-select: none;
}}
.row-header:hover {{ background: rgba(52, 117, 251, 0.1); }}

.arrow-icon {{ display: inline-block; margin-right: 8px; font-size: 10px; width: 12px; text-align: center; color: var(--m-blue); }}
.row-item {{ color: var(--m-txt); transition: background 0.2s; }}
.row-item:hover {{ background: rgba(255, 255, 255, 0.02); }}

.row-total {{
  font-weight: 800;
  background: rgba(52, 117, 251, 0.1);
  color: var(--m-cyan);
  border-top: 2px solid var(--m-blue);
  font-size: 14px;
}}
/* Modal override for dark mode */
#modal-details .bg-white {{ background-color: var(--m-dark) !important; color: var(--m-txt) !important; border: 1px solid var(--m-brd); }}
#modal-details .bg-gray-50 {{ background-color: rgba(255, 255, 255, 0.05) !important; color: var(--m-txt-bright) !important; }}
#modal-details .text-slate-800 {{ color: var(--m-txt-bright) !important; }}
#modal-details .text-slate-500 {{ color: var(--m-mut) !important; }}
#modal-details .bg-slate-100 {{ background-color: rgba(255, 255, 255, 0.1) !important; color: var(--m-mut) !important; }}
#modal-details .bg-white.shadow-sm {{ background-color: var(--m-dark) !important; }}
#modal-tbody td {{ border-bottom-color: rgba(255, 255, 255, 0.05); }}
</style>
</head>
<body>
<!-- MODAL -->
<div id="modal-details" class="fixed inset-0 bg-black/50 hidden z-[100] flex items-center justify-center p-4">
  <div class="bg-white rounded-xl shadow-2xl max-w-4xl w-full max-h-[85vh] flex flex-col overflow-hidden">
    <div class="p-4 border-b flex justify-between items-center bg-gray-50">
      <div>
        <h3 id="modal-title" class="font-bold text-lg text-slate-800">Detalles de la Cuenta</h3>
        <p id="modal-subtitle" class="text-sm text-slate-500"></p>
      </div>
      <button onclick="closeModal()" class="text-slate-400 hover:text-slate-600 text-2xl font-bold">&times;</button>
    </div>
    <div class="p-0 overflow-auto flex-1">
      <table class="w-full text-left text-xs border-collapse">
        <thead class="sticky top-0 bg-white shadow-sm">
          <tr class="bg-slate-100 text-slate-600 font-bold">
            <th class="p-3 border-b cursor-pointer hover:bg-slate-200" onclick="sortModal('date')" id="mod-h-date">Fecha ↕</th>
            <th class="p-3 border-b" id="mod-h-asiento">Asiento</th>
            <th class="p-3 border-b" id="mod-h-concept">Concepto</th>
            <th class="p-3 border-b text-right cursor-pointer hover:bg-slate-200" id="modal-header-amount" onclick="sortModal('val')">Monto (ARS) ↕</th>
          </tr>
        </thead>
        <tbody id="modal-tbody"></tbody>
      </table>
    </div>
    <div class="p-4 border-t bg-gray-50 flex justify-between items-center">
        <div class="flex flex-col">
            <span class="text-xs font-semibold text-slate-500"><span id="mod-l-trans">Transacciones</span>: <span id="modal-total-count" class="text-slate-700">0</span></span>
            <span class="text-sm font-extrabold text-slate-800"><span id="modal-total-label">Suma Total</span>: <span id="modal-total-sum" class="text-emerald-700">0,00</span></span>
        </div>
        <button onclick="closeModal()" id="mod-btn-close" class="bg-slate-800 text-white px-6 py-2 rounded-lg font-semibold hover:bg-slate-700 transition-colors">Cerrar</button>
    </div>
  </div>
</div>

<header class="header-bg sticky top-0 z-50 px-6 py-4">
  <div style="max-width:1600px;margin:0 auto;display:flex;align-items:center;justify-content:space-between">
    <div style="font-family:'Montserrat';font-size:24px;font-weight:800;color:#fff;letter-spacing:-0.5px">
      merlin<span style="font-weight:400;font-size:16px;margin-left:6px;opacity:0.9">data quality</span>
    </div>
    <div style="color:#fff; font-family:'Montserrat'; font-weight:600;" data-i18n="title">📊 Reporte Detallado Mensual (PDFs)</div>
    <div style="display:flex; gap:16px; align-items:center;">
       <button onclick="toggleTheme()" class="btn-off" style="border-radius:50%; width:36px; height:36px; padding:0; display:flex; align-items:center; justify-content:center;" title="Cambiar Tema">
         💡
       </button>
       <div style="display:flex; flex-direction:column; align-items:center; gap:2px;">
         <label for="bg-color-det" style="font-size:10px; color:rgba(255,255,255,0.7); font-weight:bold; letter-spacing:0.5px;">FONDO</label>
         <input type="color" id="bg-color-det" value="#0B0E14" oninput="document.documentElement.style.setProperty('--m-bg', this.value)" style="width:28px; height:28px; padding:0; border:1px solid rgba(255,255,255,0.2); border-radius:4px; cursor:pointer; background:transparent;" title="Elegir color de fondo">
       </div>
       <div style="background:rgba(255,255,255,0.1); padding:4px; border-radius:10px; display:flex; gap:4px;">
          <button id="view-real" onclick="setView('real')" class="px-4 py-1.5 rounded-lg font-bold transition-all bg-white text-blue-700 shadow-sm">REAL</button>
          <button id="view-ppto" onclick="setView('ppto')" class="px-4 py-1.5 rounded-lg font-bold transition-all text-white/80 hover:text-white">PPTO</button>
       </div>
       <button onclick="refreshDetailed()" class="bg-orange-500 hover:bg-orange-600 text-white px-4 py-2 rounded-xl font-bold transition-all shadow-md flex items-center gap-2">
         🔄 ACTUALIZAR
      </button>
    </div>
  </div>
</header>
<main style="max-width:1600px;margin:20px auto;padding:0 20px 48px">

<!-- FILTERS -->
<div class="card" style="padding:12px 20px;display:flex;gap:20px;align-items:center; flex-wrap:wrap;">
  <span class="f-mont" style="font-size:13px;font-weight:700;color:var(--m-blue)" data-i18n="filters">FILTROS</span>
  
  <div style="display:flex;gap:6px;align-items:center">
    <span style="font-size:12px;font-weight:600;color:var(--m-mut)" data-i18n="currency">Moneda:</span>
    <button class="btn btn-on" id="btn-usd" onclick="setCur('usd')">USD</button>
    <button class="btn btn-off" id="btn-ars" onclick="setCur('ars')">ARS</button>
  </div>
  <div style="width:1px;height:24px;background:var(--m-brd)"></div>

  <div style="display:flex;gap:6px;align-items:center">
    <span style="font-size:12px;font-weight:600;color:var(--m-mut)" data-i18n="year">Año:</span>
    <button class="btn btn-on" id="yr-all" onclick="setYr('all')" data-i18n="all">Todos</button>
    <button class="btn btn-off" id="yr-2025" onclick="setYr('2025')">2025</button>
    <button class="btn btn-off" id="yr-2026" onclick="setYr('2026')">2026</button>
  </div>
  <div style="width:1px;height:24px;background:var(--m-brd)"></div>

  <div style="display:flex;gap:4px;align-items:center">
    <span style="font-size:12px;font-weight:600;color:var(--m-mut)">Q:</span>
    <button class="btn btn-off" style="padding:4px 10px;" onclick="setQ(1)">Q1</button>
    <button class="btn btn-off" style="padding:4px 10px;" onclick="setQ(2)">Q2</button>
    <button class="btn btn-off" style="padding:4px 10px;" onclick="setQ(3)">Q3</button>
    <button class="btn btn-off" style="padding:4px 10px;" onclick="setQ(4)">Q4</button>
  </div>
  <div style="width:1px;height:24px;background:var(--m-brd)"></div>

  <div style="display:flex;gap:6px;align-items:center">
    <span style="font-size:12px;font-weight:600;color:var(--m-mut)" data-i18n="month">Mes:</span>
    <select id="sel-from" onchange="upd()"></select>
    <span style="color:#cbd5e1;font-weight:bold">→</span>
    <select id="sel-to" onchange="upd()"></select>
  </div>
  
  <div style="width:1px;height:24px;background:var(--m-brd)"></div>
  <div style="display:flex;gap:6px;align-items:center">
    <span style="font-size:12px;font-weight:600;color:var(--m-mut)" data-i18n="language">Idioma:</span>
    <button class="btn btn-on" id="lang-es" onclick="setLang('es')">ES</button>
    <button class="btn btn-off" id="lang-en" onclick="setLang('en')">EN</button>
    <button class="btn btn-off" id="lang-pt" onclick="setLang('pt')">PT</button>
  </div>
</div>

<div class="s-title" data-i18n="sec_results">Resultados Consolidados</div>
<div style="display:grid;grid-template-columns:repeat(5,1fr);gap:20px;margin-bottom:24px">
  <div class="card" style="margin-bottom:0"><div class="kpi-title" data-i18n="kpi_ing_ord">Venta de Licencias</div><div class="kpi-value" id="k-ing-ord"></div></div>
  <div class="card" style="margin-bottom:0"><div class="kpi-title" data-i18n="kpi_ing_ext">Ingresos Extra</div><div class="kpi-value" id="k-ing-ext"></div></div>
  <div class="card" style="margin-bottom:0"><div class="kpi-title" data-i18n="kpi_exp">Gastos Operativos</div><div class="kpi-value" id="k-gas" style="color:var(--m-coral)"></div></div>
  <div class="card" style="margin-bottom:0"><div class="kpi-title" data-i18n="kpi_net">Resultado Neto</div><div class="kpi-value" id="k-res"></div></div>
  <div class="card" style="margin-bottom:0"><div class="kpi-title" data-i18n="kpi_mar">Margen</div><div class="kpi-value" id="k-mar"></div></div>
</div>

<div style="display:grid;grid-template-columns:2fr 1fr;gap:20px;margin-bottom:24px">
  <div class="card" style="margin-bottom:0"><div class="s-title" style="font-size:14px">Comparativa Mensual</div><div style="position:relative;height:280px"><canvas id="c-bar"></canvas></div></div>
  <div class="card" style="margin-bottom:0"><div class="s-title" style="font-size:14px">Composición de Gastos</div><div style="position:relative;height:280px"><canvas id="c-donut"></canvas></div></div>
</div>

<!-- EXCHANGE RATES -->
<div class="card" style="padding:20px;">
  <div class="s-title" style="font-size:16px; margin-bottom:12px;">Indicadores Económicos (Argentina)</div>
  <div style="overflow-x:auto; border: 1px solid #e2e8f0; border-radius: 8px;">
    <table style="width:100%; border-collapse: collapse; font-size: 11px;">
      <thead><tr id="rate-row-months" style="background:#f8fafc; border-bottom:1px solid #e2e8f0;"></tr></thead>
      <tbody>
        <tr id="rate-row-values"></tr>
        <tr id="rate-row-ipc" style="background:#fefce8/30;"></tr>
      </tbody>
    </table>
  </div>
</div>

<!-- DETAILED TABLE -->
<div class="card" style="padding:30px;">
  <div id="sec-table-title" class="s-title" style="font-size:24px; text-align:center; margin-top:10px; margin-bottom:30px;" data-i18n="sec_table">Reporte Detallado de Gastos por Área (Grid Mensual)</div>
  <div id="top-scroll-container" style="overflow-x:auto; overflow-y:hidden; height:18px; margin-bottom: 2px; border-radius: 9px; opacity: 0.8;">
    <div id="top-scroll-filler" style="height:1px;"></div>
  </div>
  <div id="table-container" style="overflow-x:auto;">
    <table class="det-table" id="table-det">
      <thead id="det-head"></thead>
      <tbody id="det-body"></tbody>
    </table>
  </div>
</div>

</main>

<script>
const RAW = {json.dumps(full_data)};
const I18N = {json.dumps(I18N_DICT)};
const AREA_KEY_MAP = {{ '01': 'Impl', '02': 'I&D', '03': 'Admin', '04': 'Comerc', '07': 'Impst' }};
const AREA_MAP_JS = {{'Impl':0, 'I&D':1, 'Admin':2, 'Comerc':3, 'Impst':4}};

// Robust initialization of RAW components 
if (!RAW.salary_details) RAW.salary_details = {{ '2025': {{}}, '2026': {{}} }};
RAW.ppto_2026 = {{}};
try {{
    if (RAW.ppto && RAW.ppto.usd && RAW.ppto.usd['2026'] && RAW.ppto.usd['2026'].det) {{
        RAW.ppto.usd['2026'].det.forEach((mon, mIdx) => {{
            for (const [sec, items] of Object.entries(mon)) {{
                for (const [code, info] of Object.entries(items)) {{
                    if (!RAW.ppto_2026[code]) RAW.ppto_2026[code] = new Array(12).fill(0);
                    RAW.ppto_2026[code][mIdx] = info.val;
                    
                    // Aggregate area totals for budget KPIs if needed
                    const areaCode = AREA_KEY_MAP[sec];
                    if (areaCode && AREA_MAP_JS[areaCode] !== undefined) {{
                       if (!RAW.ppto.usd['2026'].areas[mIdx]) RAW.ppto.usd['2026'].areas[mIdx] = [0,0,0,0,0];
                    }}
                }}
            }}
        }});
    }}
}} catch(e) {{
    console.error("Error processing budget data:", e);
}}

const RATES = {{
    '2025': {RATES_2025},
    '2026': new Array(12).fill({RATE_2026_01})
}};

const INFLATION = {{
    '2025': {IPC_2025},
    '2026': {IPC_2026}
}};

let cur = 'usd';
let yrMode = '2025'; 
let lang = 'es';
let viewMode = 'real';
let modalData = [];
let modalSort = {{ col: 'val', dir: -1 }};
let modalMIdx = 0;

function setView(v) {{
  viewMode = v;
  document.getElementById('view-real').className = v==='real' ? 'bg-white/20 hover:bg-white/30 text-white px-4 py-1.5 rounded-lg font-bold border border-white/40' : 'bg-transparent text-white/70 px-4 py-1.5 rounded-lg font-bold hover:bg-white/10';
  document.getElementById('view-ppto').className = v==='ppto' ? 'bg-white/20 hover:bg-white/30 text-white px-4 py-1.5 rounded-lg font-bold border border-white/40' : 'bg-transparent text-white/70 px-4 py-1.5 rounded-lg font-bold hover:bg-white/10';
  
  if (v === 'ppto') {{
      yrMode = '2026';
      document.getElementById('yr-all').style.display = 'none';
      document.getElementById('yr-2025').style.display = 'none';
      setYr('2026');
  }} else {{
      document.getElementById('yr-all').style.display = 'inline-block';
      document.getElementById('yr-2025').style.display = 'inline-block';
  }}
  upd();
}}

async function refreshDetailed() {{
  alert("� Para actualizar los datos con los últimos cambios en los archivos Excel/PDF, por favor ejecute nuevamente el script desde su terminal:\n\npython generar_dash_analisis.py");
}}

function setLang(l) {{
  lang = l;
  ['es','en','pt'].forEach(v => document.getElementById('lang-'+v).className = v===l?'btn btn-on':'btn btn-off');
  
  // Update static text
  document.querySelectorAll('[data-i18n]').forEach(el => {{
     const key = el.getAttribute('data-i18n');
     if(I18N[lang] && I18N[lang][key]) el.textContent = I18N[lang][key];
  }});
  
  initSels();
  upd();
}}

function openDetails(code, name, mIdx, mLabel) {{
  modalMIdx = mIdx;
  const yearIdx = Math.floor(mIdx / 12);
  const monIdxInYear = mIdx % 12;
  
  if (yearIdx === 2025 || yearIdx === 2026) {{
      const yearSalData = RAW.salary_details[yearIdx] || {{}};
      const monSalData = yearSalData[monIdxInYear] || {{}};
      const salDetails = monSalData[code] || [];
      
      if (salDetails.length > 0) {{
          modalData = salDetails.map(s => ({{
              date: `01/${{(monIdxInYear+1).toString().padStart(2,'0')}}/${{yearIdx.toString().slice(-2)}}`,
              asiento: '-',
              concept: s.name,
              val: s.val
          }}));
      }} else if (yearIdx === 2025) {{
          modalData = (RAW.mayores_2025 && RAW.mayores_2025[code]) ? JSON.parse(JSON.stringify(RAW.mayores_2025[code][monIdxInYear])) : [];
      }} else {{
          modalData = [];
      }}
  }} else {{
      modalData = [];
  }}

  const tName = (I18N[lang].accounts && I18N[lang].accounts[name]) ? I18N[lang].accounts[name] : name;
  document.getElementById('modal-title').textContent = tName;
  document.getElementById('modal-subtitle').textContent = `${{I18N[lang].mod_details_for}} ${{mLabel}} (${{cur.toUpperCase()}})`;
  
  renderModalBody();
  document.getElementById('modal-details').classList.remove('hidden');
  document.body.style.overflow = 'hidden';
}}

function renderModalBody() {{
  const tbody = document.getElementById('modal-tbody');
  const tr = I18N[lang];
  const isUSD = (cur === 'usd');
  const yearIdx = Math.floor(modalMIdx / 12);
  const monIdxInYear = modalMIdx % 12;
  const rate = (RATES[yearIdx] && RATES[yearIdx][monIdxInYear]) ? RATES[yearIdx][monIdxInYear] : RATES['2025'][11];
  const curLabel = isUSD ? 'USD' : 'ARS';
  
  document.getElementById('mod-h-date').textContent = tr.mod_date + ' ↕';
  document.getElementById('mod-h-asiento').textContent = tr.mod_asiento;
  document.getElementById('mod-h-concept').textContent = tr.mod_concept;
  document.getElementById('modal-header-amount').textContent = `${{tr.mod_amount}} (${{curLabel}}) ↕`;
  document.getElementById('modal-total-label').textContent = `${{tr.mod_total_sum}} (${{curLabel}})`;
  document.getElementById('mod-l-trans').textContent = tr.mod_transactions;
  document.getElementById('mod-btn-close').textContent = tr.mod_close;

  tbody.innerHTML = '';
  
  if (modalData.length > 0) {{
      let totalSum = 0;
      modalData.forEach(t => {{
          let dispVal = isUSD ? (t.val / rate) : t.val;
          totalSum += dispVal;
          const trRow = document.createElement('tr');
          trRow.className = 'border-b border-gray-300 hover:bg-slate-50 transition-colors';
          trRow.innerHTML = `
              <td class="p-3 text-slate-600 font-mono">${{t.date}}</td>
              <td class="p-3 text-slate-500 font-mono">${{t.asiento}}</td>
              <td class="p-3 font-medium text-slate-700 whitespace-normal text-xs">${{t.concept}}</td>
              <td class="p-3 text-right font-mono font-bold ${{t.val >= 0 ? 'text-emerald-600' : 'text-rose-600'}}">
                ${{dispVal.toLocaleString('es-AR', {{minimumFractionDigits: 2, maximumFractionDigits: 2}})}}
              </td>
          `;
          tbody.appendChild(trRow);
      }});
      
      document.getElementById('modal-total-count').textContent = modalData.length;
      document.getElementById('modal-total-sum').textContent = totalSum.toLocaleString('es-AR', {{minimumFractionDigits: 2, maximumFractionDigits: 2}});
      document.getElementById('modal-total-sum').className = totalSum >= 0 ? 'text-emerald-700' : 'text-rose-700';
  }} else {{
      tbody.innerHTML = `<tr><td colspan="4" class="p-8 text-center text-slate-400 italic font-medium">${{tr.mod_no_data}}</td></tr>`;
      document.getElementById('modal-total-count').textContent = '0';
      document.getElementById('modal-total-sum').textContent = '0,00';
  }}
}}

function sortModal(col) {{
  if (modalSort.col === col) {{
      modalSort.dir *= -1;
  }} else {{
      modalSort.col = col;
      modalSort.dir = -1;
  }}
  
  modalData.sort((a, b) => {{
      let v1 = a[col];
      let v2 = b[col];
      if (col === 'date') {{
          // DD/MM/YY to YYYYMMDD
          const p1 = v1.split('/');
          v1 = `20${{p1[2]}}${{p1[1].padStart(2,'0')}}${{p1[0].padStart(2,'0')}}`;
          const p2 = v2.split('/');
          v2 = `20${{p2[2]}}${{p2[1].padStart(2,'0')}}${{p2[0].padStart(2,'0')}}`;
      }}
      if (v1 < v2) return -1 * modalSort.dir;
      if (v1 > v2) return 1 * modalSort.dir;
      return 0;
  }});
  
  renderModalBody();
}}

function closeModal() {{
  document.getElementById('modal-details').classList.add('hidden');
  document.body.style.overflow = '';
}}

// Populates selects based on year
function initSels() {{
  const sf = document.getElementById('sel-from');
  const st = document.getElementById('sel-to');
  const tr = I18N[lang];
  let opts = "";
  if (yrMode === '2025' || yrMode === 'all') {{
    for(let i=0; i<12; i++) opts += `<option value="2025-${{i}}">2025 ${{tr.months[i]}}</option>`;
  }}
  if (yrMode === '2026' || yrMode === 'all') {{
    for(let i=0; i<12; i++) opts += `<option value="2026-${{i}}">2026 ${{tr.months[i]}}</option>`;
  }}
  sf.innerHTML = opts; st.innerHTML = opts;
  sf.selectedIndex = 0; st.selectedIndex = st.options.length - 1;
  renderRates();
  renderInflation();
}}

function renderRates() {{
  const tr = I18N[lang];
  const mNames = tr.months;
  const rates = RATES[yrMode] || [];
  
  document.getElementById('rate-row-months').innerHTML = `<th style="padding:10px; text-align:left; color:#94a3b8; text-transform:uppercase; font-size:9px;">Mes</th>` + 
    mNames.map(m => `<th style="padding:10px; text-align:center; font-weight:800; color:#475569;">${{m.substring(0,3).toUpperCase()}}</th>`).join('');
    
  document.getElementById('rate-row-values').innerHTML = `<td style="padding:10px; font-weight:700; color:#64748b; background:#f8fafc;">TC (BNA)</td>` + 
    rates.map(r => `<td style="padding:10px; text-align:center; color:var(--m-blue); font-weight:700;">${{r.toLocaleString('es-AR', {{minimumFractionDigits: 2}})}}</td>`).join('');
}}

function renderInflation() {{
  const ipc = INFLATION[yrMode] || [];
  document.getElementById('rate-row-ipc').innerHTML = `<td style="padding:10px; font-weight:700; color:#854d0e; background:#fefce8;">IPC (INDEC)</td>` + 
    ipc.map((v, i) => {{
      const valStr = v > 0 ? v.toFixed(1) + '%' : (yrMode === '2026' && i === 2 ? '<span style="font-size:9px; color:#a1a1aa; font-style:italic;">14/04</span>' : '-');
      return `<td style="padding:10px; text-align:center; color:#a16207; font-weight:700;">${{valStr}}</td>`;
    }}).join('');
}}

function setCur(c) {{
  cur = c; 
  document.getElementById('btn-usd').className = c==='usd'?'btn btn-on':'btn btn-off';
  document.getElementById('btn-ars').className = c==='ars'?'btn btn-on':'btn btn-off';
  upd();
}}

function setYr(y) {{
  yrMode = y;
  ['all','2025','2026'].forEach(v => document.getElementById('yr-'+v).className = v===y?'btn btn-on':'btn btn-off');
  initSels();
  upd();
}}

function setQ(q) {{
  if (yrMode === '2026') return;
  const sf = document.getElementById('sel-from');
  const st = document.getElementById('sel-to');
  const y = '2025'; // Mapping for 2025
  if (q === 1) {{ sf.value = y + '-0'; st.value = y + '-2'; }}
  else if (q === 2) {{ sf.value = y + '-3'; st.value = y + '-5'; }}
  else if (q === 3) {{ sf.value = y + '-6'; st.value = y + '-8'; }}
  else if (q === 4) {{ sf.value = y + '-9'; st.value = y + '-11'; }}
  upd();
}}

let cBar, cDonut;
Chart.register(ChartDataLabels);
Chart.defaults.color = '#94a3b8'; Chart.defaults.font.family = 'Inter'; Chart.defaults.font.size = 12;

function fmt(v){{
  const pref = cur==='usd'? 'USD ' : '$ ';
  return (v<0?'-':'') + pref + Math.abs(v).toLocaleString('es-AR',{{maximumFractionDigits:0}});
}}
const tOpts = {{
  backgroundColor: 'rgba(255,255,255,0.95)',
  titleColor: '#1e293b',
  bodyColor: '#1e293b',
  borderColor: '#e2e8f0',
  borderWidth: 1,
  padding: 12,
  cornerRadius: 8,
  callbacks: {{ label: c => (c.dataset.label||c.label)+': '+fmt(c.parsed.y || c.parsed) }}
}};

function upd() {{
  const sf = document.getElementById('sel-from').value; 
  const st = document.getElementById('sel-to').value;

  const tr = I18N[lang];
  let ing=[], gas=[], res=[], labels=[];
  let sumArea = [0,0,0,0,0];
  let aggDet = {{}}; // aggregated detailed accounts mapped by month index
  let monthsInRange = [];
  
  const oVal = (s) => parseInt(s.split('-')[0])*12 + parseInt(s.split('-')[1]);
  const fV = oVal(sf); const tV = oVal(st);
  
  // Aggregate data for the selected range month-by-month
  const source = RAW[viewMode][cur];
  ['2025', '2026'].forEach(year => {{
    if (!source[year]) return;
    const ds = source[year];
    const len = 12; // Always 12 months in data structures
    for(let i=0; i<len; i++) {{
      const v = parseInt(year)*12 + i;
      if(v >= fV && v <= tV) {{
        ing.push(ds.ingresos[i] || 0); 
        gas.push(ds.gastos[i] || 0); 
        res.push(ds.res[i] || 0);
        let mLabel = `${{year}} ${{tr.months[i]}}`;
        labels.push(mLabel);
        monthsInRange.push({{idx: v, label: mLabel, year: year, mIdx: i}});
        
        for(let j=0; j<5; j++) {{
            if (ds.areas[i]) sumArea[j] += (ds.areas[i][j] || 0);
        }}
        
        const monDet = ds.det[i] || {{}};
        for(const [sec, items] of Object.entries(monDet)) {{
          if(!aggDet[sec]) aggDet[sec] = {{}};
          for(const [code, info] of Object.entries(items)) {{
             if(!aggDet[sec][code]) aggDet[sec][code] = {{name: info.name, vals: {{}}}};
             aggDet[sec][code].vals[v] = info.val;
          }}
        }}
      }}
    }}
  }});

  // Update top KPIs
  let tI_ord = 0;
  let tI_ext = 0;
  monthsInRange.forEach(m => {{
     if(aggDet['00_1']) {{
         Object.values(aggDet['00_1']).forEach(c => {{ tI_ord += c.vals[m.idx] || 0; }});
     }}
     if(aggDet['00_2']) {{
         Object.values(aggDet['00_2']).forEach(c => {{ tI_ext += c.vals[m.idx] || 0; }});
     }}
  }});

  const tI = tI_ord + tI_ext;
  const tG = gas.reduce((a,b)=>a+b,0);
  const tR = tI - tG;
  const mar = tI_ord > 0 ? ((tR/tI_ord)*100).toFixed(2) : '0.00';

  document.getElementById('k-ing-ord').textContent = fmt(tI_ord);
  document.getElementById('k-ing-ext').textContent = fmt(tI_ext);
  document.getElementById('k-gas').textContent = fmt(tG);
  document.getElementById('k-res').textContent = fmt(tR);
  document.getElementById('k-mar').textContent = mar + '%';
  document.getElementById('k-res').style.color = tR>=0 ? 'var(--m-blue)' : 'var(--m-coral)';

  // Title update
  const titleEl = document.getElementById('sec-table-title');
  if (viewMode === 'ppto') {{
      titleEl.setAttribute('data-i18n', 'sec_table_ppto');
      titleEl.textContent = tr.sec_table_ppto;
  }} else {{
      titleEl.setAttribute('data-i18n', 'sec_table');
      titleEl.textContent = tr.sec_table;
  }}

  // Build Table Header
  const showPptoCols = viewMode === 'real' && monthsInRange.some(m => Math.floor(m.idx / 12) >= 2026);
  let theadHtml = `<tr><th>${{tr.col_code}}</th><th>${{tr.col_concept}}</th>`;
  monthsInRange.forEach(m => {{
      theadHtml += `<th style="text-align:right;">${{m.label}}</th>`;
  }});
  theadHtml += `<th style="text-align:right; color:var(--m-dark);">Total</th>`;
  if(showPptoCols) {{
      theadHtml += `<th style="text-align:right; color:#64748b;">${{tr.col_ppto}}</th>`;
      theadHtml += `<th style="text-align:right; color:#64748b;">${{tr.col_var}}</th>`;
  }}
  theadHtml += `</tr>`;
  document.getElementById('det-head').innerHTML = theadHtml;

  // Build Table Body
  let tbodyHtml = "";
  let totalAllGastos = 0;
  
  // Sorting sections numerically
  const secKeys = Object.keys(aggDet).sort();
  for(const sec of secKeys) {{
     const titleName = tr.areas[sec] || ('Sección ' + sec);
     let secTotalsArr = new Array(monthsInRange.length).fill(0);
     
     // Sorting items within section numerically
     const itemKeys = Object.keys(aggDet[sec]).sort();
     let secHtml = "";
     for(const c of itemKeys) {{
       let rowItemTotal = 0;
       const cNameOrg = aggDet[sec][c].name;
       const cName = (tr.accounts && tr.accounts[cNameOrg]) ? tr.accounts[cNameOrg] : cNameOrg;
       secHtml += `<tr class="row-item group-sec-${{sec}}" style="display:none;">
                     <td>${{c}}</td>
                     <td style="text-align:left; padding-left:36px; color:var(--m-mut);">${{cName}}</td>`;
       
       const isInc = sec.startsWith('00_');
       monthsInRange.forEach((m, mIdx) => {{
           let v = aggDet[sec][c].vals[m.idx] || 0;
           secTotalsArr[mIdx] += v;
           rowItemTotal += v;
           
           let colorStyle = "";
           if (mIdx > 0 && v !== 0) {{
               let prevV = aggDet[sec][c].vals[monthsInRange[mIdx-1].idx] || 0;
               if (prevV !== 0) {{
                   let varPct = (v - prevV) / Math.abs(prevV);
                   if (isInc) {{
                       if (varPct > 0.05) colorStyle = "color:#22c55e; font-weight:600;"; // Green
                       else if (varPct > 0.0) colorStyle = "color:#eab308; font-weight:600;"; // Yellow
                       else colorStyle = "color:#ef4444; font-weight:600;"; // Red
                   }} else {{
                       if (varPct > 0.05) colorStyle = "color:#ef4444; font-weight:600;"; // Red
                       else if (varPct > 0.0) colorStyle = "color:#eab308; font-weight:600;"; // Yellow
                       else colorStyle = "color:#22c55e; font-weight:600;"; // Green
                   }}
               }} else {{
                   if (isInc) colorStyle = v > 0 ? "color:#22c55e; font-weight:600;" : "color:#ef4444; font-weight:600;";
                   else colorStyle = v > 0 ? "color:#ef4444; font-weight:600;" : "color:#22c55e; font-weight:600;";
               }}
           }} else if (v < 0) {{
               colorStyle = isInc ? "color:#ef4444; font-weight:600;" : "color:#22c55e; font-weight:600;";
           }}
           
           let clickAttr = "";
           let cursorStyle = "";
           const isSalaryAcc = (RAW.salary_details[Math.floor(m.idx/12)] && RAW.salary_details[Math.floor(m.idx/12)][m.idx%12] && RAW.salary_details[Math.floor(m.idx/12)][m.idx%12][c]);
           if (isSalaryAcc) {{ 
              clickAttr = `onclick="openDetails('${{c}}', '${{cName.replace(/'/g, "\\'")}}', ${{m.idx}}, '${{m.label}}')"`;
              cursorStyle = "cursor:pointer; text-decoration: underline dotted #10b981; text-underline-offset: 4px;";
           }} else if (m.idx >= 24300 && m.idx <= 24312) {{
              clickAttr = `onclick="openDetails('${{c}}', '${{cName.replace(/'/g, "\\'")}}', ${{m.idx}}, '${{m.label}}')"`;
              cursorStyle = "cursor:pointer; text-decoration: underline dotted #cbd5e1; text-underline-offset: 4px;";
           }}
           secHtml += `<td style="${{colorStyle}} ${{cursorStyle}}" ${{clickAttr}}>${{fmt(v)}}</td>`;
       }});
        secHtml += `<td style="font-weight:700; color:var(--m-text);">${{fmt(rowItemTotal)}}</td>`;
        
        // Calculate Budget for selected period
        let rowPptoTotal = 0;
        monthsInRange.forEach(m => {{
            if (m.idx >= 24312) {{ // 2026
                const mIdx = m.idx - 24312;
                let bVal = (RAW.ppto_2026 && RAW.ppto_2026[c] && RAW.ppto_2026[c][mIdx]) ? RAW.ppto_2026[c][mIdx] : 0;
                if (cur === 'ars') bVal *= (RATES['2026'][mIdx] || {RATE_2026_01});
                rowPptoTotal += bVal;
            }}
        }});
        
        let varColorPpto = "#64748b";
        let varTxtPpto = "-";
        if (rowPptoTotal !== 0) {{
            let vPct = (rowItemTotal - rowPptoTotal) / Math.abs(rowPptoTotal);
            const isInc = sec.startsWith('00_');
            if (isInc) {{
                varColorPpto = vPct >= 0 ? "#22c55e" : "#ef4444";
            }} else {{
                varColorPpto = vPct > 0.05 ? "#ef4444" : (vPct >= 0 ? "#eab308" : "#22c55e");
            }}
            varTxtPpto = (vPct * 100).toFixed(1) + '%';
        }}
        
        if (showPptoCols) {{
            secHtml += `<td style="color:#64748b; font-style:italic;">${{fmt(rowPptoTotal)}}</td>`;
            secHtml += `<td style="color:${{varColorPpto}}; font-weight:600;">${{varTxtPpto}}</td>`;
        }}
        secHtml += `</tr>`;
     }}
     
     const isInc = sec.startsWith('00_');
     let secTotalSum = secTotalsArr.reduce((a,b)=>a+b, 0);
     if (!isInc) {{
         totalAllGastos += secTotalSum;
     }}
     
     if (secTotalSum !== 0) {{
         let subTitle = isInc ? `${{tr.lbl_rev.toUpperCase()}} - ${{titleName.toUpperCase()}}` : `${{tr.exp_of}} ${{titleName.toUpperCase()}}`;
         tbodyHtml += `<tr class="row-header" onclick="toggleGroup('${{sec}}')">
                         <td colspan="2" style="padding-top:10px; padding-bottom:10px;"><span id="icon-${{sec}}" class="arrow-icon">▶</span> ${{subTitle}}</td>`;
         monthsInRange.forEach(m => {{
              let colTotal = 0;
              for(const c of itemKeys) {{ Object.keys(aggDet[sec]).forEach(cc => {{ if(c===cc) colTotal += aggDet[sec][c].vals[m.idx] || 0; }}) }}
              const colorHead = isInc ? "color:#10b981;" : "color:var(--m-blue);";
              tbodyHtml += `<td style="${{colorHead}} padding-top:10px; padding-bottom:10px;">${{fmt(colTotal)}}</td>`;
         }});
         const colorHead = isInc ? "color:#10b981;" : "color:var(--m-blue);";
         tbodyHtml += `<td style="${{colorHead}} padding-top:10px; padding-bottom:10px; font-weight:800;">${{fmt(secTotalSum)}}</td>`;
         
         // Calculate aggregated budget for the section
         let secPptoTotal = 0;
         for(const c of itemKeys) {{
            monthsInRange.forEach(m => {{
                if (m.idx >= 24312) {{
                    const mIdx = m.idx - 24312;
                    let bVal = (RAW.ppto_2026 && RAW.ppto_2026[c] && RAW.ppto_2026[c][mIdx]) ? RAW.ppto_2026[c][mIdx] : 0;
                    if (cur === 'ars') bVal *= (RATES['2026'][mIdx] || {RATE_2026_01});
                    secPptoTotal += bVal;
                }}
            }});
         }}
         let varColorPptoSec = "#64748b";
         let varTxtPptoSec = "-";
         if (secPptoTotal !== 0) {{
             let vPct = (secTotalSum - secPptoTotal) / Math.abs(secPptoTotal);
             if (isInc) {{
                 varColorPptoSec = vPct >= 0 ? "#22c55e" : "#ef4444";
             }} else {{
                 varColorPptoSec = vPct > 0.05 ? "#ef4444" : (vPct >= 0 ? "#eab308" : "#22c55e");
             }}
             varTxtPptoSec = (vPct * 100).toFixed(1) + '%';
         }}
          if (showPptoCols) {{
              tbodyHtml += `<td style="color:#64748b; font-style:italic;">${{fmt(secPptoTotal)}}</td>`;
              tbodyHtml += `<td style="color:${{varColorPptoSec}}; font-weight:600;">${{varTxtPptoSec}}</td>`;
          }}
          tbodyHtml += `</tr>${{secHtml}}`;
       }}
  }}
  let ebitdaHtml = `<tr class="row-total" style="background:#f8fafc; border-top: 3px solid var(--m-blue);">
                  <td colspan="2">EBITDA (Resultado final)</td>`;
  monthsInRange.forEach(m => {{
      let mIng = 0; let mGas = 0;
      if(aggDet['00_1']) Object.values(aggDet['00_1']).forEach(c => {{ mIng += c.vals[m.idx] || 0; }});
      if(aggDet['00_2']) Object.values(aggDet['00_2']).forEach(c => {{ mIng += c.vals[m.idx] || 0; }});
      for(const sec of Object.keys(aggDet)) {{
          if(!sec.startsWith('00_')) {{
              Object.values(aggDet[sec]).forEach(c => {{ mGas += c.vals[m.idx] || 0; }});
          }}
      }}
      let mRes = mIng - mGas;
      let eColor = mRes >= 0 ? "color:#10b981;" : "color:var(--m-coral);";
      ebitdaHtml += `<td style="${{eColor}} text-align:right;">${{fmt(mRes)}}</td>`;
  }});
  let grandEbitda = tI - totalAllGastos;
  let gColor = grandEbitda >= 0 ? "color:#10b981;" : "color:var(--m-coral);";
  ebitdaHtml += `<td style="${{gColor}} font-weight:800; text-align:right;">${{fmt(grandEbitda)}}</td>`;
  
  if (showPptoCols) {{
      // EBITDA budget
      let grandPptoEbitda = 0;
      for(const sec of secKeys) {{
          for(const c of Object.keys(aggDet[sec])) {{
              monthsInRange.forEach(m => {{
                  if (m.idx >= 24312) {{
                      const mIdx = m.idx - 24312;
                      let bVal = (RAW.ppto_2026 && RAW.ppto_2026[c] && RAW.ppto_2026[c][mIdx]) ? RAW.ppto_2026[c][mIdx] : 0;
                      if (cur === 'ars') bVal *= (RATES['2026'][mIdx] || {RATE_2026_01});
                      if (sec.startsWith('00_')) grandPptoEbitda += bVal;
                      else grandPptoEbitda -= bVal;
                  }}
              }});
          }}
      }}
      let varColorGrandEbitda = "#64748b";
      let varTxtGrandEbitda = "-";
      if (grandPptoEbitda !== 0) {{
          let vPct = (grandEbitda - grandPptoEbitda) / Math.abs(grandPptoEbitda);
          varColorGrandEbitda = vPct >= 0 ? "#22c55e" : "#ef4444";
          varTxtGrandEbitda = (vPct * 100).toFixed(1) + '%';
      }}
      ebitdaHtml += `<td style="color:#64748b; font-style:italic;">${{fmt(grandPptoEbitda)}}</td>`;
      ebitdaHtml += `<td style="color:${{varColorGrandEbitda}}; font-weight:600;">${{varTxtGrandEbitda}}</td>`;
  }}
  ebitdaHtml += `</tr>`;

  // Margin %
  ebitdaHtml += `<tr class="row-total" style="border-top:none;">
                  <td colspan="2" style="color:var(--m-mut); padding-top:4px; font-size:13px;">% Margen EBITDA s/Venta Licencias</td>`;
  monthsInRange.forEach(m => {{
      let mIngOrd = 0; let mIngTot = 0; let mGas = 0;
      if(aggDet['00_1']) Object.values(aggDet['00_1']).forEach(c => {{ mIngOrd += c.vals[m.idx] || 0; mIngTot += c.vals[m.idx] || 0; }});
      if(aggDet['00_2']) Object.values(aggDet['00_2']).forEach(c => {{ mIngTot += c.vals[m.idx] || 0; }});
      for(const sec of Object.keys(aggDet)) {{
          if(!sec.startsWith('00_')) {{
              Object.values(aggDet[sec]).forEach(c => {{ mGas += c.vals[m.idx] || 0; }});
          }}
      }}
      let mRes = mIngTot - mGas;
      let mColor = mRes >= 0 ? "#10b981" : "var(--m-coral)";
      let margin = mIngOrd > 0 ? (mRes / mIngOrd * 100).toFixed(1) + '%' : '0.0%';
      ebitdaHtml += `<td style="color:${{mColor}}; text-align:right; font-size:15px;">${{margin}}</td>`;
  }});
  let grandMargin = tI_ord > 0 ? (grandEbitda / tI_ord * 100).toFixed(1) + '%' : '0.0%';
  let gmColor = grandEbitda >= 0 ? "#10b981" : "var(--m-coral)";
  ebitdaHtml += `<td style="color:${{gmColor}}; font-weight:800; text-align:right; font-size:15px;">${{grandMargin}}</td>`;
  if (showPptoCols) ebitdaHtml += `<td colspan="2"></td>`;
  ebitdaHtml += `</tr>`;

  let totalAllPptoGastos = 0;
  for(const sec of secKeys) {{
      if (!sec.startsWith('00_')) {{
          for(const c of Object.keys(aggDet[sec])) {{
              monthsInRange.forEach(m => {{
                  if (m.idx >= 24312) {{
                      const mIdx = m.idx - 24312;
                      let bVal = (RAW.ppto_2026 && RAW.ppto_2026[c] && RAW.ppto_2026[c][mIdx]) ? RAW.ppto_2026[c][mIdx] : 0;
                      if (cur === 'ars') bVal *= (RATES['2026'][mIdx] || {RATE_2026_01});
                      totalAllPptoGastos += bVal;
                  }}
              }});
          }}
      }}
  }}
  let varColorPptoAllG = "#64748b";
  let varTxtPptoAllG = "-";
  if (totalAllPptoGastos !== 0) {{
      let vPct = (totalAllGastos - totalAllPptoGastos) / Math.abs(totalAllPptoGastos);
      varColorPptoAllG = vPct > 0.05 ? "#ef4444" : (vPct >= 0 ? "#eab308" : "#22c55e");
      varTxtPptoAllG = (vPct * 100).toFixed(1) + '%';
  }}

  tbodyHtml += `<tr class="row-total">
                  <td colspan="2">${{tr.tot_exp}}</td>
                  ${{monthsInRange.map(m => {{
                      let cG = 0;
                      for(const sec of secKeys) {{
                         if (!sec.startsWith('00_')) {{
                             for(const c of Object.keys(aggDet[sec])) {{
                                 cG += aggDet[sec][c].vals[m.idx] || 0;
                             }}
                         }}
                      }}
                      return '<td style="text-align:right;">' + fmt(cG) + '</td>';
                  }}).join('')}}
                  <td style="text-align:right; font-weight:800;">${{fmt(totalAllGastos)}}</td>
                  ${{showPptoCols ? `
                  <td style="color:#64748b; font-style:italic;">${{fmt(totalAllPptoGastos)}}</td>
                  <td style="color:${{varColorPptoAllG}}; font-weight:600;">${{varTxtPptoAllG}}</td>` : ''}}
                </tr>`;
  tbodyHtml += ebitdaHtml;
  document.getElementById('det-body').innerHTML = tbodyHtml;

   // Charts
  try {{
      if(cBar) cBar.destroy();
      if (typeof Chart !== 'undefined') {{
          cBar = new Chart(document.getElementById('c-bar'), {{
              type:'bar', data:{{labels, datasets:[
                  {{label:tr.lbl_rev, data:ing, backgroundColor:COLORS.merlinBlue, borderRadius:4}},
                  {{label:tr.lbl_exp, data:gas, backgroundColor:COLORS.merlinCoral, borderRadius:4}}
              ]}}, options:{{
                  responsive:true, maintainAspectRatio:false, 
                  plugins:{{tooltip:tOpts, datalabels:{{display:false}}}},
                  scales:{{x:{{grid:{{display:false}}}}, y:{{grid:{{color:'#f1f5f9'}}, ticks:{{callback:v=>fmt(v)}}}}}}
              }} 
          }});
      }}
  }} catch(e) {{ console.error("Error drawing Bar chart:", e); }}

  try {{
      if(cDonut) cDonut.destroy();
      const aLabels = Object.keys(aggDet).filter(k => !k.startsWith('00_')).map(k => AREA_KEY_MAP[k] || k);
      const aData = Object.keys(aggDet).filter(k => !k.startsWith('00_')).map(k => {{
          let sumVal = 0;
          for(const c of Object.keys(aggDet[k])) sumVal += aggDet[k][c].total;
          return sumVal;
      }});
      if (typeof Chart !== 'undefined') {{
          cDonut = new Chart(document.getElementById('c-donut'), {{
            type:'doughnut', 
            data:{{labels: aLabels, datasets:[{{data: aData, backgroundColor:[COLORS.merlinBlue, COLORS.merlinDark, COLORS.merlinCyan, COLORS.merlinCoral, '#cbd5e1']}}]}}, 
            options:{{
              responsive:true, maintainAspectRatio:false, cutout:'60%',
              plugins:{{legend:{{position:'right'}}, tooltip:tOpts, datalabels:{{display:false}}}}
            }}
          }});
      }}
  }} catch(e) {{ console.error("Error drawing Donut chart:", e); }}
  
  // Sync Top/Bottom scrollbars
  const top = document.getElementById('top-scroll-container');
  const bot = document.getElementById('table-container');
  const filler = document.getElementById('top-scroll-filler');
  const table = document.getElementById('table-det');
  
  if (table && filler) {{
    filler.style.width = table.offsetWidth + "px";
  }}
  
  if (top && bot) {{
    top.onscroll = () => bot.scrollLeft = top.scrollLeft;
    bot.onscroll = () => top.scrollLeft = bot.scrollLeft;
  }}
}}

window.toggleGroup = function(sec) {{
  const icon = document.getElementById('icon-' + sec);
  const rows = document.querySelectorAll('.group-sec-' + sec);
  const isOpening = icon.innerText === '▶';
  icon.innerText = isOpening ? '▼' : '▶';
  rows.forEach(r => r.style.display = isOpening ? 'table-row' : 'none');
  
  const filler = document.getElementById('top-scroll-filler');
  const table = document.getElementById('table-det');
  if (table && filler) filler.style.width = table.offsetWidth + "px";
}};

function toggleTheme() {{
  const root = document.documentElement;
  root.classList.toggle('light-theme');
  const isLight = root.classList.contains('light-theme');
  localStorage.setItem('merlin-eerr-theme', isLight ? 'light' : 'dark');
  Chart.defaults.color = isLight ? '#475569' : '#94a3b8';
  upd(); // Rebuild charts with new colors
}}

if (localStorage.getItem('merlin-eerr-theme') === 'light') {{
  document.documentElement.classList.add('light-theme');
}}

initSels();
upd();
</script>
</body></html>
"""
with open(OUT_HTML, 'w', encoding='utf-8') as f:
    f.write(html)
print(f"Éxito! Dashboard Analítico con tabla de detalles generado en {OUT_HTML}")
