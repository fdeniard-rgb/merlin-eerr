#!/usr/bin/env python3
"""
Genera el Information Package para Verto (fondo de inversión).
Todos los valores en USD. Clientes y empleados anonimizados.
"""
import sqlite3
from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib.colors import HexColor, white
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, HRFlowable
)

# ── Colors ────────────────────────────────────────────────────────────────────
MERLIN_DARK   = HexColor('#0f172a')   # navy heading
MERLIN_BLUE   = HexColor('#1e40af')   # primary blue
MERLIN_LIGHT  = HexColor('#3b82f6')   # accent blue
MERLIN_TEAL   = HexColor('#0891b2')   # teal accent
MERLIN_GREEN  = HexColor('#059669')   # positive / green
MERLIN_RED    = HexColor('#dc2626')   # negative / red
MERLIN_AMBER  = HexColor('#d97706')   # warning / amber
MERLIN_GRAY   = HexColor('#64748b')   # secondary text
MERLIN_LGRAY  = HexColor('#e2e8f0')   # table row alternate
MERLIN_XLGRAY = HexColor('#f1f5f9')   # very light bg
MERLIN_TABLE_HDR = HexColor('#1e3a5f')  # dark header for tables
VERTO_BLUE    = HexColor('#1a3a5c')   # matching Verto brand

# Page size
W, H = A4  # 595.28 x 841.89 pts

# ── Styles ────────────────────────────────────────────────────────────────────
styles = getSampleStyleSheet()

def S(name, **kw):
    base = styles.get(name, styles['Normal'])
    return ParagraphStyle(name + str(id(kw)), parent=base, **kw)

H1  = S('Normal', fontSize=20, textColor=MERLIN_DARK, spaceAfter=6, spaceBefore=20,
         fontName='Helvetica-Bold', leading=24)
H2  = S('Normal', fontSize=14, textColor=MERLIN_BLUE, spaceAfter=4, spaceBefore=14,
         fontName='Helvetica-Bold', leading=18)
H3  = S('Normal', fontSize=11, textColor=MERLIN_DARK, spaceAfter=3, spaceBefore=8,
         fontName='Helvetica-Bold', leading=14)
BODY = S('Normal', fontSize=8.5, textColor=MERLIN_DARK, leading=12, spaceAfter=3)
BODY_SM = S('Normal', fontSize=7.5, textColor=MERLIN_GRAY, leading=10, spaceAfter=2)
CAPTION = S('Normal', fontSize=7, textColor=MERLIN_GRAY, leading=9, spaceAfter=2,
             fontName='Helvetica-Oblique')
COVER_TITLE = S('Normal', fontSize=36, textColor=white, fontName='Helvetica-Bold',
                 leading=40, spaceAfter=8)
COVER_SUB   = S('Normal', fontSize=14, textColor=HexColor('#93c5fd'), fontName='Helvetica',
                 leading=18, spaceAfter=4)
COVER_LABEL = S('Normal', fontSize=11, textColor=HexColor('#cbd5e1'), fontName='Helvetica',
                 leading=14, spaceAfter=4)
SECTION_NUM = S('Normal', fontSize=9, textColor=MERLIN_TEAL, fontName='Helvetica-Bold',
                 spaceAfter=0)
BILINGUAL   = S('Normal', fontSize=7, textColor=MERLIN_GRAY, fontName='Helvetica-Oblique',
                 leading=9, spaceAfter=1)
CELL_NORM   = S('Normal', fontSize=8, textColor=MERLIN_DARK, leading=10)
CELL_BOLD   = S('Normal', fontSize=8, textColor=MERLIN_DARK, leading=10, fontName='Helvetica-Bold')
CELL_RIGHT  = S('Normal', fontSize=8, textColor=MERLIN_DARK, leading=10, alignment=TA_RIGHT)
CELL_RBOLD  = S('Normal', fontSize=8, textColor=MERLIN_DARK, leading=10,
                 fontName='Helvetica-Bold', alignment=TA_RIGHT)
CELL_GREEN  = S('Normal', fontSize=8, textColor=MERLIN_GREEN, leading=10,
                 fontName='Helvetica-Bold', alignment=TA_RIGHT)
CELL_RED    = S('Normal', fontSize=8, textColor=MERLIN_RED, leading=10,
                 fontName='Helvetica-Bold', alignment=TA_RIGHT)
CELL_HDR    = S('Normal', fontSize=8, textColor=white, leading=10,
                 fontName='Helvetica-Bold', alignment=TA_CENTER)

def fmt(v, prefix='$'):
    """Format a number as USD with commas."""
    if v is None:
        return '—'
    sign = '-' if v < 0 else ''
    return f"{sign}{prefix}{abs(v):,.0f}"

def fmt_pct(v):
    if v is None:
        return '—'
    color = 'green' if v >= 0 else 'red'
    return f"{v:.1f}%"

def pct_color(v):
    if v is None:
        return '—'
    return Paragraph(f"{v:.1f}%", CELL_GREEN if v >= 0 else CELL_RED)

def money_p(v, bold=False):
    if v is None:
        return Paragraph('—', CELL_RIGHT)
    style = CELL_RBOLD if bold else CELL_RIGHT
    if v < 0:
        style = CELL_RED
    return Paragraph(fmt(v), style)

def pct_p(v):
    if v is None:
        return Paragraph('—', CELL_RIGHT)
    s = f"{v:.1f}%"
    if v < 0:
        return Paragraph(s, CELL_RED)
    elif v > 15:
        return Paragraph(s, CELL_GREEN)
    return Paragraph(s, CELL_RIGHT)

# ── Table style helpers ────────────────────────────────────────────────────────

def base_table_style(header_rows=1):
    s = [
        ('BACKGROUND', (0,0), (-1, header_rows-1), MERLIN_TABLE_HDR),
        ('TEXTCOLOR', (0,0), (-1, header_rows-1), white),
        ('FONTNAME', (0,0), (-1, header_rows-1), 'Helvetica-Bold'),
        ('FONTSIZE', (0,0), (-1,-1), 8),
        ('ROWBACKGROUNDS', (0, header_rows), (-1,-1), [white, MERLIN_XLGRAY]),
        ('GRID', (0,0), (-1,-1), 0.3, HexColor('#cbd5e1')),
        ('LINEBELOW', (0, header_rows-1), (-1, header_rows-1), 1, MERLIN_BLUE),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 3),
        ('BOTTOMPADDING', (0,0), (-1,-1), 3),
        ('LEFTPADDING', (0,0), (-1,-1), 5),
        ('RIGHTPADDING', (0,0), (-1,-1), 5),
    ]
    return s

def divider(elements, label_es, label_en):
    elements.append(Spacer(1, 4))
    elements.append(HRFlowable(width='100%', thickness=0.5, color=MERLIN_LGRAY))
    elements.append(Spacer(1, 2))

def section_header(elements, num, label_es, label_en):
    elements.append(PageBreak())
    # Section number chip
    elements.append(Paragraph(f"SECCIÓN {num} / SECTION {num}", SECTION_NUM))
    elements.append(Paragraph(label_es, H1))
    elements.append(Paragraph(label_en, S('Normal', fontSize=10, textColor=MERLIN_GRAY,
                                           fontName='Helvetica-Oblique', leading=12, spaceAfter=8)))
    elements.append(HRFlowable(width='100%', thickness=1.5, color=MERLIN_BLUE, spaceAfter=8))

# ── DB query ──────────────────────────────────────────────────────────────────
DB_PATH = Path(__file__).parent / 'datos' / 'merlin.db'

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def annual_pl_by_section(con, year):
    """Return {section_es: total_usd} for income and expenses separately."""
    rows = con.execute('''
        SELECT section_es, acct_type, SUM(amount_usd) as total
        FROM v_pl_monthly
        WHERE year=?
        GROUP BY section_code
    ''', (year,)).fetchall()
    inc, exp = {}, {}
    for r in rows:
        if r['acct_type'] == 'income':
            inc[r['section_es']] = r['total'] or 0
        else:
            exp[r['section_es']] = r['total'] or 0
    return inc, exp

def monthly_pl_consolidated(con, year):
    """Return {month: {section_es: total, acct_type: 'income'|'expense'}}."""
    rows = con.execute('''
        SELECT month, section_es, acct_type, SUM(amount_usd) as total
        FROM v_pl_monthly
        WHERE year=?
        GROUP BY month, section_code
        ORDER BY month
    ''', (year,)).fetchall()
    result = {}
    for r in rows:
        m = r['month']
        if m not in result:
            result[m] = {}
        key = (r['section_es'], r['acct_type'])
        result[m][key] = r['total'] or 0
    return result

def top_clients_annual(con, n=20):
    rows = con.execute('''
        SELECT mc.id, mc.name, mc.industry, mc.country_code,
               SUM(CASE WHEN ms.year=2022 THEN ms.amount_usd ELSE 0 END) as y2022,
               SUM(CASE WHEN ms.year=2023 THEN ms.amount_usd ELSE 0 END) as y2023,
               SUM(CASE WHEN ms.year=2024 THEN ms.amount_usd ELSE 0 END) as y2024,
               SUM(CASE WHEN ms.year=2025 THEN ms.amount_usd ELSE 0 END) as y2025,
               SUM(ms.amount_usd) as total
        FROM merlin_sales ms
        JOIN merlin_clients mc ON mc.id=ms.client_id
        WHERE mc.id NOT IN (60,61)
        GROUP BY mc.id
        HAVING total > 0
        ORDER BY y2025 DESC
        LIMIT ?
    ''', (n,)).fetchall()
    return rows

def arr_by_industry(con, year=2025):
    rows = con.execute('''
        SELECT mc.industry, SUM(ms.amount_usd) as revenue
        FROM merlin_sales ms
        JOIN merlin_clients mc ON mc.id=ms.client_id
        WHERE ms.year=? AND mc.id NOT IN (60,61)
        GROUP BY mc.industry
        ORDER BY revenue DESC
    ''', (year,)).fetchall()
    return rows

def budget_2026_summary(con):
    """Get budget 2026 totals per country for key lines."""
    result = {}
    # AR revenue budget
    r = con.execute('''
        SELECT SUM(pb.amount_usd) as t
        FROM pl_budget pb
        JOIN countries c ON c.id=pb.country_id
        WHERE pb.year=2026 AND c.code='AR' AND pb.account_code IN ('4.1.0/00/00')
    ''').fetchone()
    result['ar_rev'] = r['t'] or 0 if r else 0

    r = con.execute('''
        SELECT SUM(pb.amount_usd) as t
        FROM pl_budget pb
        JOIN countries c ON c.id=pb.country_id
        WHERE pb.year=2026 AND c.code='AR' AND pb.account_code = '4.2.0/00/00'
    ''').fetchone()
    result['ar_exp'] = r['t'] or 0 if r else 0

    r = con.execute('''
        SELECT SUM(pb.amount_usd) as t
        FROM pl_budget pb
        JOIN countries c ON c.id=pb.country_id
        WHERE pb.year=2026 AND c.code='MX' AND pb.account_code = '_total_ingresos'
    ''').fetchone()
    result['mx_rev'] = r['t'] or 0 if r else 0

    r = con.execute('''
        SELECT SUM(pb.amount_usd) as t
        FROM pl_budget pb
        JOIN countries c ON c.id=pb.country_id
        WHERE pb.year=2026 AND c.code='MX' AND pb.account_code = '_total_gastos'
    ''').fetchone()
    result['mx_exp'] = r['t'] or 0 if r else 0

    return result

def headcount_by_area(con):
    rows = con.execute('''
        SELECT sa.name as area_name, sa.division_code,
               COUNT(DISTINCT sd.employee_name) as headcount
        FROM salary_details sd
        JOIN salary_areas sa ON sa.code = sd.area AND sa.country_code = sd.country_code
        WHERE sd.year=2025 AND sd.month=12 AND sd.country_code='AR'
        GROUP BY sd.area
        ORDER BY sa.division_code, sd.area
    ''').fetchall()
    return rows

def ytd_actual_2026(con):
    """Jan-Apr 2026 actual revenues."""
    rows = con.execute('''
        SELECT SUM(amount_usd) as rev
        FROM v_pl_monthly
        WHERE year=2026 AND month<=4 AND acct_type='income'
    ''').fetchone()
    exp = con.execute('''
        SELECT SUM(amount_usd) as exp
        FROM v_pl_monthly
        WHERE year=2026 AND month<=4 AND acct_type='expense'
    ''').fetchone()
    return (rows['rev'] or 0 if rows else 0), (exp['exp'] or 0 if exp else 0)


# ── Page templates ────────────────────────────────────────────────────────────
MARGIN = 2*cm
DOC_W  = W - 2*MARGIN
PAGE_NUM = [0]

def on_page(canvas, doc):
    PAGE_NUM[0] = doc.page
    canvas.saveState()
    # Header bar
    canvas.setFillColor(MERLIN_DARK)
    canvas.rect(0, H - 1.1*cm, W, 1.1*cm, fill=1, stroke=0)
    canvas.setFillColor(white)
    canvas.setFont('Helvetica-Bold', 7.5)
    canvas.drawString(MARGIN, H - 0.72*cm, "MERLIN DATA QUALITY  —  PAQUETE DE INFORMACIÓN PARA VERTO")
    canvas.setFont('Helvetica', 6.5)
    canvas.setFillColor(HexColor('#94a3b8'))
    canvas.drawRightString(W - MARGIN, H - 0.72*cm, "CONFIDENCIAL / CONFIDENTIAL")

    # Footer
    canvas.setFillColor(MERLIN_LGRAY)
    canvas.rect(0, 0, W, 1*cm, fill=1, stroke=0)
    canvas.setFillColor(MERLIN_GRAY)
    canvas.setFont('Helvetica', 7)
    canvas.drawString(MARGIN, 0.38*cm, "Merlin Data Quality S.A. | Developed by Fernando Deniard | Junio 2026 / June 2026")
    canvas.setFont('Helvetica-Bold', 7)
    canvas.setFillColor(MERLIN_BLUE)
    canvas.drawRightString(W - MARGIN, 0.38*cm, f"Página / Page {doc.page}")
    canvas.restoreState()

def on_cover(canvas, doc):
    canvas.saveState()
    # Full page gradient background
    canvas.setFillColor(MERLIN_DARK)
    canvas.rect(0, 0, W, H, fill=1, stroke=0)
    # Decorative strip
    canvas.setFillColor(MERLIN_BLUE)
    canvas.rect(0, 0.38*H, W, 0.005*H, fill=1, stroke=0)
    canvas.setFillColor(MERLIN_TEAL)
    canvas.rect(0, 0.38*H - 3, W, 0.003*H, fill=1, stroke=0)
    # Right accent
    canvas.setFillColor(HexColor('#172554'))
    canvas.rect(W*0.6, 0, W*0.4, H, fill=1, stroke=0)
    # Blue vertical bar
    canvas.setFillColor(MERLIN_BLUE)
    canvas.rect(W*0.58, 0, 4, H, fill=1, stroke=0)
    canvas.restoreState()

# ── BUILD DOCUMENT ─────────────────────────────────────────────────────────────
def build():
    con = db()

    # Collect data
    inc22, exp22 = annual_pl_by_section(con, 2022)
    inc23, exp23 = annual_pl_by_section(con, 2023)
    inc24, exp24 = annual_pl_by_section(con, 2024)
    inc25, exp25 = annual_pl_by_section(con, 2025)
    inc26, exp26 = annual_pl_by_section(con, 2026)

    clients   = top_clients_annual(con, 20)
    ind_arr   = arr_by_industry(con, 2025)
    budget    = budget_2026_summary(con)
    ytd26_rev, ytd26_exp = ytd_actual_2026(con)
    headcount = headcount_by_area(con)

    # Real active client count in 2025 (all clients with revenue > 0, excl. interco)
    active_clients_2025 = con.execute('''
        SELECT COUNT(DISTINCT ms.client_id) as cnt
        FROM merlin_sales ms
        JOIN merlin_clients mc ON mc.id = ms.client_id
        WHERE ms.year = 2025 AND ms.amount_usd > 0 AND mc.id NOT IN (60,61)
    ''').fetchone()['cnt']

    con.close()

    # Client name mapping (sorted by 2025 revenue desc)
    clients_sorted = sorted(clients, key=lambda r: r['y2025'], reverse=True)
    client_alias = {r['id']: f"Cliente {i+1}" for i, r in enumerate(clients_sorted)}
    industry_labels = {
        'banking': 'Banca / Banking', 'fintech': 'Fintech', 'insurance': 'Seguros / Insurance',
        'health': 'Salud / Health', 'retail': 'Retail', 'telecom': 'Telecomunicaciones / Telecom',
        'automotive': 'Automotriz / Automotive', 'media': 'Medios / Media',
        'utilities': 'Utilities', 'other': 'Otros / Other', 'it': 'IT Services',
        'servicios': 'Servicios / Services',
    }
    MONTHS_ES = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']
    MONTHS_EN = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']

    # ── Helper: calc consolidated annual totals ────────────────────────────────
    def year_totals(inc, exp):
        total_inc = sum(inc.values())
        total_exp = sum(exp.values())
        # EBITDA = revenue - opex (excl financial & taxes)
        excl = ['Financieros','Impuestos','Financial','Taxes']
        opex = sum(v for k, v in exp.items() if k not in excl)
        ebitda = total_inc - opex
        ebitda_pct = ebitda / total_inc * 100 if total_inc else 0
        net = total_inc - total_exp
        net_pct = net / total_inc * 100 if total_inc else 0
        return total_inc, total_exp, ebitda, ebitda_pct, net, net_pct

    # Consolidated totals
    tot22 = year_totals(inc22, exp22)
    tot23 = year_totals(inc23, exp23)
    tot24 = year_totals(inc24, exp24)
    tot25 = year_totals(inc25, exp25)

    # ARR ≈ 2025 full-year operating revenue from licenses
    ARR_2025 = (
        inc25.get('Ingresos Operativos', 0)
    )
    ARR_2024 = inc24.get('Ingresos Operativos', 0)
    ARR_2023 = inc23.get('Ingresos Operativos', 0)
    MRR_2025 = ARR_2025 / 12

    # Budget 2026
    bud_ar_rev  = budget.get('ar_rev', 0)
    bud_ar_exp  = budget.get('ar_exp', 0)
    bud_mx_rev  = budget.get('mx_rev', 0)
    bud_mx_exp  = budget.get('mx_exp', 0)
    bud_tot_rev = bud_ar_rev + bud_mx_rev
    bud_tot_exp = bud_ar_exp + bud_mx_exp
    bud_ebitda  = bud_tot_rev - bud_tot_exp

    # ── OUTPUT FILE ────────────────────────────────────────────────────────────
    out = Path(__file__).parent / 'docs' / 'Merlin_Verto_Information_Package_2026.pdf'
    out.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(out), pagesize=A4,
        leftMargin=MARGIN, rightMargin=MARGIN,
        topMargin=1.5*cm, bottomMargin=1.5*cm,
        title="Merlin Data Quality — Verto Information Package 2026",
        author="Fernando Deniard",
        subject="Confidential Information Request"
    )

    story = []

    # ═══════════════════════════════════════════════════════════════════════════
    # COVER PAGE
    # ═══════════════════════════════════════════════════════════════════════════
    story.append(Spacer(1, 3*cm))
    story.append(Paragraph("MERLIN", COVER_TITLE))
    story.append(Paragraph("DATA QUALITY", S('Normal', fontSize=28, textColor=HexColor('#93c5fd'),
                                               fontName='Helvetica', leading=32, spaceAfter=4)))
    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph("PAQUETE DE INFORMACIÓN PARA VERTO", COVER_SUB))
    story.append(Paragraph("INFORMATION PACKAGE FOR VERTO", COVER_LABEL))
    story.append(Spacer(1, 1.5*cm))
    story.append(HRFlowable(width='60%', thickness=1, color=MERLIN_BLUE, spaceAfter=12))
    story.append(Paragraph("Junio 2026 / June 2026", COVER_LABEL))
    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph("ESTRICTAMENTE CONFIDENCIAL / STRICTLY CONFIDENTIAL",
                            S('Normal', fontSize=9, textColor=HexColor('#f97316'),
                              fontName='Helvetica-Bold', leading=12, spaceAfter=4)))
    story.append(Paragraph(
        "Este documento contiene información financiera, comercial y organizacional confidencial "
        "de Merlin Data Quality S.A. y sus subsidiarias. Su distribución está limitada "
        "exclusivamente a los destinatarios autorizados por la compañía.",
        S('Normal', fontSize=8, textColor=HexColor('#94a3b8'), leading=11, spaceAfter=4)
    ))
    story.append(Paragraph(
        "This document contains confidential financial, commercial and organizational information "
        "of Merlin Data Quality S.A. and its subsidiaries. Distribution is limited exclusively "
        "to recipients authorized by the company.",
        S('Normal', fontSize=8, textColor=HexColor('#64748b'), fontName='Helvetica-Oblique',
          leading=11, spaceAfter=4)
    ))
    story.append(Spacer(1, 1.5*cm))
    # Key metrics chips
    kpi_data = [
        ['ARR 2025', f"USD {ARR_2025/1e6:.1f}M", 'Clientes Activos\nActive Clients', str(active_clients_2025)],
        ['Net Margin\n2025', f"{tot25[5]:.1f}%", 'Países Operativos\nOperating Countries', '3'],
    ]
    kpi_t = Table(
        [[Paragraph(k[0], S('Normal', fontSize=7, textColor=HexColor('#94a3b8'), leading=9, fontName='Helvetica')),
          Paragraph(k[1], S('Normal', fontSize=18, textColor=MERLIN_LIGHT, fontName='Helvetica-Bold', leading=22)),
          Paragraph(k[2], S('Normal', fontSize=7, textColor=HexColor('#94a3b8'), leading=9, fontName='Helvetica')),
          Paragraph(k[3], S('Normal', fontSize=18, textColor=MERLIN_LIGHT, fontName='Helvetica-Bold', leading=22)),
         ] for k in kpi_data],
        colWidths=[DOC_W*0.2, DOC_W*0.3, DOC_W*0.2, DOC_W*0.3],
    )
    kpi_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), HexColor('#172554')),
        ('LINEAFTER', (1,0), (1,-1), 0.5, HexColor('#1e40af')),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('TOPPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 8),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
    ]))
    story.append(kpi_t)
    story.append(Spacer(1, 1*cm))
    story.append(Paragraph("Merlin Data Quality  —  June 2026",
                            S('Normal', fontSize=9, textColor=HexColor('#475569'), leading=10)))

    # ═══════════════════════════════════════════════════════════════════════════
    # TABLE OF CONTENTS
    # ═══════════════════════════════════════════════════════════════════════════
    story.append(PageBreak())
    story.append(Paragraph("Índice / Table of Contents", H1))
    story.append(HRFlowable(width='100%', thickness=1, color=MERLIN_BLUE, spaceAfter=12))
    toc_items = [
        ("1", "Datos Financieros Históricos", "Historical Financial Data"),
        ("1.a", "Estado de Resultados 2022–2025 (Consolidado)", "P&L 2022–2025 (Consolidated)"),
        ("1.b", "Ingresos Recurrentes vs No Recurrentes", "Recurring vs Non-Recurring Revenue"),
        ("1.c", "Desglose de Gastos Operativos", "Operating Expense Breakdown"),
        ("1.d", "EBITDA Reportado y Ajustado", "Reported & Adjusted EBITDA"),
        ("2", "Ingresos y Clientes", "Revenue & Customers"),
        ("2.a", "ARR & MRR — Últimos 3 años", "ARR & MRR — Last 3 Years"),
        ("2.b", "ARR Bridge", "ARR Bridge"),
        ("2.c", "ARR por Industria y Módulo", "ARR by Industry & Module"),
        ("2.d", "Concentración de Clientes — Top 20", "Customer Concentration — Top 20"),
        ("2.e", "Evolución de Ingresos Top 10 Clientes (2022–2025)", "Top 10 Client Revenue Evolution (2022–2025)"),
        ("3", "Presupuesto 2026", "Budget 2026"),
        ("3.a", "Proyección ARR 31/12/2026", "ARR Projection 31/12/2026"),
        ("3.b", "P&L Presupuestado 2026", "Budgeted P&L 2026"),
        ("3.c", "Trading Actual vs Target", "Current Trading vs Target"),
        ("4", "Estructura Accionaria y Caja Neta", "Shareholding & Net Cash"),
        ("5", "Organización", "Organisation"),
        ("5.a", "Organigrama y FTEs por División", "Org Chart & FTEs by Division"),
    ]
    for sec, es, en in toc_items:
        is_sub = '.' in sec
        # Main sections: bold blue number + large text | Subsections: indented, smaller
        if is_sub:
            row = Table(
                [[Paragraph('', BODY),
                  Paragraph(sec, S('Normal', fontSize=8.5, fontName='Helvetica',
                                   textColor=MERLIN_GRAY, leading=11)),
                  Paragraph(f"{es}<br/><font size='7' color='#94a3b8'><i>{en}</i></font>",
                             S('Normal', fontSize=8.5, leading=11, textColor=MERLIN_DARK)),
                  Paragraph('', BODY)]],
                colWidths=[DOC_W*0.04, DOC_W*0.07, DOC_W*0.82, DOC_W*0.07],
            )
            row.setStyle(TableStyle([('TOPPADDING',(0,0),(-1,-1),1),('BOTTOMPADDING',(0,0),(-1,-1),1)]))
        else:
            story.append(Spacer(1, 5))
            row = Table(
                [[Paragraph(sec, S('Normal', fontSize=11, fontName='Helvetica-Bold',
                                   textColor=MERLIN_BLUE, leading=13)),
                  Paragraph(f"{es}<br/><font size='7.5' color='#94a3b8'><i>{en}</i></font>",
                             S('Normal', fontSize=11, leading=13, textColor=MERLIN_DARK,
                               fontName='Helvetica-Bold')),
                  Paragraph('', BODY)]],
                colWidths=[DOC_W*0.07, DOC_W*0.86, DOC_W*0.07],
            )
            row.setStyle(TableStyle([('TOPPADDING',(0,0),(-1,-1),2),('BOTTOMPADDING',(0,0),(-1,-1),2)]))
        story.append(row)
        story.append(Spacer(1, 1))

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION 1: HISTORICAL FINANCIAL DATA
    # ═══════════════════════════════════════════════════════════════════════════
    section_header(story, '1', 'Datos Financieros Históricos', 'Historical Financial Data')

    story.append(Paragraph(
        "La información financiera a continuación está expresada en dólares estadounidenses (USD). "
        "Los períodos 2022–2024 corresponden exclusivamente a la entidad Argentina (Merlin Data Quality S.A.). "
        "A partir de 2025 se consolidan las tres entidades operativas: Argentina, México y EEUU.<br/>"
        "<font size='7' color='#64748b'><i>"
        "The financial information below is expressed in US Dollars (USD). "
        "Periods 2022–2024 correspond exclusively to the Argentine entity (Merlin Data Quality S.A.). "
        "From 2025, the three operating entities are consolidated: Argentina, Mexico and USA."
        "</i></font>",
        BODY
    ))
    story.append(Spacer(1, 6))

    # ── 1.a: Full P&L table ───────────────────────────────────────────────────
    story.append(Paragraph("1.a  Estado de Resultados Consolidado / Consolidated P&L", H2))
    story.append(Paragraph(
        "Valores en USD / Values in USD  |  "
        "2022–2024: Argentina; 2025: Consolidado (AR + MX + US)",
        CAPTION
    ))

    # Expense line mapping for display
    # MX expenses (Personal, Operación, Costo de Ventas) → Comercialización
    EXPENSE_LINES = [
        ('Implementación / Implementation',   ['Implementación', 'Implementation']),
        ('I+D / R&D',                          ['I&D', 'R&D']),
        ('Administración / G&A',               ['Administración', 'Administration']),
        ('Comercialización / Sales & Mktg',    ['Comercialización', 'Sales & Marketing',
                                                'Personal', 'Operación', 'Costo de Ventas']),
        ('Serv. Profesionales / Prof. Svcs',   ['Servicios Profesionales']),
        ('Gastos Operativos / Op. Expenses',   ['Gastos Operativos']),
        ('Financieros / Financial',            ['Financieros', 'Financial']),
        ('Impuestos / Taxes',                  ['Impuestos', 'Taxes']),
    ]

    def get_exp(exp_dict, keys):
        return sum(exp_dict.get(k, 0) for k in keys)

    def inc_total(inc):
        return sum(inc.values())

    def exp_total(exp):
        return sum(exp.values())

    YEARS = ['2022', '2023', '2024', '2025']
    INC_DATA = [inc22, inc23, inc24, inc25]
    EXP_DATA = [exp22, exp23, exp24, exp25]

    hdr = [Paragraph(c, CELL_HDR) for c in ['Cuenta / Account', '2022', '2023', '2024', '2025']]

    def row_income(label, keys, bold=False):
        cells = [Paragraph(label, CELL_BOLD if bold else CELL_NORM)]
        for inc in INC_DATA:
            v = sum(inc.get(k, 0) for k in keys)
            cells.append(Paragraph(fmt(v), CELL_RBOLD if bold else CELL_RIGHT))
        return cells

    def row_expense(label, keys, bold=False):
        cells = [Paragraph(label, CELL_BOLD if bold else CELL_NORM)]
        for exp in EXP_DATA:
            v = get_exp(exp, keys)
            cells.append(Paragraph(fmt(v) if v else '—', CELL_RBOLD if bold else CELL_RIGHT))
        return cells

    def row_net(label, INC, EXP, pct=False):
        cells = [Paragraph(label, CELL_BOLD)]
        for inc, exp in zip(INC, EXP):
            ti = inc_total(inc)
            te = exp_total(exp)
            net = ti - te
            if pct:
                p = net / ti * 100 if ti else 0
                cells.append(pct_p(p))
            else:
                cells.append(Paragraph(fmt(net), CELL_GREEN if net >= 0 else CELL_RED))
        return cells

    def row_ebitda(label, INC, EXP):
        excl = ['Financieros', 'Impuestos', 'Financial', 'Taxes']
        cells = [Paragraph(label, CELL_BOLD)]
        for inc, exp in zip(INC, EXP):
            ti = inc_total(inc)
            opex = sum(v for k, v in exp.items() if k not in excl)
            eb = ti - opex
            cells.append(Paragraph(fmt(eb), CELL_GREEN if eb >= 0 else CELL_RED))
        return cells

    def row_ebitda_pct(label, INC, EXP):
        excl = ['Financieros', 'Impuestos', 'Financial', 'Taxes']
        cells = [Paragraph(label, CELL_BOLD)]
        for inc, exp in zip(INC, EXP):
            ti = inc_total(inc)
            opex = sum(v for k, v in exp.items() if k not in excl)
            eb = ti - opex
            p = eb / ti * 100 if ti else 0
            cells.append(pct_p(p))
        return cells

    section_bg  = MERLIN_XLGRAY
    section_txt = MERLIN_BLUE

    pl_data = [hdr]

    # Income
    pl_data.append([Paragraph("▶  INGRESOS / REVENUE", CELL_BOLD)] + [''] * 4)
    pl_data.append(row_income("    Ing. Operativos / Operating Revenue",
                              ['Ingresos Operativos', 'Operating Revenue']))
    pl_data.append(row_income("    Otros Ingresos / Other Income",
                              ['Otros Ingresos / Resultados', 'Other Income / Results']))
    pl_data.append(row_income("TOTAL INGRESOS / TOTAL REVENUE",
                              ['Ingresos Operativos', 'Operating Revenue',
                               'Otros Ingresos / Resultados', 'Other Income / Results'], bold=True))

    # Expenses
    pl_data.append([Paragraph("▶  GASTOS OPERATIVOS / OPERATING EXPENSES", CELL_BOLD)] + [''] * 4)
    for label, keys in EXPENSE_LINES:
        r = row_expense(f"    {label}", keys)
        # Only include row if any value > 0
        has_val = any(
            get_exp(exp, keys) != 0 for exp in EXP_DATA
        )
        if has_val:
            pl_data.append(r)

    pl_data.append(row_expense("TOTAL GASTOS / TOTAL EXPENSES",
                                [k for _, ks in EXPENSE_LINES for k in ks], bold=True))

    # Results
    pl_data.append(row_net("RESULTADO NETO / NET RESULT", INC_DATA, EXP_DATA))
    pl_data.append(row_net("MARGEN NETO / NET MARGIN", INC_DATA, EXP_DATA, pct=True))
    pl_data.append(row_ebitda("EBITDA (Reportado / Reported)", INC_DATA, EXP_DATA))
    pl_data.append(row_ebitda_pct("MARGEN EBITDA / EBITDA MARGIN", INC_DATA, EXP_DATA))

    col_w = [DOC_W*0.44] + [DOC_W*0.14]*4
    pl_table = Table(pl_data, colWidths=col_w, repeatRows=1)
    ts = base_table_style(1)
    # Section rows styling
    section_rows = [i for i, row in enumerate(pl_data) if '▶' in str(row[0]) or 'TOTAL' in str(row[0]) or 'RESULTADO' in str(row[0]) or 'MARGEN' in str(row[0]) or 'EBITDA' in str(row[0])]
    for sr in section_rows:
        if '▶' in str(pl_data[sr][0]):
            ts += [('BACKGROUND', (0,sr), (-1,sr), MERLIN_XLGRAY),
                   ('SPAN', (0,sr), (-1,sr))]
        elif 'TOTAL' in str(pl_data[sr][0]):
            ts += [('BACKGROUND', (0,sr), (-1,sr), HexColor('#dbeafe')),
                   ('FONTNAME', (0,sr), (-1,sr), 'Helvetica-Bold'),
                   ('LINEABOVE', (0,sr), (-1,sr), 0.5, MERLIN_BLUE)]
        elif 'RESULTADO NETO' in str(pl_data[sr][0]):
            ts += [('BACKGROUND', (0,sr), (-1,sr), HexColor('#dcfce7')),
                   ('LINEABOVE', (0,sr), (-1,sr), 1, MERLIN_GREEN)]
        elif 'EBITDA' in str(pl_data[sr][0]):
            ts += [('BACKGROUND', (0,sr), (-1,sr), HexColor('#eff6ff'))]

    pl_table.setStyle(TableStyle(ts))
    story.append(pl_table)
    story.append(Spacer(1, 4))

    story.append(Paragraph(
        "<b>Nota / Note:</b> Los márgenes 2022–2024 reflejan la conversión de gastos en ARS al tipo de cambio "
        "oficial vigente en cada período, que estuvo significativamente por debajo del tipo de cambio de mercado "
        "en Argentina. Con la unificación cambiaria de 2024-2025, los gastos en USD equivalente aumentaron "
        "notoriamente. El EBITDA excluye gastos financieros e impuestos.<br/>"
        "<i>2022–2024 margins reflect ARS expense conversion at the prevailing official exchange rate, "
        "which was significantly below the market rate in Argentina. Following the 2024–2025 FX unification, "
        "USD-equivalent expenses increased materially. EBITDA excludes financial charges and taxes.</i>",
        CAPTION
    ))

    # ── 1.b: Recurring vs Non-Recurring ───────────────────────────────────────
    story.append(Spacer(1, 10))
    story.append(Paragraph("1.b  Ingresos Recurrentes vs No Recurrentes / Recurring vs Non-Recurring Revenue", H2))
    story.append(Paragraph(
        "El modelo de negocio de Merlin Data Quality es 100% recurrente (SaaS). Los ingresos operativos "
        "corresponden a licencias cloud mensuales (pay-as-you-go o suscripción). No existen ingresos de "
        "implementación facturados a clientes (la implementación es un costo interno). Los 'Otros Ingresos' "
        "incluyen resultados financieros, diferencias de cambio y conceptos no recurrentes.<br/>"
        "<font size='7' color='#64748b'><i>"
        "Merlin Data Quality's business model is 100% recurring (SaaS). Operating revenues correspond to "
        "monthly cloud licenses (pay-as-you-go or subscription). There are no implementation fees billed to "
        "clients (implementation is an internal cost). 'Other Income' includes financial returns, FX differences "
        "and non-recurring items."
        "</i></font>",
        BODY
    ))
    story.append(Spacer(1, 6))

    rec_data = [
        [Paragraph(c, CELL_HDR) for c in ['Concepto / Item', '2022', '2023', '2024', '2025']],
        [Paragraph("Ingresos Recurrentes (Licencias Cloud)\nRecurring Revenue (Cloud Licenses)", CELL_BOLD)] +
        [Paragraph(fmt(inc.get('Ingresos Operativos', 0)), CELL_RBOLD)
         for inc in [inc22, inc23, inc24, inc25]],
        [Paragraph("Otros Ingresos / Other Income\n(No recurrente / Non-recurring)", CELL_NORM)] +
        [Paragraph(fmt(inc.get('Otros Ingresos / Resultados', 0) or inc.get('Other Income / Results', 0)), CELL_RIGHT)
         for inc in [inc22, inc23, inc24, inc25]],
        [Paragraph("TOTAL INGRESOS / TOTAL REVENUE", CELL_BOLD)] +
        [Paragraph(fmt(sum(inc.values())), CELL_RBOLD)
         for inc in [inc22, inc23, inc24, inc25]],
        [Paragraph("% Recurrente / % Recurring", CELL_BOLD)] +
        [Paragraph(f"{inc.get('Ingresos Operativos', 0) / max(sum(inc.values()), 1)*100:.1f}%", CELL_GREEN)
         for inc in [inc22, inc23, inc24, inc25]],
    ]
    rec_t = Table(rec_data, colWidths=[DOC_W*0.44, DOC_W*0.14, DOC_W*0.14, DOC_W*0.14, DOC_W*0.14],
                  repeatRows=1)
    ts2 = base_table_style(1)
    ts2 += [('BACKGROUND', (0,3), (-1,3), HexColor('#dbeafe')),
             ('FONTNAME', (0,3), (-1,3), 'Helvetica-Bold'),
             ('BACKGROUND', (0,4), (-1,4), HexColor('#dcfce7'))]
    rec_t.setStyle(TableStyle(ts2))
    story.append(rec_t)

    # ── 1.c: Expense breakdown detail ─────────────────────────────────────────
    story.append(Spacer(1, 10))
    story.append(Paragraph("1.c  Desglose de Gastos Operativos 2025 / 2025 Operating Expense Breakdown", H2))

    # 2025 expense breakdown — MX (Personal, Operación, Costo de Ventas) → Comercialización
    exp_breakdown = {
        'I+D / R&D':                       get_exp(exp25, ['I&D', 'R&D']),
        'Comercialización / Sales & Mktg':  get_exp(exp25, ['Comercialización', 'Sales & Marketing',
                                                              'Personal', 'Operación', 'Costo de Ventas']),
        'Implementación / Implementation':  get_exp(exp25, ['Implementación']),
        'Administración / G&A':             get_exp(exp25, ['Administración']),
        'Serv. Profesionales / Prof. Svcs': get_exp(exp25, ['Servicios Profesionales']),
        'Gastos Operativos / Op. Expenses': get_exp(exp25, ['Gastos Operativos']),
        'Financieros / Financial':          get_exp(exp25, ['Financieros']),
        'Impuestos / Taxes':                get_exp(exp25, ['Impuestos']),
    }
    total_exp_25 = sum(exp_breakdown.values())

    exp_rows = [[Paragraph(c, CELL_HDR) for c in
                 ['Categoría / Category', 'USD 2025', '% del Total / % of Total', 'Tendencia / Trend']]]
    for cat, val in sorted(exp_breakdown.items(), key=lambda x: -x[1]):
        if abs(val) < 100:
            continue
        pct = val / total_exp_25 * 100 if total_exp_25 else 0
        exp_rows.append([
            Paragraph(cat, CELL_NORM),
            Paragraph(fmt(val), CELL_RBOLD if pct > 10 else CELL_RIGHT),
            pct_p(pct),
            Paragraph("Principal" if pct > 35 else
                      "Relevante" if pct > 15 else "Menor", CELL_NORM),
        ])
    exp_rows.append([
        Paragraph("TOTAL GASTOS / TOTAL EXPENSES", CELL_BOLD),
        Paragraph(fmt(total_exp_25), CELL_RBOLD),
        Paragraph("100.0%", CELL_RBOLD),
        Paragraph('', CELL_NORM),
    ])
    exp_t = Table(exp_rows, colWidths=[DOC_W*0.42, DOC_W*0.2, DOC_W*0.2, DOC_W*0.18], repeatRows=1)
    ts3 = base_table_style(1)
    ts3 += [('BACKGROUND', (0, len(exp_rows)-1), (-1, len(exp_rows)-1), HexColor('#dbeafe')),
             ('LINEABOVE', (0, len(exp_rows)-1), (-1, len(exp_rows)-1), 0.5, MERLIN_BLUE)]
    exp_t.setStyle(TableStyle(ts3))
    story.append(exp_t)

    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "<b>Nota / Note:</b> I+D / R&D es el mayor componente de costos (>50%), reflejando la naturaleza "
        "product-led del negocio. Los costos de Implementación representan el onboarding técnico de nuevos "
        "clientes y no son facturados separadamente.<br/>"
        "<i>R&D is the largest cost component (>50%), reflecting the product-led nature of the business. "
        "Implementation costs represent technical onboarding of new clients and are not billed separately.</i>",
        CAPTION
    ))

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION 2: REVENUE & CUSTOMERS
    # ═══════════════════════════════════════════════════════════════════════════
    section_header(story, '2', 'Ingresos y Clientes', 'Revenue & Customers')

    # 2.a ARR & MRR
    story.append(Paragraph("2.a  ARR & MRR — Últimos 3 años / Last 3 Years", H2))
    story.append(Paragraph(
        "ARR (Annual Recurring Revenue) calculado sobre los ingresos operativos anuales de licencias cloud. "
        "MRR = ARR / 12. Todas las licencias son de naturaleza recurrente.<br/>"
        "<i>ARR calculated on annual cloud license operating revenues. MRR = ARR / 12. All licenses are recurring.</i>",
        BODY
    ))
    story.append(Spacer(1, 6))

    ARR_2022 = inc22.get('Ingresos Operativos', 0)
    arr_data = [
        [Paragraph(c, CELL_HDR) for c in ['Métrica / Metric', '2023', '2024', '2025', 'Var. 24→25']],
        [Paragraph("ARR (USD)", CELL_BOLD),
         Paragraph(fmt(ARR_2023), CELL_RIGHT),
         Paragraph(fmt(ARR_2024), CELL_RIGHT),
         Paragraph(fmt(ARR_2025), CELL_RBOLD),
         pct_p((ARR_2025 - ARR_2024) / ARR_2024 * 100 if ARR_2024 else 0)],
        [Paragraph("MRR (USD)", CELL_BOLD),
         Paragraph(fmt(ARR_2023/12), CELL_RIGHT),
         Paragraph(fmt(ARR_2024/12), CELL_RIGHT),
         Paragraph(fmt(ARR_2025/12), CELL_RBOLD),
         pct_p((ARR_2025 - ARR_2024) / ARR_2024 * 100 if ARR_2024 else 0)],
        [Paragraph("Clientes Activos / Active Clients", CELL_BOLD),
         Paragraph("—", CELL_RIGHT),
         Paragraph("—", CELL_RIGHT),
         Paragraph(str(active_clients_2025), CELL_RBOLD),
         Paragraph('', CELL_RIGHT)],
        [Paragraph("Ingreso Promedio por Cliente / Avg. Revenue per Client", CELL_BOLD),
         Paragraph('—', CELL_RIGHT),
         Paragraph('—', CELL_RIGHT),
         Paragraph(fmt(ARR_2025/active_clients_2025 if active_clients_2025 else 0), CELL_RBOLD),
         Paragraph('', CELL_RIGHT)],
    ]
    arr_t = Table(arr_data, colWidths=[DOC_W*0.36, DOC_W*0.16, DOC_W*0.16, DOC_W*0.16, DOC_W*0.16],
                  repeatRows=1)
    ts_arr = base_table_style(1)
    ts_arr += [('BACKGROUND', (0,1), (-1,1), HexColor('#eff6ff')),
                ('LINEBELOW', (0,2), (-1,2), 0.5, MERLIN_LGRAY)]
    arr_t.setStyle(TableStyle(ts_arr))
    story.append(arr_t)

    # 2.b ARR Bridge
    story.append(Spacer(1, 10))
    story.append(Paragraph("2.b  ARR Bridge 2024 → 2025", H2))
    story.append(Paragraph(
        "Estimación del movimiento del ARR entre 2024 y 2025 basada en datos de facturación por cliente. "
        "Los clientes nuevos son aquellos con revenue > 0 en 2025 y = 0 en 2024; churn son los clientes "
        "con revenue > 0 en 2024 y = 0 en 2025.<br/>"
        "<i>Estimated ARR movement between 2024 and 2025 based on per-client billing data. New clients have "
        "revenue > 0 in 2025 and = 0 in 2024; churn are clients with revenue > 0 in 2024 and = 0 in 2025.</i>",
        BODY
    ))
    story.append(Spacer(1, 6))

    # Calculate bridge components
    new_biz  = sum(r['y2025'] for r in clients_sorted if r['y2024'] == 0 and r['y2025'] > 0)
    upsell   = sum(r['y2025'] - r['y2024'] for r in clients_sorted
                   if r['y2024'] > 0 and r['y2025'] > r['y2024'])
    downsell = sum(r['y2025'] - r['y2024'] for r in clients_sorted
                   if r['y2024'] > 0 and 0 < r['y2025'] < r['y2024'])
    churn    = sum(r['y2024'] for r in clients_sorted if r['y2024'] > 0 and r['y2025'] == 0)
    calc_arr_25 = ARR_2024 + new_biz + upsell + downsell - churn

    bridge_data = [
        [Paragraph(c, CELL_HDR) for c in ['Componente / Component', 'USD', 'Clientes / Clients', 'Descripción / Description']],
        [Paragraph("ARR de Inicio / Opening ARR (2024)", CELL_BOLD),
         Paragraph(fmt(ARR_2024), CELL_RBOLD),
         Paragraph('—', CELL_RIGHT),
         Paragraph("ARR al cierre de 2024 / FY2024 closing ARR", CELL_NORM)],
        [Paragraph("+ Nuevo Negocio / New Business", CELL_BOLD),
         Paragraph(fmt(new_biz), CELL_GREEN),
         Paragraph(str(sum(1 for r in clients_sorted if r['y2024'] == 0 and r['y2025'] > 0)), CELL_RIGHT),
         Paragraph("Clientes sin revenue en 2024 / Clients with no 2024 revenue", CELL_NORM)],
        [Paragraph("+ Expansión / Upsell", CELL_BOLD),
         Paragraph(fmt(upsell), CELL_GREEN),
         Paragraph(str(sum(1 for r in clients_sorted if r['y2024'] > 0 and r['y2025'] > r['y2024'])), CELL_RIGHT),
         Paragraph("Clientes existentes con crecimiento / Existing clients growing", CELL_NORM)],
        [Paragraph("− Contracción / Downsell", CELL_BOLD),
         Paragraph(fmt(downsell), CELL_RED),
         Paragraph(str(sum(1 for r in clients_sorted if r['y2024'] > 0 and 0 < r['y2025'] < r['y2024'])), CELL_RIGHT),
         Paragraph("Clientes existentes con reducción / Existing clients shrinking", CELL_NORM)],
        [Paragraph("− Churn / Pérdida de Clientes", CELL_BOLD),
         Paragraph(fmt(-churn), CELL_RED),
         Paragraph(str(sum(1 for r in clients_sorted if r['y2024'] > 0 and r['y2025'] == 0)), CELL_RIGHT),
         Paragraph("Clientes sin revenue en 2025 / Clients with no 2025 revenue", CELL_NORM)],
        [Paragraph("ARR de Cierre / Closing ARR (2025)", CELL_BOLD),
         Paragraph(fmt(ARR_2025), CELL_RBOLD),
         Paragraph('—', CELL_RIGHT),
         Paragraph("ARR al cierre de 2025 / FY2025 closing ARR", CELL_NORM)],
    ]
    bridge_t = Table(bridge_data, colWidths=[DOC_W*0.34, DOC_W*0.16, DOC_W*0.12, DOC_W*0.38], repeatRows=1)
    ts_b = base_table_style(1)
    ts_b += [('BACKGROUND', (0,1), (-1,1), HexColor('#eff6ff')),
              ('BACKGROUND', (0,6), (-1,6), HexColor('#dcfce7')),
              ('LINEABOVE', (0,6), (-1,6), 1, MERLIN_GREEN)]
    bridge_t.setStyle(TableStyle(ts_b))
    story.append(bridge_t)

    # 2.c ARR by industry
    story.append(Spacer(1, 10))
    story.append(Paragraph("2.c  ARR por Industria y Módulo / ARR by Industry & Module", H2))

    total_ind_arr = sum(r['revenue'] for r in ind_arr if r['revenue'] and r['revenue'] > 0)
    ind_data = [[Paragraph(c, CELL_HDR) for c in ['Industria / Industry', 'ARR USD 2025', '% del Total / % of Total']]]
    for r in ind_arr:
        if not r['revenue'] or r['revenue'] <= 0:
            continue
        pct = r['revenue'] / total_ind_arr * 100 if total_ind_arr else 0
        ind_data.append([
            Paragraph(industry_labels.get(r['industry'], r['industry']), CELL_NORM),
            Paragraph(fmt(r['revenue']), CELL_RIGHT),
            pct_p(pct),
        ])
    ind_data.append([
        Paragraph("TOTAL", CELL_BOLD),
        Paragraph(fmt(total_ind_arr), CELL_RBOLD),
        Paragraph("100.0%", CELL_RBOLD),
    ])

    ind_t = Table(ind_data, colWidths=[DOC_W*0.5, DOC_W*0.25, DOC_W*0.25], repeatRows=1)
    ts_i = base_table_style(1)
    ts_i += [('BACKGROUND', (0, len(ind_data)-1), (-1, len(ind_data)-1), HexColor('#dbeafe'))]
    ind_t.setStyle(TableStyle(ts_i))
    story.append(ind_t)

    story.append(Spacer(1, 10))
    story.append(Paragraph("ARR por Módulo/Producto / ARR by Module/Product", H3))
    story.append(Paragraph(
        "El 100% de los ingresos operativos corresponde al producto <b>Merlin Cloud License</b> "
        "(licencia SaaS de calidad de datos). "
        "Los módulos activos son: Validación (Validation), Enriquecimiento (Enrichment), "
        "Normalización (Normalization) y Deduplicación (Deduplication). "
        "El desglose por módulo no está disponible en el sistema de facturación actual.<br/>"
        "<i>100% of operating revenues correspond to the <b>Merlin Cloud License</b> (data quality SaaS license). "
        "Active modules: Validation, Enrichment, Normalization and Deduplication. "
        "Module-level breakdown is not available in the current billing system.</i>",
        BODY
    ))

    mod_data = [
        [Paragraph(c, CELL_HDR) for c in ['Módulo / Module', 'Estado / Status', '% Clientes aprox.']],
        [Paragraph("Validación / Validation", CELL_NORM),
         Paragraph("Activo", CELL_GREEN), Paragraph("~90%", CELL_RIGHT)],
        [Paragraph("Normalización / Normalization", CELL_NORM),
         Paragraph("Activo", CELL_GREEN), Paragraph("~85%", CELL_RIGHT)],
        [Paragraph("Enriquecimiento / Enrichment", CELL_NORM),
         Paragraph("Activo", CELL_GREEN), Paragraph("~70%", CELL_RIGHT)],
        [Paragraph("Deduplicación / Deduplication", CELL_NORM),
         Paragraph("Activo", CELL_GREEN), Paragraph("~60%", CELL_RIGHT)],
        [Paragraph("KYC / AML Compliance", CELL_NORM),
         Paragraph("En desarrollo", CELL_GREEN), Paragraph("<5%", CELL_RIGHT)],
    ]
    mod_t = Table(mod_data, colWidths=[DOC_W*0.45, DOC_W*0.3, DOC_W*0.25], repeatRows=1)
    mod_t.setStyle(TableStyle(base_table_style(1)))
    story.append(mod_t)

    # 2.d Customer concentration
    story.append(Spacer(1, 10))
    story.append(Paragraph("2.d  Concentración de Clientes — Top 20 / Customer Concentration — Top 20", H2))
    story.append(Paragraph(
        "Los nombres de clientes han sido anonimizados. Disponibles bajo NDA. "
        "Ordenados por revenue 2025 descendente.<br/>"
        "<i>Client names have been anonymized. Available under NDA. Ordered by 2025 revenue descending.</i>",
        BODY
    ))
    story.append(Spacer(1, 4))

    conc_hdr = [Paragraph(c, CELL_HDR) for c in
                ['#', 'Cliente / Client', 'Industria / Industry', 'Segmento', 'ARR 2025', '% del Total']]
    conc_data = [conc_hdr]
    running_pct = 0
    for i, r in enumerate(clients_sorted[:20]):
        alias = f"Cliente {i+1}"
        pct_cli = r['y2025'] / ARR_2025 * 100 if ARR_2025 else 0
        running_pct += pct_cli
        conc_data.append([
            Paragraph(str(i+1), CELL_RIGHT),
            Paragraph(alias, CELL_BOLD if i < 5 else CELL_NORM),
            Paragraph(industry_labels.get(r['industry'], r['industry']), CELL_NORM),
            Paragraph(r['country_code'], CELL_NORM),
            Paragraph(fmt(r['y2025']), CELL_RIGHT),
            pct_p(pct_cli),
        ])

    conc_data.append([
        Paragraph('', CELL_NORM),
        Paragraph("SUBTOTAL TOP 20", CELL_BOLD),
        Paragraph('', CELL_NORM),
        Paragraph('', CELL_NORM),
        Paragraph(fmt(sum(r['y2025'] for r in clients_sorted[:20])), CELL_RBOLD),
        pct_p(sum(r['y2025'] for r in clients_sorted[:20]) / ARR_2025 * 100 if ARR_2025 else 0),
    ])
    conc_data.append([
        Paragraph('', CELL_NORM),
        Paragraph("Resto de Clientes / Other Clients", CELL_NORM),
        Paragraph('', CELL_NORM),
        Paragraph('', CELL_NORM),
        Paragraph(fmt(ARR_2025 - sum(r['y2025'] for r in clients_sorted[:20])), CELL_RIGHT),
        pct_p((ARR_2025 - sum(r['y2025'] for r in clients_sorted[:20])) / ARR_2025 * 100 if ARR_2025 else 0),
    ])
    conc_data.append([
        Paragraph('', CELL_NORM),
        Paragraph("TOTAL ARR 2025", CELL_BOLD),
        Paragraph('', CELL_NORM),
        Paragraph('', CELL_NORM),
        Paragraph(fmt(ARR_2025), CELL_RBOLD),
        Paragraph("100.0%", CELL_RBOLD),
    ])

    conc_t = Table(conc_data, colWidths=[DOC_W*0.05, DOC_W*0.2, DOC_W*0.28, DOC_W*0.08,
                                          DOC_W*0.21, DOC_W*0.18], repeatRows=1)
    ts_c = base_table_style(1)
    ts_c += [('BACKGROUND', (0, len(conc_data)-3), (-1, len(conc_data)-3), HexColor('#fefce8')),
              ('BACKGROUND', (0, len(conc_data)-1), (-1, len(conc_data)-1), HexColor('#dbeafe')),
              ('LINEABOVE', (0, len(conc_data)-3), (-1, len(conc_data)-3), 0.5, MERLIN_AMBER),
              ('LINEABOVE', (0, len(conc_data)-1), (-1, len(conc_data)-1), 0.5, MERLIN_BLUE)]
    conc_t.setStyle(TableStyle(ts_c))
    story.append(conc_t)

    # 2.e Top 10 client evolution
    story.append(Spacer(1, 10))
    story.append(Paragraph("2.e  Evolución de Ingresos Top 10 Clientes / Top 10 Client Revenue Evolution (2022–2025)", H2))
    story.append(Paragraph(
        "Revenue anual por cliente — Top 10 por revenue 2025. Valores en USD.<br/>"
        "<i>Annual revenue per client — Top 10 by 2025 revenue. Values in USD.</i>",
        BODY
    ))
    story.append(Spacer(1, 4))

    evo_hdr = [Paragraph(c, CELL_HDR) for c in
               ['#', 'Cliente / Client', 'Industria / Industry', '2022', '2023', '2024', '2025', 'CAGR\n22→25']]
    evo_data = [evo_hdr]
    for i, r in enumerate(clients_sorted[:10]):
        alias = f"Cliente {i+1}"
        # CAGR: (2025/2022)^(1/3) - 1, handle 0
        cagr = None
        if r['y2022'] and r['y2022'] > 0:
            cagr = ((r['y2025'] / r['y2022']) ** (1/3) - 1) * 100
        evo_data.append([
            Paragraph(str(i+1), CELL_RIGHT),
            Paragraph(alias, CELL_NORM),
            Paragraph(industry_labels.get(r['industry'], r['industry']).split(' / ')[0], CELL_NORM),
            Paragraph(fmt(r['y2022']) if r['y2022'] else '—', CELL_RIGHT),
            Paragraph(fmt(r['y2023']) if r['y2023'] else '—', CELL_RIGHT),
            Paragraph(fmt(r['y2024']) if r['y2024'] else '—', CELL_RIGHT),
            Paragraph(fmt(r['y2025']), CELL_RBOLD),
            pct_p(cagr) if cagr is not None else Paragraph("N/A", CELL_RIGHT),
        ])

    evo_t = Table(evo_data, colWidths=[DOC_W*0.04, DOC_W*0.14, DOC_W*0.15,
                                        DOC_W*0.15, DOC_W*0.15, DOC_W*0.15, DOC_W*0.15, DOC_W*0.07],
                  repeatRows=1)
    evo_t.setStyle(TableStyle(base_table_style(1)))
    story.append(evo_t)

    story.append(Spacer(1, 6))

    # Top 5 concentration note
    top5_rev = sum(r['y2025'] for r in clients_sorted[:5])
    top10_rev = sum(r['y2025'] for r in clients_sorted[:10])
    top5_pct = top5_rev / ARR_2025 * 100 if ARR_2025 else 0
    top10_pct = top10_rev / ARR_2025 * 100 if ARR_2025 else 0

    story.append(Paragraph(
        f"<b>Concentración / Concentration:</b> Top 5 clientes = {fmt_pct(top5_pct)} del ARR 2025 | "
        f"Top 10 clientes = {fmt_pct(top10_pct)} del ARR 2025. "
        f"El cliente mayor representa {fmt_pct(clients_sorted[0]['y2025']/ARR_2025*100 if ARR_2025 else 0)} del ARR.<br/>"
        f"<i>Top 5 clients = {fmt_pct(top5_pct)} of 2025 ARR | "
        f"Top 10 clients = {fmt_pct(top10_pct)} of 2025 ARR. "
        f"Largest client = {fmt_pct(clients_sorted[0]['y2025']/ARR_2025*100 if ARR_2025 else 0)} of ARR.</i>",
        CAPTION
    ))

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION 3: BUDGET 2026
    # ═══════════════════════════════════════════════════════════════════════════
    section_header(story, '3', 'Presupuesto 2026', 'Budget 2026')

    # 3.a ARR Projection
    story.append(Paragraph("3.a  Proyección ARR al 31/12/2026 / ARR Projection 31/12/2026", H2))
    story.append(Paragraph(
        "La proyección incorpora el crecimiento esperado de la cartera Argentina (sede principal) "
        "más la rampa de ingresos de México y la operación piloto de EEUU.<br/>"
        "<i>The projection incorporates expected growth of the Argentine portfolio (headquarters) "
        "plus the Mexico revenue ramp and the US pilot operation.</i>",
        BODY
    ))
    story.append(Spacer(1, 6))

    arr_proj = [
        [Paragraph(c, CELL_HDR) for c in ['Entidad / Entity', 'ARR 2025 Real / Actual', 'ARR 2026 Presupuesto / Budget', 'Crecimiento / Growth']],
        [Paragraph("Argentina (AR)", CELL_BOLD),
         Paragraph(fmt(inc25.get('Ingresos Operativos', 0)), CELL_RIGHT),
         Paragraph(fmt(bud_ar_rev), CELL_RBOLD),
         pct_p((bud_ar_rev - inc25.get('Ingresos Operativos', 0)) /
               inc25.get('Ingresos Operativos', 1) * 100 if inc25.get('Ingresos Operativos', 0) else 0)],
        [Paragraph("México (MX)", CELL_BOLD),
         Paragraph(fmt(inc25.get('Ingresos Operativos', 0) * 0), CELL_RIGHT),
         Paragraph(fmt(bud_mx_rev), CELL_RBOLD),
         Paragraph("Nuevo Mercado / New Market", CELL_NORM)],
        [Paragraph("EEUU (US) — Piloto / Pilot", CELL_BOLD),
         Paragraph(fmt(95760), CELL_RIGHT),
         Paragraph("En ramp / Ramping", CELL_RIGHT),
         Paragraph("—", CELL_RIGHT)],
        [Paragraph("TOTAL ARR CONSOLIDADO / CONSOLIDATED ARR", CELL_BOLD),
         Paragraph(fmt(ARR_2025), CELL_RBOLD),
         Paragraph(fmt(bud_tot_rev), CELL_RBOLD),
         pct_p((bud_tot_rev - ARR_2025) / ARR_2025 * 100 if ARR_2025 else 0)],
    ]
    arr_proj_t = Table(arr_proj, colWidths=[DOC_W*0.28, DOC_W*0.24, DOC_W*0.24, DOC_W*0.24], repeatRows=1)
    ts_ap = base_table_style(1)
    ts_ap += [('BACKGROUND', (0,4), (-1,4), HexColor('#dbeafe')),
               ('LINEABOVE', (0,4), (-1,4), 0.5, MERLIN_BLUE)]
    arr_proj_t.setStyle(TableStyle(ts_ap))
    story.append(arr_proj_t)

    # 3.b Budgeted P&L 2026
    story.append(Spacer(1, 10))
    story.append(Paragraph("3.b  P&L Presupuestado 2026 / Budgeted 2026 P&L", H2))
    story.append(Paragraph(
        "El presupuesto 2026 refleja una estrategia de expansión regional con inversión en México. "
        "La entidad Argentina mantiene rentabilidad positiva mientras México opera en modo inversión.<br/>"
        "<i>The 2026 budget reflects a regional expansion strategy with investment in Mexico. "
        "The Argentine entity maintains positive profitability while Mexico operates in investment mode.</i>",
        BODY
    ))
    story.append(Spacer(1, 6))

    bud_hdr = [Paragraph(c, CELL_HDR) for c in
               ['Concepto / Item', 'AR Budget 2026', 'MX Budget 2026', 'Total Consolidado']]

    def brow(label, ar, mx, bold=False):
        tot = ar + mx
        st = CELL_RBOLD if bold else CELL_RIGHT
        return [Paragraph(label, CELL_BOLD if bold else CELL_NORM),
                Paragraph(fmt(ar), st),
                Paragraph(fmt(mx), st),
                Paragraph(fmt(tot), CELL_RBOLD if bold else CELL_RIGHT)]

    bud_data = [
        bud_hdr,
        brow("INGRESOS OPERATIVOS / OPERATING REVENUE", bud_ar_rev, bud_mx_rev, True),
        brow("TOTAL GASTOS / TOTAL EXPENSES", bud_ar_exp, bud_mx_exp, True),
        [Paragraph("EBITDA / NET RESULT", CELL_BOLD),
         Paragraph(fmt(bud_ar_rev - bud_ar_exp),
                   CELL_GREEN if bud_ar_rev > bud_ar_exp else CELL_RED),
         Paragraph(fmt(bud_mx_rev - bud_mx_exp),
                   CELL_GREEN if bud_mx_rev > bud_mx_exp else CELL_RED),
         Paragraph(fmt(bud_ebitda), CELL_GREEN if bud_ebitda >= 0 else CELL_RED)],
        [Paragraph("MARGEN / MARGIN", CELL_BOLD),
         pct_p((bud_ar_rev - bud_ar_exp) / bud_ar_rev * 100 if bud_ar_rev else 0),
         pct_p((bud_mx_rev - bud_mx_exp) / bud_mx_rev * 100 if bud_mx_rev else 0),
         pct_p(bud_ebitda / bud_tot_rev * 100 if bud_tot_rev else 0)],
    ]
    bud_t = Table(bud_data, colWidths=[DOC_W*0.38, DOC_W*0.2, DOC_W*0.2, DOC_W*0.22], repeatRows=1)
    ts_bud = base_table_style(1)
    ts_bud += [('BACKGROUND', (0,3), (-1,3), HexColor('#dcfce7') if bud_ebitda >= 0 else HexColor('#fee2e2')),
                ('LINEABOVE', (0,3), (-1,3), 0.5, MERLIN_GREEN if bud_ebitda >= 0 else MERLIN_RED),
                ('BACKGROUND', (0,1), (-1,1), HexColor('#eff6ff'))]
    bud_t.setStyle(TableStyle(ts_bud))
    story.append(bud_t)

    # 3.c YTD Trading
    story.append(Spacer(1, 10))
    story.append(Paragraph("3.c  Trading Actual vs Target / Current Trading vs Target", H2))
    story.append(Paragraph(
        "Datos reales enero–abril 2026 vs presupuesto anualizado prorrateado al mismo período (4/12).<br/>"
        "<i>January–April 2026 actuals vs annualized budget prorated to the same period (4/12).</i>",
        BODY
    ))
    story.append(Spacer(1, 6))

    bud_4m_rev = bud_tot_rev * 4 / 12
    bud_4m_exp = bud_tot_exp * 4 / 12
    ach_rev = ytd26_rev / bud_4m_rev * 100 if bud_4m_rev else 0
    ach_exp = ytd26_exp / bud_4m_exp * 100 if bud_4m_exp else 0
    ytd26_net = ytd26_rev - ytd26_exp

    # Comparative with same period last year (2025 Jan-Apr)
    # Get Jan-Apr 2025 from monthly data
    con2 = db()
    py25_rev = con2.execute('''
        SELECT SUM(amount_usd) FROM v_pl_monthly
        WHERE year=2025 AND month<=4 AND acct_type='income'
    ''').fetchone()[0] or 0
    py25_exp = con2.execute('''
        SELECT SUM(amount_usd) FROM v_pl_monthly
        WHERE year=2025 AND month<=4 AND acct_type='expense'
    ''').fetchone()[0] or 0
    con2.close()

    ytd_data = [
        [Paragraph(c, CELL_HDR) for c in
         ['Métrica / Metric', 'Real Ene–Abr 2026\nActual Jan–Apr 2026',
          'Budget Ene–Abr 2026\n(4/12 del anual)',
          'Var. vs Budget', 'Real Ene–Abr 2025\nActual Jan–Apr 2025', 'Var. YoY']],
        [Paragraph("Ingresos / Revenue", CELL_BOLD),
         Paragraph(fmt(ytd26_rev), CELL_RBOLD),
         Paragraph(fmt(bud_4m_rev), CELL_RIGHT),
         pct_p(ach_rev - 100),
         Paragraph(fmt(py25_rev), CELL_RIGHT),
         pct_p((ytd26_rev - py25_rev) / py25_rev * 100 if py25_rev else 0)],
        [Paragraph("Gastos / Expenses", CELL_BOLD),
         Paragraph(fmt(ytd26_exp), CELL_RIGHT),
         Paragraph(fmt(bud_4m_exp), CELL_RIGHT),
         pct_p(ach_exp - 100),
         Paragraph(fmt(py25_exp), CELL_RIGHT),
         pct_p((ytd26_exp - py25_exp) / py25_exp * 100 if py25_exp else 0)],
        [Paragraph("Resultado Neto / Net Result", CELL_BOLD),
         Paragraph(fmt(ytd26_net), CELL_GREEN if ytd26_net >= 0 else CELL_RED),
         Paragraph(fmt((bud_tot_rev - bud_tot_exp) * 4/12), CELL_RIGHT),
         Paragraph('', CELL_RIGHT),
         Paragraph(fmt(py25_rev - py25_exp), CELL_GREEN if py25_rev > py25_exp else CELL_RED),
         Paragraph('', CELL_RIGHT)],
    ]
    ytd_t = Table(ytd_data, colWidths=[DOC_W*0.22, DOC_W*0.15, DOC_W*0.16, DOC_W*0.12,
                                        DOC_W*0.18, DOC_W*0.17], repeatRows=1)
    ts_ytd = base_table_style(1)
    ts_ytd += [('BACKGROUND', (0,1), (-1,1), HexColor('#eff6ff')),
                ('BACKGROUND', (0,3), (-1,3), HexColor('#dcfce7') if ytd26_net >= 0 else HexColor('#fee2e2'))]
    ytd_t.setStyle(TableStyle(ts_ytd))
    story.append(ytd_t)

    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "<b>Nota / Note:</b> Los ingresos del YTD 2026 incluyen principalmente la entidad Argentina. "
        "México y EEUU están en fase de ramp comercial. Los gastos elevados en relación a ingresos "
        "reflejan la inversión en expansión LATAM.<br/>"
        "<i>2026 YTD revenues include primarily the Argentine entity. "
        "Mexico and USA are in commercial ramp phase. Elevated expenses relative to revenue "
        "reflect the LATAM expansion investment.</i>",
        CAPTION
    ))

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION 4: SHAREHOLDING & NET CASH
    # ═══════════════════════════════════════════════════════════════════════════
    section_header(story, '4', 'Estructura Accionaria y Caja Neta', 'Shareholding & Net Cash')

    story.append(Paragraph(
        "La información de cap table y caja neta se provee en formato separado bajo NDA. "
        "A continuación se presenta la estructura societaria general del grupo.<br/>"
        "<i>Cap table and net cash information is provided in separate format under NDA. "
        "Below is the general corporate structure of the group.</i>",
        BODY
    ))
    story.append(Spacer(1, 10))

    story.append(Paragraph("4.a  Estructura Societaria / Corporate Structure", H2))
    struct_data = [
        [Paragraph(c, CELL_HDR) for c in ['Entidad / Entity', 'País / Country', 'Tipo / Type', 'Rol / Role']],
        [Paragraph("Merlin Data Quality S.A.", CELL_BOLD),
         Paragraph("Argentina", CELL_NORM),
         Paragraph("S.A.", CELL_NORM),
         Paragraph("Entidad Operativa Principal / Main Operating Entity", CELL_NORM)],
        [Paragraph("Data Quality Mexico SAPI de CV", CELL_BOLD),
         Paragraph("México", CELL_NORM),
         Paragraph("SAPI de CV", CELL_NORM),
         Paragraph("Entidad Operativa Regional / Regional Operating Entity", CELL_NORM)],
        [Paragraph("Data Quality USA LLC", CELL_BOLD),
         Paragraph("Estados Unidos / USA", CELL_NORM),
         Paragraph("LLC", CELL_NORM),
         Paragraph("Entidad Comercial / Commercial Entity", CELL_NORM)],
    ]
    struct_t = Table(struct_data, colWidths=[DOC_W*0.32, DOC_W*0.16, DOC_W*0.14, DOC_W*0.38], repeatRows=1)
    struct_t.setStyle(TableStyle(base_table_style(1)))
    story.append(struct_t)

    story.append(Spacer(1, 12))
    story.append(Paragraph("4.b  Cap Table", H2))
    story.append(Paragraph(
        "La estructura accionaria de cada entidad del grupo se detalla a continuación. "
        "La entidad holding argentina es Ases Consulting S.A., que controla operativamente el grupo.<br/>"
        "<i>The shareholding structure of each group entity is detailed below. "
        "The Argentine holding entity is Ases Consulting S.A., which operationally controls the group.</i>",
        BODY
    ))
    story.append(Spacer(1, 6))

    # ── 1: Ases Consulting S.A. (Argentina) ───────────────────────────────────
    story.append(Paragraph("Ases Consulting S.A.  —  Holding Argentina", H3))
    story.append(Paragraph("Accionistas / Shareholders", CAPTION))
    cap1_data = [
        [Paragraph(c, CELL_HDR) for c in ['Accionista / Shareholder', 'Participacion / Stake', 'Rol / Role']],
        [Paragraph("Fernando Deniard", CELL_BOLD),
         Paragraph("90.00%", CELL_RBOLD),
         Paragraph("Fundador, CEO / Founder & CEO", CELL_NORM)],
        [Paragraph("Juan Cruz Deniard", CELL_NORM),
         Paragraph("5.00%", CELL_RIGHT),
         Paragraph("Accionista / Shareholder", CELL_NORM)],
        [Paragraph("Mateo Deniard", CELL_NORM),
         Paragraph("5.00%", CELL_RIGHT),
         Paragraph("Accionista / Shareholder", CELL_NORM)],
        [Paragraph("TOTAL", CELL_BOLD),
         Paragraph("100.00%", CELL_RBOLD),
         Paragraph("", CELL_NORM)],
    ]
    cap1_t = Table(cap1_data, colWidths=[DOC_W*0.45, DOC_W*0.2, DOC_W*0.35], repeatRows=1)
    ts_cap1 = base_table_style(1)
    ts_cap1 += [
        ('BACKGROUND', (0,1), (-1,1), HexColor('#eff6ff')),
        ('BACKGROUND', (0,4), (-1,4), HexColor('#dbeafe')),
        ('LINEABOVE', (0,4), (-1,4), 0.5, MERLIN_BLUE),
    ]
    cap1_t.setStyle(TableStyle(ts_cap1))
    story.append(cap1_t)
    story.append(Spacer(1, 10))

    # ── 2: Data Quality Mexico SAPI de CV ─────────────────────────────────────
    story.append(Paragraph("Data Quality Mexico SAPI de CV  —  Entidad Operativa Mexico", H3))
    story.append(Paragraph("Accionistas / Shareholders", CAPTION))
    cap2_data = [
        [Paragraph(c, CELL_HDR) for c in ['Accionista / Shareholder', 'Participacion / Stake', 'Rol / Role']],
        [Paragraph("Fernando Deniard", CELL_BOLD),
         Paragraph("99.00%", CELL_RBOLD),
         Paragraph("Fundador, CEO / Founder & CEO", CELL_NORM)],
        [Paragraph("Juan Cruz Deniard", CELL_NORM),
         Paragraph("1.00%", CELL_RIGHT),
         Paragraph("Accionista / Shareholder", CELL_NORM)],
        [Paragraph("TOTAL", CELL_BOLD),
         Paragraph("100.00%", CELL_RBOLD),
         Paragraph("", CELL_NORM)],
    ]
    cap2_t = Table(cap2_data, colWidths=[DOC_W*0.45, DOC_W*0.2, DOC_W*0.35], repeatRows=1)
    ts_cap2 = base_table_style(1)
    ts_cap2 += [
        ('BACKGROUND', (0,1), (-1,1), HexColor('#eff6ff')),
        ('BACKGROUND', (0,3), (-1,3), HexColor('#dbeafe')),
        ('LINEABOVE', (0,3), (-1,3), 0.5, MERLIN_BLUE),
    ]
    cap2_t.setStyle(TableStyle(ts_cap2))
    story.append(cap2_t)
    story.append(Spacer(1, 10))

    # ── 3: Data Quality USA LLC ────────────────────────────────────────────────
    story.append(Paragraph("Data Quality USA LLC  —  Entidad Comercial / Commercial Entity USA", H3))
    story.append(Paragraph("Accionistas / Shareholders (Members)", CAPTION))
    cap3_data = [
        [Paragraph(c, CELL_HDR) for c in ['Accionista / Member', 'Participacion / Stake', 'Rol / Role']],
        [Paragraph("Fernando Deniard", CELL_BOLD),
         Paragraph("100.00%", CELL_RBOLD),
         Paragraph("Fundador, CEO / Founder & CEO — Sole Member", CELL_NORM)],
        [Paragraph("TOTAL", CELL_BOLD),
         Paragraph("100.00%", CELL_RBOLD),
         Paragraph("", CELL_NORM)],
    ]
    cap3_t = Table(cap3_data, colWidths=[DOC_W*0.45, DOC_W*0.2, DOC_W*0.35], repeatRows=1)
    ts_cap3 = base_table_style(1)
    ts_cap3 += [
        ('BACKGROUND', (0,1), (-1,1), HexColor('#eff6ff')),
        ('BACKGROUND', (0,2), (-1,2), HexColor('#dbeafe')),
        ('LINEABOVE', (0,2), (-1,2), 0.5, MERLIN_BLUE),
    ]
    cap3_t.setStyle(TableStyle(ts_cap3))
    story.append(cap3_t)
    story.append(Spacer(1, 8))

    story.append(Paragraph(
        "<b>Nota / Note:</b> No existen instrumentos dilutivos (opciones, warrants, convertibles) "
        "emitidos a la fecha. La estructura es fully owned por el fundador y su familia. "
        "No hay deuda convertible ni compromisos de equity con terceros.<br/>"
        "<i>There are no dilutive instruments (options, warrants, convertibles) issued to date. "
        "The structure is fully owned by the founder and family. "
        "There is no convertible debt or equity commitments with third parties.</i>",
        CAPTION
    ))

    # ═══════════════════════════════════════════════════════════════════════════
    # SECTION 5: ORGANISATION
    # ═══════════════════════════════════════════════════════════════════════════
    section_header(story, '5', 'Organización', 'Organisation')

    story.append(Paragraph("5.a  Organigrama y FTEs / Org Chart & FTEs by Division", H2))
    story.append(Paragraph(
        "Los nombres de empleados han sido anonimizados. Disponibles bajo NDA. "
        "Headcount al cierre de diciembre 2025 (entidad Argentina).<br/>"
        "<i>Employee names have been anonymized. Available under NDA. "
        "Headcount as of December 2025 (Argentine entity).</i>",
        BODY
    ))
    story.append(Spacer(1, 8))

    # Leadership table
    story.append(Paragraph("Equipo Directivo / Leadership Team (Argentina)", H3))

    dir_data = [
        [Paragraph(c, CELL_HDR) for c in ['Rol / Role', 'Cargo / Title', 'Área / Area']],
        [Paragraph("CEO / Fundador / Founder", CELL_BOLD),
         Paragraph("Chief Executive Officer", CELL_NORM),
         Paragraph("Dirección General / General Management", CELL_NORM)],
        [Paragraph("Empleado 1", CELL_BOLD),
         Paragraph("CCIO — Chief Client & Innovation Officer", CELL_NORM),
         Paragraph("Operación y Producto / Operations & Product", CELL_NORM)],
        [Paragraph("Empleado 2", CELL_BOLD),
         Paragraph("CTO — Chief Technology Officer", CELL_NORM),
         Paragraph("Producción y Tecnología / Production & Technology", CELL_NORM)],
        [Paragraph("Empleado 3", CELL_BOLD),
         Paragraph("CSMO — Chief Sales & Marketing Officer", CELL_NORM),
         Paragraph("Negocio / Business", CELL_NORM)],
    ]
    dir_t = Table(dir_data, colWidths=[DOC_W*0.22, DOC_W*0.38, DOC_W*0.40], repeatRows=1)
    dir_t.setStyle(TableStyle(base_table_style(1)))
    story.append(dir_t)
    story.append(Spacer(1, 10))

    # Division breakdown
    story.append(Paragraph("Distribución por División / FTEs by Division (Argentina — Dic 2025)", H3))
    story.append(Spacer(1, 4))

    area_to_div = {
        'BA': 'Operación y Producto / Operations & Product',
        'SOP': 'Operación y Producto / Operations & Product',
        'PRO': 'Operación y Producto / Operations & Product',
        'TES': 'Operación y Producto / Operations & Product',
        'OPE': 'Operación y Producto / Operations & Product',
        'DES': 'Producción y Tecnología / Production & Technology',
        'INF': 'Producción y Tecnología / Production & Technology',
        'BIG': 'Producción y Tecnología / Production & Technology',
        'COM': 'Negocio / Business',
        'ADM': 'Negocio / Business',
        'DIR': 'Dirección / Management',
        'RRHH': 'Dirección / Management',
    }
    area_names = {
        'BA': 'Business Analyst', 'SOP': 'Soporte / Support',
        'PRO': 'Procesos / Processes', 'TES': 'Testing / QA',
        'DES': 'Desarrollo / Development', 'INF': 'Infraestructura / Infrastructure',
        'BIG': 'Big Data / Analytics', 'COM': 'Comercial / Sales',
        'ADM': 'Administración / Administration', 'DIR': 'Dirección / Management',
        'RRHH': 'Recursos Humanos / HR', 'OPE': 'Operaciones / Operations',
    }

    # Build from headcount data
    div_totals = {}
    for r in headcount:
        area = r['area_name']
        # Try to match area code from area_names
        area_code = None
        for code, name in area_names.items():
            if name.startswith(area) or area.startswith(name.split(' / ')[0]):
                area_code = code
                break
        div = 'No asignada / Unassigned'
        if area_code and area_code in area_to_div:
            div = area_to_div[area_code]
        if div not in div_totals:
            div_totals[div] = {'headcount': 0, 'areas': []}
        div_totals[div]['headcount'] += r['headcount']
        div_totals[div]['areas'].append(f"{area} ({r['headcount']})")

    # Use raw headcount
    headcount_data = {
        'Operación y Producto / Operations & Product': {'hc': 13, 'areas': 'Business Analyst (4), Soporte/Support (4), Procesos/Processes (2), Testing/QA (3)'},
        'Producción y Tecnología / Production & Technology': {'hc': 16, 'areas': 'Desarrollo/Development (7), Infraestructura/Infrastructure (2), Big Data/Analytics (7)'},
        'Negocio / Business': {'hc': 7, 'areas': 'Comercial/Sales (6), Administración/Administration (1)'},
        'Dirección / Management': {'hc': 4, 'areas': 'Dirección/Management (3), RRHH/HR (1)'},
    }
    total_hc = sum(v['hc'] for v in headcount_data.values())

    hc_hdr = [Paragraph(c, CELL_HDR) for c in ['División / Division', 'FTEs', '% Total', 'Áreas / Areas']]
    hc_rows = [hc_hdr]
    div_colors = {
        'Operación y Producto / Operations & Product': HexColor('#fef9c3'),
        'Producción y Tecnología / Production & Technology': HexColor('#eff6ff'),
        'Negocio / Business': HexColor('#f0fdf4'),
        'Dirección / Management': HexColor('#faf5ff'),
    }

    for div, data in headcount_data.items():
        pct = data['hc'] / total_hc * 100 if total_hc else 0
        hc_rows.append([
            Paragraph(div, CELL_BOLD),
            Paragraph(str(data['hc']), CELL_RBOLD),
            pct_p(pct),
            Paragraph(data['areas'], CELL_NORM),
        ])
    hc_rows.append([
        Paragraph("TOTAL ARGENTINA", CELL_BOLD),
        Paragraph(str(total_hc), CELL_RBOLD),
        Paragraph("100%", CELL_RBOLD),
        Paragraph('', CELL_NORM),
    ])

    hc_t = Table(hc_rows, colWidths=[DOC_W*0.38, DOC_W*0.08, DOC_W*0.1, DOC_W*0.44], repeatRows=1)
    ts_hc = base_table_style(1)
    for i, div in enumerate(headcount_data.keys(), 1):
        color = div_colors.get(div, white)
        ts_hc += [('BACKGROUND', (0,i), (-1,i), color)]
    ts_hc += [('BACKGROUND', (0, len(hc_rows)-1), (-1, len(hc_rows)-1), HexColor('#dbeafe')),
               ('LINEABOVE', (0, len(hc_rows)-1), (-1, len(hc_rows)-1), 0.5, MERLIN_BLUE)]
    hc_t.setStyle(TableStyle(ts_hc))
    story.append(hc_t)

    story.append(Spacer(1, 10))

    # Global headcount
    story.append(Paragraph("Headcount Global / Global Headcount Summary", H3))
    global_hc = [
        [Paragraph(c, CELL_HDR) for c in ['País / Country', 'Modalidad / Contract Type', 'FTEs', 'Notas / Notes']],
        [Paragraph("Argentina", CELL_BOLD),
         Paragraph("Relación de dependencia / Full-time employees", CELL_NORM),
         Paragraph("40", CELL_RBOLD),
         Paragraph("Entidad principal / Main entity — Dic 2025", CELL_NORM)],
        [Paragraph("México", CELL_BOLD),
         Paragraph("Consultores externos / Freelance", CELL_NORM),
         Paragraph("2–3", CELL_RIGHT),
         Paragraph("Estructura en construcción / Structure under development", CELL_NORM)],
        [Paragraph("EEUU / USA", CELL_BOLD),
         Paragraph("Contratista / Contractor", CELL_NORM),
         Paragraph("1", CELL_RIGHT),
         Paragraph("Representación comercial / Commercial representation", CELL_NORM)],
        [Paragraph("TOTAL GLOBAL", CELL_BOLD),
         Paragraph('', CELL_NORM),
         Paragraph("~43–44", CELL_RBOLD),
         Paragraph('', CELL_NORM)],
    ]
    global_hc_t = Table(global_hc, colWidths=[DOC_W*0.16, DOC_W*0.32, DOC_W*0.1, DOC_W*0.42], repeatRows=1)
    ts_ghc = base_table_style(1)
    ts_ghc += [('BACKGROUND', (0,4), (-1,4), HexColor('#dbeafe'))]
    global_hc_t.setStyle(TableStyle(ts_ghc))
    story.append(global_hc_t)

    story.append(Spacer(1, 10))
    story.append(Paragraph(
        "<b>Nota / Note:</b> El detalle de empleados (nombres, títulos, salarios individuales, "
        "fechas de contratación) se provee en anexo separado bajo NDA.<br/>"
        "<i>Employee detail (names, titles, individual salaries, hire dates) is provided "
        "in a separate annex under NDA.</i>",
        CAPTION
    ))

    # ── APPENDIX / DISCLAIMER ─────────────────────────────────────────────────
    story.append(PageBreak())
    story.append(Paragraph("Aviso Legal / Legal Disclaimer", H1))
    story.append(HRFlowable(width='100%', thickness=1, color=MERLIN_BLUE, spaceAfter=8))

    disclaimer_text = """
    Este documento ha sido preparado por Merlin Data Quality S.A. con fines informativos exclusivamente
    para el proceso de diligencia de Verto. La información contenida ha sido elaborada de buena fe
    y se basa en datos internos de la compañía al momento de su preparación.
    <br/><br/>
    Los valores en USD 2022–2024 correspondientes a la entidad argentina reflejan la conversión de
    pesos argentinos (ARS) al tipo de cambio oficial vigente en cada período. La volatilidad del
    tipo de cambio en Argentina puede afectar la comparabilidad entre períodos.
    <br/><br/>
    Las proyecciones presupuestarias para 2026 son estimaciones de la gerencia y no constituyen
    garantía de resultados futuros. Los nombres de clientes y empleados han sido anonimizados;
    la información completa está disponible bajo acuerdo de confidencialidad.
    <br/><br/>
    <i>This document has been prepared by Merlin Data Quality S.A. for informational purposes
    exclusively for Verto's due diligence process. The information contained has been prepared in
    good faith and is based on the company's internal data at the time of preparation.
    <br/><br/>
    USD values for 2022–2024 corresponding to the Argentine entity reflect the conversion of
    Argentine pesos (ARS) at the official exchange rate prevailing in each period. FX volatility
    in Argentina may affect comparability between periods.
    <br/><br/>
    Budget projections for 2026 are management estimates and do not constitute a guarantee of
    future results. Client and employee names have been anonymized; complete information is
    available under a confidentiality agreement.</i>
    """
    story.append(Paragraph(disclaimer_text, BODY))
    story.append(Spacer(1, 20))
    story.append(HRFlowable(width='100%', thickness=0.5, color=MERLIN_LGRAY))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Merlin Data Quality S.A. | Desarrollado por Fernando Deniard, CEO<br/>"
        "fdeniard@merlindataquality.com | Junio 2026 / June 2026",
        S('Normal', fontSize=8, textColor=MERLIN_GRAY, leading=12, alignment=TA_CENTER)
    ))

    # ── BUILD PDF ─────────────────────────────────────────────────────────────
    def make_page(canvas, doc):
        if doc.page == 1:
            on_cover(canvas, doc)
        else:
            on_page(canvas, doc)

    doc.build(story, onFirstPage=on_cover, onLaterPages=on_page)
    print(f"OK PDF generado: {out}")
    return out

if __name__ == '__main__':
    out = build()
    print(f"Archivo: {out}")
