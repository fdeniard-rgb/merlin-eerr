#!/usr/bin/env python3
"""
Servidor local para el Dashboard EERR de Merlin Data Quality.
Fuentes de datos:
  - 2025 Real: PDFs mensuales (1_ENERO.pdf … 12_DICIEMBRE.pdf)
  - 2026 Real: PDFs mensuales (01-2026.pdf … 12-2026.pdf)
  - 2026 Presupuesto: PPTO.xlsx
  - Detalle Sueldos: Detalle Sueldos.xlsx
"""
import json, os, sys, webbrowser, threading, re, math, secrets, ssl
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import db
import security
import auth
import crypto
import auth_config
import salary_parser

# ── Dev mode: set True to bypass login (re-enable before production) ──────────
DEV_MODE = True
_DEV_SESSION = {'email': 'dev@local', 'username': 'Dev', 'role': 'superadmin',
                'user_id': 0, 'name': 'Dev'}

def _send_welcome_email(to_email: str, to_name: str, added_by: str):
    """Send welcome email in a background thread — never raises."""
    def _send():
        try:
            import smtplib
            from email.mime.multipart import MIMEMultipart
            from email.mime.text import MIMEText

            cfg = auth_config
            if not cfg.SMTP_PASSWORD:
                print('[Mail] SMTP_PASSWORD no configurado — email de bienvenida no enviado')
                return

            display = to_name or to_email.split('@')[0].replace('.', ' ').title()
            url     = getattr(cfg, 'PLATFORM_URL', 'https://localhost:8765/merlin-eerr')

            html = f"""<!DOCTYPE html>
<html lang="es">
<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bienvenido a Merlin DQ</title></head>
<body style="margin:0;padding:0;background:#f1f5f9;font-family:'Segoe UI',Arial,sans-serif">
<table width="100%" cellpadding="0" cellspacing="0" style="background:#f1f5f9;padding:40px 0">
  <tr><td align="center">
    <table width="580" cellpadding="0" cellspacing="0" style="background:#fff;border-radius:16px;overflow:hidden;box-shadow:0 4px 24px rgba(0,0,0,.10)">

      <!-- Header -->
      <tr><td style="background:linear-gradient(135deg,#1e3a8a 0%,#1d4ed8 60%,#3b82f6 100%);padding:40px 48px 32px;text-align:center">
        <div style="font-size:28px;font-weight:900;color:#fff;letter-spacing:-0.5px">merlin</div>
        <div style="font-size:11px;color:rgba(255,255,255,.6);text-transform:uppercase;letter-spacing:1.5px;margin-top:4px">data quality</div>
      </td></tr>

      <!-- Body -->
      <tr><td style="padding:40px 48px 32px">
        <p style="font-size:22px;font-weight:800;color:#1e293b;margin:0 0 8px">¡Bienvenido, {display}! 👋</p>
        <p style="font-size:14px;color:#64748b;line-height:1.7;margin:0 0 28px">
          Tu cuenta en la plataforma <strong>Merlin Data Quality</strong> fue creada por {added_by}.
          Ya podés acceder a los módulos de análisis financiero.
        </p>

        <!-- CTA Button -->
        <table cellpadding="0" cellspacing="0" style="margin:0 0 32px">
          <tr><td style="background:#1d4ed8;border-radius:10px;padding:14px 32px">
            <a href="{url}" style="color:#fff;font-size:15px;font-weight:700;text-decoration:none;white-space:nowrap">
              Acceder a la plataforma →
            </a>
          </td></tr>
        </table>

        <!-- Steps -->
        <table width="100%" cellpadding="0" cellspacing="0" style="background:#f8fafc;border-radius:12px;padding:24px;margin-bottom:28px">
          <tr><td>
            <p style="font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:#94a3b8;margin:0 0 16px">Cómo ingresar</p>
            <table cellpadding="0" cellspacing="0" width="100%">
              <tr>
                <td style="width:32px;vertical-align:top">
                  <div style="width:24px;height:24px;background:#dbeafe;border-radius:50%;text-align:center;line-height:24px;font-size:12px;font-weight:700;color:#1d4ed8">1</div>
                </td>
                <td style="padding-left:12px;padding-bottom:12px;font-size:13px;color:#475569;vertical-align:top">
                  Hacé clic en <strong>"Acceder a la plataforma"</strong>
                </td>
              </tr>
              <tr>
                <td style="width:32px;vertical-align:top">
                  <div style="width:24px;height:24px;background:#dbeafe;border-radius:50%;text-align:center;line-height:24px;font-size:12px;font-weight:700;color:#1d4ed8">2</div>
                </td>
                <td style="padding-left:12px;padding-bottom:12px;font-size:13px;color:#475569;vertical-align:top">
                  Iniciá sesión con tu cuenta Google corporativa <strong>({to_email})</strong>
                </td>
              </tr>
              <tr>
                <td style="width:32px;vertical-align:top">
                  <div style="width:24px;height:24px;background:#dbeafe;border-radius:50%;text-align:center;line-height:24px;font-size:12px;font-weight:700;color:#1d4ed8">3</div>
                </td>
                <td style="padding-left:12px;font-size:13px;color:#475569;vertical-align:top">
                  Configurá el autenticador MFA en tu primer ingreso
                </td>
              </tr>
            </table>
          </td></tr>
        </table>

        <p style="font-size:12px;color:#94a3b8;line-height:1.6;margin:0">
          Si tenés algún problema para acceder, contactá al administrador de la plataforma.<br>
          Este es un mensaje automático, por favor no respondas este email.
        </p>
      </td></tr>

      <!-- Footer -->
      <tr><td style="background:#f8fafc;padding:20px 48px;border-top:1px solid #e2e8f0;text-align:center">
        <p style="font-size:11px;color:#94a3b8;margin:0">Merlin Data Quality © 2026 · {cfg.ALLOWED_DOMAIN}</p>
      </td></tr>

    </table>
  </td></tr>
</table>
</body></html>"""

            msg = MIMEMultipart('alternative')
            msg['Subject'] = '¡Bienvenido a Merlin Data Quality!'
            msg['From']    = f'Merlin DQ <{cfg.SMTP_USER}>'
            msg['To']      = to_email
            msg.attach(MIMEText(html, 'html', 'utf-8'))

            with smtplib.SMTP(cfg.SMTP_HOST, cfg.SMTP_PORT) as s:
                s.ehlo()
                s.starttls()
                s.login(cfg.SMTP_USER, cfg.SMTP_PASSWORD)
                s.sendmail(cfg.SMTP_USER, [to_email], msg.as_bytes())
            print(f'[Mail] Bienvenida enviada a {to_email}')
        except Exception as exc:
            print(f'[Mail] Error enviando bienvenida a {to_email}: {exc}')

    threading.Thread(target=_send, daemon=True).start()

def _prefill_cons_map(con):
    """Rebuild cons_account_map using AR accounts as the consolidation base.
    AR accounts define the rows with section-based cons_code numbering:
      income: 1, 2, 3...  (all income sections share the sequence)
      expense: 101,102... / 201,202... / 301,302... per section (sort_order * 100)
    MX-only and US-only accounts are appended with no cons_code.
    Always replaces existing data."""
    # Section base codes for expense: sort_order maps to hundreds
    # AR sort_order: income=1,2; expense sections=3,4,5,6,7,8
    # We want expense base = (sort_order - 2) * 100
    # e.g. sort_order 3 → 100, 4 → 200, ... 8 → 600
    con.execute('DELETE FROM cons_account_map')
    rows = con.execute('''
        SELECT a.code, a.name_es, c.code as country,
               s.section_code, s.acct_type, s.sort_order as sec_sort
        FROM accounts a
        JOIN countries c ON c.id = a.country_id
        JOIN account_sections s ON s.id = a.section_id
        ORDER BY c.code, s.acct_type DESC, s.sort_order, a.code
    ''').fetchall()
    ar = [r for r in rows if r['country'] == 'AR']
    mx = [r for r in rows if r['country'] == 'MX']
    us = [r for r in rows if r['country'] == 'US']

    income_counter = 1
    expense_counters = {}  # section_code -> next code within that hundred

    sort_order = 0
    for r in ar:
        if r['acct_type'] == 'income':
            cons_code = income_counter
            income_counter += 1
        else:
            sec = r['section_code']
            if sec not in expense_counters:
                # base = (sec_sort - 2) * 100, so sort_order 3→100, 4→200 …
                base = (r['sec_sort'] - 2) * 100
                expense_counters[sec] = base + 1
            cons_code = expense_counters[sec]
            expense_counters[sec] += 1
        con.execute(
            'INSERT INTO cons_account_map(cons_name,cons_type,cons_code,ar_code,sort_order) VALUES(?,?,?,?,?)',
            (r['name_es'], r['acct_type'], cons_code, r['code'], sort_order)
        )
        sort_order += 1
    for r in mx:
        con.execute(
            'INSERT INTO cons_account_map(cons_name,cons_type,mx_code,sort_order) VALUES(?,?,?,?)',
            (r['name_es'], r['acct_type'], r['code'], sort_order)
        )
        sort_order += 1
    for r in us:
        con.execute(
            'INSERT INTO cons_account_map(cons_name,cons_type,us_code,sort_order) VALUES(?,?,?,?)',
            (r['name_es'], r['acct_type'], r['code'], sort_order)
        )
        sort_order += 1
    con.commit()
    return sort_order


def _load_config():
    p = Path(__file__).parent.parent / 'datos' / 'config.json'
    if p.exists():
        try: return json.load(open(p))
        except Exception: pass
    return {}

def _save_config(cfg):
    p = Path(__file__).parent.parent / 'datos' / 'config.json'
    with open(p, 'w') as f: json.dump(cfg, f, indent=2)

def _check_ollama(base_url='http://localhost:11434'):
    import urllib.request
    try:
        with urllib.request.urlopen(f'{base_url}/api/tags', timeout=3) as r:
            data = json.loads(r.read())
            return {'running': True, 'models': [m['name'] for m in data.get('models', [])]}
    except Exception:
        return {'running': False, 'models': []}

def check_ai_status():
    cfg      = _load_config()
    provider = cfg.get('ai_provider', 'ollama')
    if provider == 'ollama':
        url    = cfg.get('ollama_url', 'http://localhost:11434')
        model  = cfg.get('ollama_model', '')
        status = _check_ollama(url)
        return {'provider':'ollama', 'running':status['running'],
                'models':status['models'], 'model':model,
                'configured': status['running'] and bool(model)}
    else:
        key = cfg.get('anthropic_api_key','') or os.environ.get('ANTHROPIC_API_KEY','')
        return {'provider':'anthropic', 'configured':bool(key),
                'running':True, 'models':[], 'model':'claude-haiku'}


def build_data_context(country, year):
    """Contexto compacto para LLM local — tabla cruzada mes × sección."""
    MN = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']
    con = db.connect()

    # ── Resumen mensual por sección ──────────────────────────────────────────
    rows = con.execute('''
        SELECT p.month, s.name_es, s.acct_type, s.sort_order,
               SUM(p.amount_usd) AS tot
        FROM pl_monthly p
        JOIN accounts       a ON a.id = p.account_id
        JOIN account_sections s ON s.id = a.section_id
        JOIN countries      c ON c.id = a.country_id
        WHERE c.code=? AND p.year=?
        GROUP BY p.month, s.section_code
        ORDER BY s.sort_order, p.month
    ''', (country, year)).fetchall()

    # Organizar: sección → {month → value}
    secs = {}
    for r in rows:
        if r['name_es'] not in secs:
            secs[r['name_es']] = {'type': r['acct_type'], 'so': r['sort_order'], 'v': {}}
        secs[r['name_es']]['v'][r['month']] = r['tot'] or 0

    avail = sorted({r['month'] for r in rows})
    if not avail:
        con.close(); return f"Sin datos para {country} {year}."

    hdr_m = ''.join(f'{MN[m-1]:>8}' for m in avail)
    sep   = '-' * (28 + 8 * len(avail))

    lines = [f"P&L {country} {year} — valores en miles USD\n",
             f"{'Concepto':<28}{hdr_m}", sep]

    tot_inc = {m: 0.0 for m in avail}
    tot_exp = {m: 0.0 for m in avail}

    for name, d in sorted(secs.items(), key=lambda x: x[1]['so']):
        vals = ''.join(f"{d['v'].get(m,0)/1000:>8.1f}" for m in avail)
        lines.append(f"  {name[:26]:<26}{vals}")
        for m in avail:
            (tot_inc if d['type']=='income' else tot_exp)[m] += d['v'].get(m,0)

    lines.append(sep)
    lines.append(f"{'TOTAL INGRESOS':<28}" + ''.join(f"{tot_inc[m]/1000:>8.1f}" for m in avail))
    lines.append(f"{'TOTAL GASTOS':<28}"   + ''.join(f"{tot_exp[m]/1000:>8.1f}" for m in avail))
    res = {m: tot_inc[m]-tot_exp[m] for m in avail}
    lines.append(f"{'RESULTADO NETO':<28}" + ''.join(f"{res[m]/1000:>8.1f}" for m in avail))

    # Variación mes anterior para gastos (útil para detectar picos)
    lines.append(f"\n{'Var% Gastos vs mes ant.':<28}" + ''.join(
        f"{'--':>8}" if i==0 else
        f"{((tot_exp[avail[i]]-tot_exp[avail[i-1]])/max(abs(tot_exp[avail[i-1]]),1)*100):>7.0f}%"
        for i,m in enumerate(avail)
    ))

    # ── Tipo de cambio ────────────────────────────────────────────────────────
    fx_cur = 'ARS' if country=='AR' else ('MXN' if country=='MX' else None)
    if fx_cur:
        fx = con.execute(
            "SELECT month,rate FROM exchange_rates WHERE currency_from=? AND year=? ORDER BY month",
            (fx_cur, year)
        ).fetchall()
        if fx:
            lines.append(f"\nTipo de cambio {fx_cur}/USD: " +
                         '  '.join(f"{MN[r['month']-1]}={r['rate']:.0f}" for r in fx))

    # ── Top cuentas por variación absoluta (picos) ───────────────────────────
    if len(avail) >= 2:
        m_cur, m_prev = avail[-1], avail[-2]
        top = con.execute('''
            SELECT a.name_es, s.name_es AS sec,
                   MAX(CASE WHEN p.month=? THEN p.amount_usd ELSE 0 END) AS cur,
                   MAX(CASE WHEN p.month=? THEN p.amount_usd ELSE 0 END) AS prev
            FROM pl_monthly p
            JOIN accounts a ON a.id=p.account_id
            JOIN account_sections s ON s.id=a.section_id
            JOIN countries c ON c.id=a.country_id
            WHERE c.code=? AND p.year=? AND p.month IN (?,?)
            GROUP BY a.id
            HAVING ABS(cur-prev) > 1000
            ORDER BY ABS(cur-prev) DESC LIMIT 10
        ''', (m_cur, m_prev, country, year, m_cur, m_prev)).fetchall()
        if top:
            lines.append(f"\nCuentas con mayor variación {MN[m_prev-1]}→{MN[m_cur-1]} (USD):")
            for r in top:
                diff = (r['cur'] or 0) - (r['prev'] or 0)
                lines.append(f"  {r['name_es'][:40]:<40}  {diff:>+10,.0f}")

    # ── Presupuesto (resumen) ─────────────────────────────────────────────────
    brows = con.execute('''
        SELECT b.month, SUM(b.amount_usd) AS tot
        FROM pl_budget b JOIN countries c ON c.id=b.country_id
        WHERE c.code=? AND b.year=? GROUP BY b.month ORDER BY b.month
    ''', (country, year)).fetchall()
    if brows:
        bmap = {r['month']: r['tot'] for r in brows}
        lines.append(f"\n{'PPTO total':<28}" +
                     ''.join(f"{bmap.get(m,0)/1000:>8.1f}" for m in avail))
        lines.append(f"{'REAL vs PPTO':<28}" +
                     ''.join(f"{(res[m]-bmap.get(m,0))/1000:>8.1f}" for m in avail))

    con.close()
    return '\n'.join(lines)


SYSTEM_PROMPT = (
    "Sos un analista financiero senior de Merlin Data Quality. "
    "Tenés acceso a los datos del Estado de Resultados (P&L) de la empresa. "
    "Analizá los números y respondé de forma clara, concisa y en español. "
    "Usá cifras concretas para fundamentar tus respuestas. "
    "Cuando detectes variaciones importantes, explicá las causas usando los datos específicos."
)

def call_llm_chat(question, context):
    cfg      = _load_config()
    provider = cfg.get('ai_provider', 'ollama')

    if provider == 'ollama':
        model = cfg.get('ollama_model', '')
        if not model: return '__NO_CONFIG__'
        url = cfg.get('ollama_url', 'http://localhost:11434').rstrip('/')
        import urllib.request
        payload = json.dumps({
            'model': model,
            'messages': [
                {'role': 'system', 'content': SYSTEM_PROMPT},
                {'role': 'user',   'content': f"Datos financieros:\n\n{context}\n\n---\nPregunta: {question}"}
            ],
            'stream': False,
            'options': {'temperature': 0.2, 'num_predict': 1200, 'num_ctx': 4096}
        }).encode('utf-8')
        req = urllib.request.Request(f'{url}/api/chat', data=payload,
                                     headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                return json.loads(resp.read()).get('message', {}).get('content', 'Sin respuesta')
        except Exception as e:
            return f"Error Ollama: {e}"

    else:  # anthropic
        key = cfg.get('anthropic_api_key', '') or os.environ.get('ANTHROPIC_API_KEY', '')
        if not key: return '__NO_CONFIG__'
        try:
            import anthropic
            client = anthropic.Anthropic(api_key=key)
            msg = client.messages.create(
                model='claude-haiku-4-5-20251001', max_tokens=1200,
                system=SYSTEM_PROMPT,
                messages=[{'role':'user',
                           'content': f"Datos financieros:\n\n{context}\n\n---\nPregunta: {question}"}]
            )
            return msg.content[0].text
        except Exception as e:
            return f"Error Anthropic: {e}"


ADMIN_ALL   = {'countries','account_sections','accounts','pl_monthly','pl_budget',
               'exchange_rates','ipc_monthly','transactions','salary_details','data_loads',
               'v_pl_monthly','v_pl_summary'}
ADMIN_WRITE = ADMIN_ALL - {'v_pl_monthly','v_pl_summary'}

BASE     = Path(__file__).parent          # dashboard/
PDF_DIR  = BASE.parent / 'datos'          # datos/
AR_DIR   = PDF_DIR / 'AR'                 # datos/AR/
MX_DIR   = PDF_DIR / 'MX'                 # datos/MX/
EEUU_DIR = PDF_DIR / 'EEUU'               # datos/EEUU/
DATA_JSON = BASE / 'data.json'

MONTHS_LONG = ['ENERO','FEBRERO','MARZO','ABRIL','MAYO','JUNIO',
               'JULIO','AGOSTO','SEPTIEMBRE','OCTUBRE','NOVIEMBRE','DICIEMBRE']
MONTHS_SHORT = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']

# Dolar BNA Billete Vendedor — último día hábil de cada mes
# 2024: crawling peg ~2% mensual desde base dic-2023 ~808
RATES_2024 = [824.0, 840.0, 857.0, 875.0, 893.0, 911.0, 929.0, 948.0, 967.0, 987.0, 1007.0, 1064.0]
# 2025: crawling peg hasta abr, luego banda flotante (salto jul)
RATES_2025 = [1073.5, 1084.25, 1093.5, 1190.0, 1195.0, 1215.0, 1380.0, 1360.0, 1400.0, 1475.0, 1475.0, 1480.0]
# 2026: completar con los valores reales del BNA cada fin de mes
RATES_2026_ACTUAL = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
RATE_2026_FALLBACK = 1500.0

# Banxico FIX — MXN/USD último día hábil del mes (aproximado; actualizar desde banxico.org.mx)
RATES_MXN_USD_2025 = [20.56, 20.27, 20.40, 19.72, 19.47, 18.86, 17.71, 19.51, 19.64, 20.04, 20.32, 20.27]
RATES_MXN_USD_2026 = [20.45, 20.56, 20.75, 21.00, 21.00, 21.00, 21.00, 21.00, 21.00, 21.00, 21.00, 21.00]

# IPC INDEC — variación mensual (%)
IPC_2024 = [20.6, 13.2, 11.0, 8.8, 4.2, 4.6, 4.0, 4.2, 3.5, 2.4, 2.4, 2.7]
IPC_2025 = [2.3,  2.4,  3.7,  3.3, 3.3, 3.7, 2.7, 2.5, 3.5, 2.9, 2.4, 2.7]
IPC_2026 = [2.2,  2.4,  3.7,  0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]  # completar mensualmente

# ──────────── PDF Parsing ────────────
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
        s = re.sub(r'[^\d.]', '', s)
        val = float(s)
        return -val if neg else val
    except:
        return 0.0

KEYS = {
    '4.1.1/00/00': 'ingresos_ord',
    '4.1.2/00/00': 'ingresos_ext',
    '4.2.0/00/00': 'gastos',
    '4.2.1/01/00': 'Impl',
    '4.2.1/02/00': 'I&D',
    '4.2.1/03/00': 'Admin',
    '4.2.1/04/00': 'Comerc',
    '4.2.1/05/00': 'Finan',
    '4.2.1/07/00': 'Impst',
}
AREA_MAP = {'Impl':0, 'I&D':1, 'Admin':2, 'Comerc':3, 'Finan':4, 'Impst':5}

def extract_pdf(path):
    """Parse a monthly P&L PDF and return structured data in ARS."""
    import PyPDF2
    d = {'ingresos': 0.0, 'gastos': 0.0, 'res': 0.0,
         'areas': [0.0]*6, 'det': {}}
    if not os.path.exists(path):
        return None
    try:
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join([p.extract_text() or '' for p in reader.pages])
        for line in text.split('\n'):
            # Match Section Totals (4.1.1/00/00, 4.1.2/00/00, 4.2.1/00/00)
            for code, k in KEYS.items():
                if code in line:
                    idx = line.find(code)
                    parts = line[:idx].strip().split()
                    if not parts: continue
                    val = parse_num(parts[-1])
                    if k == 'ingresos_ord' or k == 'ingresos_ext':
                        d['ingresos'] += abs(val)
                    elif k == 'gastos':
                        d['gastos'] = abs(val)
                    elif k in AREA_MAP:
                        d['areas'][AREA_MAP[k]] = abs(val)

            # Match Detail line items (e.g. 4.1.2/04/00)
            m_regex = re.search(r'(4\.[12]\.[12]\d?)/(\d{1,2})/(\d{1,2})', line)
            if m_regex:
                prefix = m_regex.group(1)
                sec_part = m_regex.group(2).zfill(2)
                sub = m_regex.group(3).zfill(2)
                code_full = f"{prefix}/{sec_part}/{sub}"
                
                is_detail = False
                if prefix == '4.1.1' and sub != '00':
                    sec = '00_1'; is_detail = True
                elif prefix == '4.1.2' and sec_part != '00':
                    sec = '00_2'; is_detail = True
                elif prefix == '4.2.1' and sub != '00':
                    sec = sec_part; is_detail = True
                
                if is_detail:
                    idx2 = line.find(code_full)
                    left = line[:idx2].strip().split()
                    if left:
                        val2 = parse_num(left[-1])
                        if prefix.startswith('4.1'): val2 = abs(val2)
                        name2 = ' '.join(left[:-1]).strip()
                        if 'Servicios Prestados' in name2: 
                            continue
                        if val2 != 0:
                            if sec not in d['det']: d['det'][sec] = {}
                            d['det'][sec][code_full] = {'name': name2, 'val': val2}

        d['res'] = d['ingresos'] - d['gastos']
        return d
    except Exception as e:
        print(f"  [WARN] Error parsing {path}: {e}")
        return None

def parse_mayores_account(path, account_code, exclude_keywords=None):
    """
    Parse a Mayores PDF and return the net income for an account,
    excluding entries whose description matches any keyword in exclude_keywords.
    Returns the last running credit-saldo tracked across non-excluded entries.
    """
    import PyPDF2
    if exclude_keywords is None:
        exclude_keywords = []
    if not os.path.exists(path):
        return None
    try:
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join([p.extract_text() or '' for p in reader.pages])
        lines = text.split('\n')
        date_re = re.compile(r'^\d{2}/\d{2}/\d{2}\s')
        in_account = False
        last_clean_saldo = None
        for line in lines:
            if not in_account:
                if account_code in line and 'Total de la cuenta' not in line:
                    in_account = True
                continue
            if 'Total de la cuenta' in line and account_code in line:
                break
            if not date_re.match(line):
                continue
            if any(kw.lower() in line.lower() for kw in exclude_keywords):
                continue
            # Running saldo shown as (number) — credit balance = income
            m = re.search(r'\(([\d.]+,\d{2})\)', line)
            if m:
                last_clean_saldo = parse_num(m.group(1))
        return last_clean_saldo
    except Exception as e:
        print(f"  [WARN] parse_mayores_account {path}: {e}")
        return None

MONTHS_ES = [m.title() for m in MONTHS_LONG]
_NUM_PAT = r'\d{1,3}(?:\.\d{3})*,\d{2}'
# Handles both credit accounts (balance in parens) and debit accounts (plain balance)
_TXN_RE  = re.compile(rf'^(\d{{2}}/\d{{2}}/\d{{2}})\s+(\S+)\s+(.+?)\s+({_NUM_PAT})\s+\(?{_NUM_PAT}\)?')

def parse_mayores_transactions(path, account_code):
    """Return list of {date, ref, desc, amount} journal entries for account in a Mayores PDF."""
    import PyPDF2
    if not os.path.exists(path):
        return []
    try:
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join(p.extract_text() or '' for p in reader.pages)
        in_account = False
        entries = []
        for line in text.split('\n'):
            if not in_account:
                if account_code in line and 'Total de la cuenta' not in line:
                    in_account = True
                continue
            if 'Total de la cuenta' in line:
                break
            m = _TXN_RE.match(line.strip())
            if m:
                desc = m.group(3).strip()
                if 'servicios a devengar' in desc.lower():
                    continue
                amount = parse_num(m.group(4))
                # Credit notes reduce the account balance (S/NC = Nota de Crédito)
                if desc.upper().startswith('S/NC'):
                    amount = -amount
                entries.append({
                    'date': m.group(1), 'ref': m.group(2),
                    'desc': desc, 'amount': amount
                })
        return entries
    except Exception as e:
        print(f"  [WARN] parse_mayores_transactions {path}: {e}")
        return []

def parse_mx_balanza(path):
    """Parse a Balanza de Comprobación PDF. Returns {account_code: {desc, saldo_fin}}.
    Column order confirmed: Debe | Haber | Saldo_fin | Saldo_ini."""
    import PyPDF2
    results = {}
    if not os.path.exists(path):
        return results
    try:
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join(p.extract_text() or '' for p in reader.pages)
        NUM = r'[\d,]+\.\d{2}'
        pat = re.compile(
            r'^\s*(\d-[\d\w-]+)\s+(.+?)\s+(' + NUM + r')\s+(' + NUM + r')\s+(' + NUM + r')\s+(' + NUM + r')\s*$'
        )
        for line in text.split('\n'):
            m = pat.match(line.strip())
            if m:
                code, desc, _debe, _haber, saldo_fin_s, _saldo_ini = m.groups()
                results[code] = {'desc': desc.strip(), 'saldo_fin': float(saldo_fin_s.replace(',', ''))}
    except Exception as e:
        print(f'  [WARN] parse_mx_balanza {path}: {e}')
    return results

def build_mx_year_data(year):
    """Build monthly MXN P&L from cumulative Balanza PDFs using YTD deltas."""
    MX_INC = {
        '4-1-01-00-0000': ('00_1', 'Ventas Licencias Cloud',  'Cloud License Sales'),
        '7-1-02-00-0000': ('00_2', 'Productos Financieros',   'Financial Income'),
        '7-1-03-02-0000': ('00_2', 'Otros Productos',          'Other Income'),
    }
    MX_GAS = {
        '5-1-01-00-0000': ('p03', 'Costo de Ventas',           'Cost of Sales'),
        '6-1-02-00-0000': ('p01', 'Asimilados a Salarios',     'Assimilated Salaries'),
        '6-1-16-00-0000': ('p01', 'Honorarios',                'Professional Fees'),
        '6-1-06-00-0000': ('p02', 'Viáticos',                  'Travel Expenses'),
        '6-1-08-00-0000': ('p02', 'Gasolina y Lubricantes',   'Fuel & Lubricants'),
        '6-1-09-00-0000': ('p02', 'Propaganda y Publicidad',  'Advertising & Promotion'),
        '6-1-14-00-0000': ('p02', 'Arrendamiento',             'Rent'),
        '6-1-18-00-0000': ('p02', 'Servicio Telefónico',       'Phone Service'),
        '6-1-21-00-0000': ('p02', 'Cuotas y Suscripciones',   'Dues & Subscriptions'),
        '6-1-22-00-0000': ('p02', 'Impuestos y Derechos',      'Taxes & Duties'),
        '6-1-25-00-0000': ('p02', 'Transporte',                'Transportation'),
        '6-1-27-00-0000': ('p02', 'Comisiones Bancarias',      'Bank Commissions'),
        '6-1-50-00-0000': ('p02', 'Gastos Contables',          'Accounting Fees'),
        '7-1-01-00-0000': ('p05', 'Gastos Financieros',        'Financial Expenses'),
        '7-1-03-01-0000': ('p05', 'Otros Gastos',              'Other Expenses'),
    }
    ALL_ACCTS = {**MX_INC, **MX_GAS}

    monthly_bals = {}
    for mi in range(12):
        path = MX_DIR / f'DQMX-{str(mi + 1).zfill(2)}-{year}.pdf'
        if path.exists():
            monthly_bals[mi] = parse_mx_balanza(str(path))

    if not monthly_bals:
        return None

    # Compute monthly deltas from cumulative YTD balances
    monthly_vals = {code: [0.0] * 12 for code in ALL_ACCTS}
    prev_bal = {}
    for mi in range(12):
        if mi not in monthly_bals:
            continue  # missing month: prev_bal unchanged, delta is 0
        cur_bal = monthly_bals[mi]
        for code in ALL_ACCTS:
            cur = cur_bal.get(code, {}).get('saldo_fin', 0.0)
            prv = prev_bal.get(code, {}).get('saldo_fin', 0.0)
            monthly_vals[code][mi] = cur - prv
        prev_bal = cur_bal

    details = {}
    ing_mxn = [0.0] * 12
    gas_mxn = [0.0] * 12

    for code, (sec, name, name_en) in MX_INC.items():
        vals = monthly_vals[code]
        if any(v != 0 for v in vals):
            details.setdefault(sec, {})[code] = {'name': name, 'name_en': name_en, 'vals_ars': list(vals)}
            for m in range(12):
                ing_mxn[m] += vals[m]

    for code, (sec, name, name_en) in MX_GAS.items():
        vals = monthly_vals[code]
        if any(v != 0 for v in vals):
            details.setdefault(sec, {})[code] = {'name': name, 'name_en': name_en, 'vals_ars': list(vals)}
            for m in range(12):
                gas_mxn[m] += vals[m]

    return {'ing_mxn': ing_mxn, 'gas_mxn': gas_mxn, 'details': details}

def parse_us_pl(path):
    """Parse an annual P&L PDF for EEUU. Returns {account_name: {'2024': amt, '2025': amt}}."""
    import PyPDF2
    if not os.path.exists(path):
        return {}
    try:
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join(p.extract_text() or '' for p in reader.pages)
        NUM = r'[\d,]+\.\d{2}'
        pat = re.compile(r'^(.+?)\s+(' + NUM + r')\s+(' + NUM + r')\s+' + NUM + r'\s*$')
        result = {}
        for line in text.split('\n'):
            m = pat.match(line.strip())
            if not m:
                continue
            desc = m.group(1).strip()
            if desc.startswith(('Total', 'Net', 'Ordinary')):
                continue
            result[desc] = {
                '2024': float(m.group(2).replace(',', '')),
                '2025': float(m.group(3).replace(',', '')),
            }
        return result
    except Exception as e:
        print(f'  [WARN] parse_us_pl {path}: {e}')
        return {}

def build_us_year_data(year):
    """Build monthly USD data for EEUU from annual P&L PDF (distributed evenly across 12 months)."""
    path = EEUU_DIR / 'DATA QUALITY USA-2025.pdf'
    items = parse_us_pl(str(path))
    if not items:
        return None
    yr = str(year)

    # Spanish names and section mapping
    US_INC = {
        'Consulting Income': ('00_1', 'Ingresos por Consultoría', 'Consulting Revenue'),
    }
    US_GAS = {
        'CONTRACTOR OUTSIDE USA': ('e01', 'Contratistas Externos',    'External Contractors'),
        'Professional Fees':       ('e01', 'Honorarios Profesionales', 'Professional Fees'),
        'Bank Service Charges':    ('e02', 'Comisiones Bancarias',     'Bank Commissions'),
        'Travel Expense':          ('e02', 'Viáticos y Viajes',        'Travel & Expenses'),
    }

    def spread(annual):
        base = annual / 12.0
        return [base] * 12

    details = {}
    ing_usd = [0.0] * 12
    gas_usd = [0.0] * 12

    for orig, (sec, es_name, en_name) in US_INC.items():
        annual = items.get(orig, {}).get(yr, 0.0)
        if annual:
            vals = spread(annual)
            details.setdefault(sec, {})[orig] = {'name': es_name, 'name_en': en_name, 'vals_ars': vals}
            for m in range(12): ing_usd[m] += vals[m]

    for orig, (sec, es_name, en_name) in US_GAS.items():
        annual = items.get(orig, {}).get(yr, 0.0)
        if annual:
            vals = spread(annual)
            details.setdefault(sec, {})[orig] = {'name': es_name, 'name_en': en_name, 'vals_ars': vals}
            for m in range(12): gas_usd[m] += vals[m]

    return {'ing_usd': ing_usd, 'gas_usd': gas_usd, 'details': details}

def parse_sueldos_detail(xlsx_path, account_code, year, month_idx):
    """Return list of {name, bruto, no_rem, sac, vac, total} for salary account from Excel."""
    import openpyxl
    if not os.path.exists(xlsx_path):
        return []
    try:
        wb = openpyxl.load_workbook(xlsx_path, data_only=True)
        sheet_name = f"{MONTHS_ES[month_idx]} {year}"
        if sheet_name not in wb.sheetnames:
            return []
        ws = wb[sheet_name]
        code_clean = account_code.strip()
        entries = []
        for row in ws.iter_rows(values_only=True):
            if str(row[0] or '').strip() != code_clean:
                continue
            name = row[1]
            if not name or not isinstance(name, str):
                continue
            bruto  = float(row[3] or 0)
            no_rem = float(row[4] or 0)
            sac    = float(row[5] or 0)
            vac    = float(row[6] or 0)
            if bruto == 0:
                continue
            entries.append({'name': name, 'bruto': bruto, 'no_rem': no_rem,
                            'sac': sac, 'vac': vac, 'total': bruto + no_rem + sac + vac})
        return entries
    except Exception as e:
        print(f"  [WARN] parse_sueldos_detail: {e}")
        return []

def safe_float(v, default=0.0):
    if v is None: return default
    if isinstance(v, (int, float)): return float(v)
    try: return float(v)
    except: return default

def parse_ppto_excel(path):
    import openpyxl
    result = {
        'ingresos': [0.0]*12, 'gastos': [0.0]*12, 'resultado': [0.0]*12,
        'areas': [0.0]*6, 'rates_2026': [RATE_2026_FALLBACK]*12,
        'mx2026': {'ingresos':[0.0]*12, 'gastos':[0.0]*12},
        'eeuu2026': {'ingresos':[0.0]*12, 'gastos':[0.0]*12},
        'det': {}
    }
    if not os.path.exists(path): return result
    try:
        wb = openpyxl.load_workbook(path, data_only=True)
        if 'AR 2026' not in wb.sheetnames: return result
        ws = wb['AR 2026']

        # Column layout (PPTO-2026-AR.xlsx):
        # Each month: Real$=N, RealUSD=N+1, Ppto$=N+2, PptoUSD=N+3
        # Months 1-6:  starts at cols 4,8,12,16,20,24
        # Months 7-12: starts at cols 29,33,37,41,45,49 (col 28 is spacer)
        ppto_usd_cols = [7,  11, 15, 19, 23, 27, 32, 36, 40, 44, 48, 52]
        tc_ppto_cols  = [6,  10, 14, 18, 22, 26, 31, 35, 39, 43, 47, 51]
        tot_col = 57  # Total PPTO 2026 USD column

        # Exchange rates (Ppto TC, row 4)
        for m, c in enumerate(tc_ppto_cols):
            rv = ws.cell(row=4, column=c).value
            result['rates_2026'][m] = safe_float(rv, RATE_2026_FALLBACK)

        # Ingresos ppto USD (row 6 = 4.1.0/00/00)
        for m, c in enumerate(ppto_usd_cols):
            result['ingresos'][m] = safe_float(ws.cell(row=6, column=c).value)

        # Area definitions: (total_row, area_idx, sub_rows_range)
        # Some totals have #REF! → fall back to summing sub-rows
        area_def = [
            (10, 0, range(11, 18)),   # Implementación
            (18, 1, range(19, 25)),   # I&D
            (25, 2, range(26, 42)),   # Administración
            (42, 3, range(43, 50)),   # Comercialización
            (50, 4, range(51, 55)),   # Financieros
            (55, 5, range(56, 61)),   # Impuestos
        ]

        def cell_usd(r, c):
            v = ws.cell(row=r, column=c).value
            if v is None or (isinstance(v, str) and v.startswith('#')): return None
            return safe_float(v)

        # Gastos ppto USD: sum areas, fallback to sub-rows on #REF!
        for m, c in enumerate(ppto_usd_cols):
            total_gas = 0.0
            for area_row, _, subs in area_def:
                v = cell_usd(area_row, c)
                if v is None:
                    v = sum(safe_float(ws.cell(row=sr, column=c).value) for sr in subs)
                total_gas += v
            result['gastos'][m] = total_gas

        result['resultado'] = [i - g for i, g in zip(result['ingresos'], result['gastos'])]

        # Area yearly totals for donut chart
        for area_row, area_idx, subs in area_def:
            v = cell_usd(area_row, tot_col)
            if v is None:
                v = sum(safe_float(ws.cell(row=sr, column=tot_col).value) for sr in subs)
            result['areas'][area_idx] = abs(v)

        # Detail rows for breakdown
        for row in ws.iter_rows(min_row=6, max_row=100):
            code = row[0].value
            if code and isinstance(code, str) and '/' in code.strip():
                code_clean = code.strip()
                vals = [safe_float(ws.cell(row=row[0].row, column=c).value) for c in ppto_usd_cols]
                result['det'][code_clean] = vals

    except Exception as e:
        print(f"Error parse_ppto: {e}")
    return result

def parse_ppto_mx_excel(path):
    """Parse PPTO-2026-MX.xlsx. Sheet 'MX 2026', USD cols at 5,7,9,...,27.
    Row 7 = ingresos totales, row 8 = gastos ordinarios."""
    import openpyxl
    result = {'ingresos': [0.0]*12, 'gastos': [0.0]*12}
    if not os.path.exists(path): return result
    try:
        wb = openpyxl.load_workbook(path, data_only=True)
        if 'MX 2026' not in wb.sheetnames: return result
        ws = wb['MX 2026']
        usd_cols = [5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27]
        for m, c in enumerate(usd_cols):
            result['ingresos'][m] = safe_float(ws.cell(row=7, column=c).value)
            result['gastos'][m]   = safe_float(ws.cell(row=8, column=c).value)
    except Exception as e:
        print(f"Error parse_ppto_mx: {e}")
    return result

def parse_ppto_eeuu_excel(path):
    """Parse PPTO-2026-EEUU.xlsx. Sheet 'EEUU 2026', Ppto USD cols at 8,14,20,...,74.
    Row 7 = ingresos, row 9 = gastos ordinarios."""
    import openpyxl
    result = {'ingresos': [0.0]*12, 'gastos': [0.0]*12}
    if not os.path.exists(path): return result
    try:
        wb = openpyxl.load_workbook(path, data_only=True)
        if 'EEUU 2026' not in wb.sheetnames: return result
        ws = wb['EEUU 2026']
        usd_cols = [8 + 6*m for m in range(12)]  # 8,14,20,26,...,74
        for m, c in enumerate(usd_cols):
            result['ingresos'][m] = safe_float(ws.cell(row=7, column=c).value)
            result['gastos'][m]   = safe_float(ws.cell(row=9, column=c).value)
    except Exception as e:
        print(f"Error parse_ppto_eeuu: {e}")
    return result

def clean_json(obj):
    if isinstance(obj, dict): return {str(k): clean_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)): return [clean_json(v) for v in obj]
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj): return 0.0
        return obj
    return obj

def read_ppto_from_db(country_code, year):
    """Read budget from pl_budget, returns {ingresos, gastos, det, areas} or None if no rows."""
    try:
        con = db.connect()
        rows = con.execute('''
            SELECT b.account_code, b.month, b.amount_usd,
                   s.acct_type, s.section_code
            FROM pl_budget b
            JOIN countries c ON c.id = b.country_id
            LEFT JOIN accounts a ON a.code = b.account_code AND a.country_id = c.id
            LEFT JOIN account_sections s ON s.id = a.section_id
            WHERE c.code = ? AND b.year = ?
        ''', (country_code, year)).fetchall()
        con.close()
        if not rows:
            return None
        ingresos = [0.0]*12
        gastos   = [0.0]*12
        det      = {}
        sec_tots = {}
        for r in rows:
            m   = r['month'] - 1
            amt = r['amount_usd'] or 0.0
            det.setdefault(r['account_code'], [0.0]*12)[m] = amt
            # Determine type: from DB join, or infer from code name for synthetic MX/US codes
            acct_type = r['acct_type']
            if acct_type is None:
                code_lc = (r['account_code'] or '').lower()
                acct_type = 'income' if ('ing' in code_lc or 'ingr' in code_lc) else 'expense'
            if acct_type == 'income':
                ingresos[m] += amt
            else:
                gastos[m] += amt
                sc = r['section_code'] or ''
                sec_tots[sc] = sec_tots.get(sc, 0.0) + amt
        # Map AR expense section codes to areas array [Implementación, I&D, Admin, Comercialización, Financieros, Impuestos]
        areas = [sec_tots.get(s, 0.0) for s in ['01', '02', '03', '04', '05', '07']]
        return {'ingresos': ingresos, 'gastos': gastos, 'det': det, 'areas': areas}
    except Exception as e:
        print(f"read_ppto_from_db({country_code},{year}) error: {e}")
        return None

def build_data():
    print("[Merlin] Building data...")
    # PPTO 2026 — parse Excel for exchange rates, then override budget values from DB
    ppto      = parse_ppto_excel(str(AR_DIR   / 'PPTO-2026-AR.xlsx'))
    ppto_mx   = parse_ppto_mx_excel(str(MX_DIR   / 'PPTO-2026-MX.xlsx'))
    ppto_eeuu = parse_ppto_eeuu_excel(str(EEUU_DIR / 'PPTO-2026-EEUU.xlsx'))
    r26 = ppto['rates_2026']

    # Override budget values with DB data (entered via presupuesto.html)
    _db_ar = read_ppto_from_db('AR', 2026)
    if _db_ar:
        ppto.update(_db_ar)
        print(f"[Budget] AR 2026 from DB  ing={sum(_db_ar['ingresos']):,.0f}  gas={sum(_db_ar['gastos']):,.0f}")
    _db_mx = read_ppto_from_db('MX', 2026)
    if _db_mx:
        ppto_mx.update(_db_mx)
        print(f"[Budget] MX 2026 from DB  ing={sum(_db_mx['ingresos']):,.0f}  gas={sum(_db_mx['gastos']):,.0f}")
    _db_us = read_ppto_from_db('US', 2026)
    if _db_us:
        ppto_eeuu.update(_db_us)
        print(f"[Budget] US 2026 from DB  ing={sum(_db_us['ingresos']):,.0f}  gas={sum(_db_us['gastos']):,.0f}")

    # ARG 2025 — archivos MM-2025-BP.pdf
    ing25_ars=[]; gas25_ars=[]; det25={}
    for i in range(12):
        d = extract_pdf(str(AR_DIR / f'{str(i+1).zfill(2)}-2025-BP.pdf'))
        if d:
            ing25_ars.append(d['ingresos']); gas25_ars.append(d['gastos'])
            for sec, codes in d['det'].items():
                if sec not in det25: det25[sec] = {}
                for code, info in codes.items():
                    if code not in det25[sec]: det25[sec][code] = {'name':info['name'],'vals_ars':[0.0]*12}
                    det25[sec][code]['vals_ars'][i] = info['val']
        else: ing25_ars.append(0); gas25_ars.append(0)

    # Override 2025: usar Mayores para excluir asientos "Servicios a devengar" de 4.1.1/01/01
    for i in range(12):
        _may_path = str(AR_DIR / f'{str(i+1).zfill(2)}-2025-Mayores.pdf')
        _adj = parse_mayores_account(_may_path, '4.1.1/01/01', ['devengar'])
        if _adj is not None and '00_1' in det25 and '4.1.1/01/01' in det25['00_1']:
            _old = det25['00_1']['4.1.1/01/01']['vals_ars'][i]
            if abs(_old - _adj) > 1:
                det25['00_1']['4.1.1/01/01']['vals_ars'][i] = _adj
                ing25_ars[i] = ing25_ars[i] - _old + _adj
                print(f"  [2025 M{i+1:02d}] 4.1.1/01/01: {_old:>18,.0f} -> {_adj:>18,.0f} ARS (diff {_adj-_old:+,.0f})")

    # ARG 2026 — archivos MM-2026-BP.pdf
    # Para la conversión ARS→USD usamos BNA billete vendedor real cuando está disponible
    r26_bna = [RATES_2026_ACTUAL[i] if RATES_2026_ACTUAL[i] > 0 else r26[i] for i in range(12)]
    ing26_r_ars=[]; gas26_r_ars=[]; det26={}
    for i in range(12):
        d = extract_pdf(str(AR_DIR / f'{str(i+1).zfill(2)}-2026-BP.pdf'))
        if d:
            ing26_r_ars.append(d['ingresos']); gas26_r_ars.append(d['gastos'])
            for sec, codes in d['det'].items():
                if sec not in det26: det26[sec] = {}
                for code, info in codes.items():
                    if code not in det26[sec]: det26[sec][code] = {'name':info['name'],'vals_ars':[0.0]*12}
                    det26[sec][code]['vals_ars'][i] = info['val']
        else: ing26_r_ars.append(0); gas26_r_ars.append(0)

    # Build name_en lookup from DB for AR account names from PDFs
    try:
        _ncon = db.connect()
        _nrows = _ncon.execute('SELECT name_es, COALESCE(NULLIF(name_en,""), name_es) as en FROM accounts').fetchall()
        _ncon.close()
        _name_en_map = {r['name_es']: r['en'] for r in _nrows}
    except Exception:
        _name_en_map = {}
    for _det in (det25, det26):
        for _sec in _det:
            for _code in _det[_sec]:
                _n = _det[_sec][_code]['name']
                _det[_sec][_code]['name_en'] = _name_en_map.get(_n, _n)

    # Mexico data — parsed from Balanza de Comprobación PDFs
    mx_flag  = '<img src="https://flagcdn.com/w28/mx.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">'
    mx_color = '#f59e0b'
    us_flag  = '<img src="https://flagcdn.com/w28/us.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">'
    us_color = '#ef4444'
    mx25_data = build_mx_year_data(2025)
    mx26_data = build_mx_year_data(2026)
    mx25_ing = mx25_data['ing_mxn'] if mx25_data else [0.0] * 12
    mx25_gas = mx25_data['gas_mxn'] if mx25_data else [0.0] * 12
    mx25_det = mx25_data['details'] if mx25_data else {}
    mx26_ing = mx26_data['ing_mxn'] if mx26_data else [0.0] * 12
    mx26_gas = mx26_data['gas_mxn'] if mx26_data else [0.0] * 12
    mx26_det = mx26_data['details'] if mx26_data else {}

    us25_data = build_us_year_data(2025)
    us25_ing  = us25_data['ing_usd']  if us25_data else [0.0] * 12
    us25_gas  = us25_data['gas_usd']  if us25_data else [0.0] * 12
    us25_det  = us25_data['details']  if us25_data else {}

    # Process into JSON structure
    def build_country_entry(label, flag, color, ing_r, gas_r, ing_p, gas_p, details, rates, areas=None):
        def to_usd(arr, rr): return [round(v/r) if (v and r) else 0 for v,r in zip(arr, rr)]
        ing_r_usd = to_usd(ing_r, rates); gas_r_usd = to_usd(gas_r, rates)
        # For details USD
        for sec in details:
            for code in details[sec]:
                details[sec][code]['vals'] = to_usd(details[sec][code]['vals_ars'], rates)
        
        return {
            'label': label, 'flag': flag, 'color': color,
            'ingresos': {'real_ars': ing_r, 'real': ing_r_usd, 'ppto': ing_p},
            'gastos': {'real_ars': gas_r, 'real': gas_r_usd, 'ppto': gas_p},
            'resultado': {'real': [i-g for i,g in zip(ing_r_usd, gas_r_usd)], 'ppto': [i-g for i,g in zip(ing_p, gas_p)]},
            'details': details,
            'areas': {'labels': ['Implementación','I&D','Administración','Comercialización','Financieros','Impuestos'], 'ppto': areas or [0]*6, 'real': [0]*6},
            'totals': {'ing_real': sum(ing_r_usd), 'gas_real': sum(gas_r_usd), 'res_real': sum(ing_r_usd)-sum(gas_r_usd), 'ing_ppto': sum(ing_p), 'gas_ppto': sum(gas_p), 'res_ppto': sum(ing_p)-sum(gas_p)}
        }

    data = {
        'ppto_2026': ppto.get('det', {}),
        'arg2025': build_country_entry('Argentina 2025', '<img src="https://flagcdn.com/w28/ar.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#10b981', ing25_ars, gas25_ars, [round(x/r) for x,r in zip(ing25_ars, RATES_2025)], [round(x/r) for x,r in zip(gas25_ars, RATES_2025)], det25, RATES_2025),

        'arg2026': build_country_entry('Argentina 2026', '<img src="https://flagcdn.com/w28/ar.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#6366f1', ing26_r_ars, gas26_r_ars, ppto['ingresos'], ppto['gastos'], det26, r26_bna, ppto['areas']),
        'mx2025': build_country_entry('México 2025', mx_flag, mx_color, mx25_ing, mx25_gas, [0]*12, [0]*12, mx25_det, RATES_MXN_USD_2025),
        'mx2026': build_country_entry('México 2026', mx_flag, mx_color, mx26_ing, mx26_gas, ppto_mx['ingresos'], ppto_mx['gastos'], mx26_det, RATES_MXN_USD_2026),
        'eeuu2025': build_country_entry('EEUU 2025', us_flag, us_color, us25_ing, us25_gas, [0]*12, [0]*12, us25_det, [1.0]*12),
        'eeuu2026': build_country_entry('EEUU 2026', us_flag, us_color, [0]*12, [0]*12, ppto_eeuu['ingresos'], ppto_eeuu['gastos'], {}, [1.0]*12),
        'rates':     {'2024': RATES_2024, '2025': RATES_2025, '2026': r26},
        'rates_mxn': {'2025': RATES_MXN_USD_2025, '2026': RATES_MXN_USD_2026},
        'ipc':       {'2024': IPC_2024,   '2025': IPC_2025,   '2026': IPC_2026},
        'insights': []
    }

    # --- Insight Generation ---
    def generate_insights(c_id):
        ins = []
        d = data[c_id]
        ing = d['ingresos']['real']
        gas = d['gastos']['real']
        valid_m = [i for i, v in enumerate(gas) if v > 0]
        if not valid_m: return []
        
        last_m = valid_m[-1]
        if last_m > 0:
            prev_m = last_m - 1
            mom_gas = (gas[last_m] - gas[prev_m]) / gas[prev_m] if gas[prev_m] > 0 else 0
            color = "red" if mom_gas > 0.1 else ("yellow" if mom_gas >= 0 else "green")
            trend = "incremento" if mom_gas >= 0 else "reducción"
            m_name = MONTHS_SHORT[last_m]
            ins.append({
                'text': f"Variación de Gastos MoM ({m_name}): {trend} del {abs(mom_gas)*100:.1f}%",
                'type': color,
                'detail': f"Comparado con {MONTHS_SHORT[prev_m]}"
            })

        # Calculate real areas from details if available
        if d['details']:
            real_areas = [0.0]*6
            area_to_idx = {'01':0, '02':1, '03':2, '04':3, '05':4, '07':5}
            for sec, codes in d['details'].items():
                if sec in area_to_idx:
                    idx = area_to_idx[sec]
                    for code, info in codes.items():
                        real_areas[idx] += sum(info['vals'])
            d['areas']['real_ytd'] = real_areas

        top_ing_m = valid_m[ing.index(max([ing[i] for i in valid_m]))]
        ins.append({
            'text': f"Mes de máximos ingresos: {MONTHS_LONG[top_ing_m]} ({max(ing):,.0f} USD)",
            'type': "blue"
        })
        
        return ins

    data['insights'] = {
        'arg2025': generate_insights('arg2025'),
        'arg2026': generate_insights('arg2026')
    }

    try:
        sys.path.append(str(BASE.parent))
        import generar_dash_analisis
        data['mayores_2025'] = getattr(generar_dash_analisis, 'MAYORES_2025', {})
        data['mayores_2026'] = getattr(generar_dash_analisis, 'MAYORES_2026', {})
        data['salary_details'] = getattr(generar_dash_analisis, 'SALARY_DETAILS', {})
    except Exception as e:
        print(f"Error importing generar_dash_analisis: {e}")

    return clean_json(data)

PUBLIC_PATHS = {'/login', '/auth/start', '/auth/callback', '/auth/status', '/logout',
                '/mfa/setup', '/mfa/verify', '/mfa/setup/qr'}

class Handler(SimpleHTTPRequestHandler):

    # ── Auth helpers ──────────────────────────────────────────────────────────

    def _redirect(self, location, status=302):
        self.send_response(status)
        self.send_header('Location', location)
        self.end_headers()

    def _html(self, path, status=200):
        try:
            body = (BASE / path).read_bytes()
            self.send_response(status)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except FileNotFoundError:
            self._json({'error': 'not found'}, 404)

    def _session(self):
        if DEV_MODE: return _DEV_SESSION
        con = db.connect()
        sess = auth.get_session(self.headers.get('Cookie', ''), con)
        con.close()
        return sess

    def _require_auth(self, min_role='user'):
        """Return session dict if authenticated and authorized, else respond and return None."""
        if DEV_MODE: return _DEV_SESSION
        sess = self._session()
        if not sess:
            if self.path.startswith('/api/'):
                self._json({'error': 'No autenticado'}, 401)
            else:
                self._redirect(f'/login?next={self.path}')
            return None
        if not auth.has_role(sess.get('role',''), min_role):
            self._json({'error': 'Sin permisos'}, 403)
            return None
        return sess

    # ── Auth routes ───────────────────────────────────────────────────────────

    def _handle_auth_get(self):
        p = self.path.split('?')[0]

        if p in ('/', '/merlin-eerr', '/merlin-eerr/'):
            if not DEV_MODE:
                sess = self._session()
                if not sess: self._redirect('/login'); return True
            self._html('merlin.html'); return True

        if p == '/login':
            self._html('login.html'); return True

        if p == '/auth/status':
            self._json({'configured': auth.is_configured()}); return True

        if p == '/auth/start':
            qs_next = parse_qs(urlparse(self.path).query).get('next', [''])[0]
            # Encode next destination into state: "<random>|<next>"
            state = secrets.token_urlsafe(16) + ('|' + qs_next if qs_next else '')
            url   = auth.google_auth_url(state)
            self._redirect(url); return True

        if p == '/auth/callback':
            qs     = parse_qs(urlparse(self.path).query)
            code   = qs.get('code',  [''])[0]
            error  = qs.get('error', [''])[0]
            if error or not code:
                self._redirect('/login?error=oauth'); return True
            try:
                tokens   = auth.exchange_code(code)
                guser    = auth.get_google_user(tokens['access_token'])
                email    = guser.get('email', '')
                domain   = email.split('@')[-1] if '@' in email else ''
                if domain != auth.ALLOWED_DOMAIN:
                    self._redirect('/login?error=domain'); return True
                con      = db.connect()
                user     = auth.get_or_create_user(
                    con, email, guser.get('name',''), guser.get('picture',''), guser.get('sub',''))
                con.close()
                if user is None:
                    self._redirect('/login?error=inactive'); return True
                # Extract next destination from state (encoded as "<random>|<next>")
                raw_state = qs.get('state', [''])[0]
                next_dest = raw_state.split('|', 1)[1] if '|' in raw_state else ''
                # Issue pre-auth token — MFA must be completed before full session
                preauth_token = auth.create_preauth(user)
                preauth_cookie = (f'{auth.PREAUTH_COOKIE}={preauth_token}; '
                                  f'Path=/; HttpOnly; SameSite=Lax; Max-Age=600')
                mfa_page = '/mfa/verify' if user.get('mfa_enabled') else '/mfa/setup'
                dest = (mfa_page + '?next=' + next_dest) if next_dest else mfa_page
                self.send_response(302)
                self.send_header('Location', dest)
                self.send_header('Set-Cookie', preauth_cookie)
                self.end_headers()
            except Exception as e:
                print(f'[Auth] OAuth callback error: {e}')
                self._redirect('/login?error=oauth')
            return True

        if p == '/mfa/setup':
            user = auth.get_preauth(self.headers.get('Cookie',''))
            if not user: self._redirect('/login?error=session'); return True
            self._html('mfa_setup.html'); return True

        if p == '/mfa/verify':
            user = auth.get_preauth(self.headers.get('Cookie',''))
            if not user: self._redirect('/login?error=session'); return True
            self._html('mfa_verify.html'); return True

        if p == '/mfa/setup/qr':
            user = auth.get_preauth(self.headers.get('Cookie',''))
            if not user: self._json({'error': 'session expired'}, 401); return True
            secret = auth.generate_mfa_secret()
            uri    = auth.get_totp_uri(secret, user['email'])
            self._json({'secret': secret, 'uri': uri, 'email': user['email']})
            return True

        if p == '/logout':
            cookie = self.headers.get('Cookie', '')
            token  = None
            for part in cookie.split(';'):
                pp = part.strip()
                if pp.startswith(auth.COOKIE_NAME + '='):
                    token = pp[len(auth.COOKIE_NAME)+1:]; break
            if token:
                con = db.connect(); auth.delete_session(token, con); con.close()
            self.send_response(302)
            self.send_header('Location', '/login')
            self.send_header('Set-Cookie', f'{auth.COOKIE_NAME}=; Path=/; Max-Age=0')
            self.send_header('Set-Cookie', f'{auth.PREAUTH_COOKIE}=; Path=/; Max-Age=0')
            self.end_headers()
            return True

        return False

    def _handle_users_get(self):
        p = self.path.split('?')[0]

        if p == '/api/users/me':
            sess = self._require_auth('user')
            if not sess: return True
            con   = db.connect()
            perms = auth.get_permissions(sess.get('role','user'), con)
            con.close()
            self._json({k: sess[k] for k in ('id','email','name','role','picture') if k in sess}
                       | {'permissions': perms})
            return True

        if p == '/api/users':
            sess = self._require_auth('superadmin')
            if not sess: return True
            con  = db.connect()
            rows = con.execute(
                'SELECT id,email,name,picture,role,is_active,last_login,created_at FROM users ORDER BY role DESC, email'
            ).fetchall()
            con.close()
            self._json([dict(r) for r in rows])
            return True

        if p == '/api/permissions':
            sess = self._require_auth('superadmin')
            if not sess: return True
            con  = db.connect()
            rows = con.execute(
                'SELECT role,resource,can_view,can_edit FROM role_permissions ORDER BY role,resource'
            ).fetchall()
            con.close()
            matrix = {}
            for r in rows:
                matrix.setdefault(r['role'], {})[r['resource']] = {
                    'view': bool(r['can_view']), 'edit': bool(r['can_edit'])}
            self._json(matrix)
            return True

        if p == '/api/data-status':
            sess = self._require_auth('user')
            if not sess: return True
            con = db.connect()
            row = con.execute('SELECT COUNT(*) AS n, MAX(loaded_at) AS last FROM data_loads WHERE status="success"').fetchone()
            con.close()
            self._json({'total_loads': row['n'], 'last_load': row['last']})
            return True

        if p == '/api/audit-log':
            sess = self._require_auth('superadmin')
            if not sess: return True
            qs      = parse_qs(urlparse(self.path).query)
            limit   = min(int(qs.get('limit',  ['200'])[0]), 500)
            offset  = int(qs.get('offset', ['0'])[0])
            user_f  = qs.get('user',  [''])[0]
            table_f = qs.get('table', [''])[0]
            action_f= qs.get('action',[''])[0]
            con     = db.connect()
            where, params = ['1=1'], []
            if user_f:   where.append('user_email LIKE ?'); params.append(f'%{user_f}%')
            if table_f:  where.append('table_name = ?');   params.append(table_f)
            if action_f: where.append('action LIKE ?');    params.append(f'%{action_f}%')
            rows = con.execute(
                f'SELECT * FROM audit_log WHERE {" AND ".join(where)} ORDER BY ts DESC LIMIT ? OFFSET ?',
                params + [limit, offset]
            ).fetchall()
            total = con.execute(
                f'SELECT COUNT(*) FROM audit_log WHERE {" AND ".join(where)}', params
            ).fetchone()[0]
            con.close()
            self._json({'rows': [dict(r) for r in rows], 'total': total})
            return True

        if p == '/api/security/files':
            sess = self._require_auth('superadmin')
            if not sess: return True
            con = db.connect()
            files = security.list_files(con)
            db_hash = security.compute_db_hash(con)
            con.close()
            self._json({'files': files, 'db_hash': db_hash})
            return True

        # ── Salaries ─────────────────────────────────────────────────────────
        if p == '/api/salaries/periods':
            sess = self._require_auth('user')
            if not sess: return True
            con = db.connect()
            rows = con.execute(
                'SELECT DISTINCT year, month FROM salary_details ORDER BY year DESC, month DESC'
            ).fetchall()
            con.close()
            self._json({'periods': [dict(r) for r in rows]})
            return True

        if p.startswith('/api/salaries/monthly'):
            sess = self._require_auth('user')
            if not sess: return True
            qs         = parse_qs(urlparse(self.path).query)
            year       = int(qs.get('year',       [2026])[0])
            month_from = int(qs.get('month_from', qs.get('month', [1]))[0])
            month_to   = int(qs.get('month_to',   qs.get('month', [12]))[0])
            con = db.connect()
            # Aggregate across range: sum amounts, headcount = distinct employees
            rows = con.execute(
                '''SELECT employee_name, area, country_code,
                          SUM(amount_bruto)        AS amount_bruto,
                          SUM(amount_no_rem)       AS amount_no_rem,
                          SUM(amount_sac)          AS amount_sac,
                          SUM(amount_vac)          AS amount_vac,
                          SUM(amount_total)        AS amount_total,
                          SUM(COALESCE(amount_complemento,0)) AS amount_complemento
                   FROM salary_details
                   WHERE year=? AND month>=? AND month<=? AND country_code='AR'
                   GROUP BY employee_name, area, country_code
                   ORDER BY area, amount_total DESC''',
                (year, month_from, month_to),
            ).fetchall()
            con.close()
            employees = [dict(r) for r in rows]
            area_map = {}
            for e in employees:
                a = e['area']
                if a not in area_map:
                    area_map[a] = {'area': a, 'area_name': salary_parser.AREA_NAMES.get(a, a),
                                   'headcount': 0, 'total_bruto': 0, 'total_no_rem': 0,
                                   'total_sac': 0, 'total_complemento': 0, 'total': 0}
                area_map[a]['headcount']        += 1
                area_map[a]['total_bruto']      += e['amount_bruto']
                area_map[a]['total_no_rem']     += e['amount_no_rem']
                area_map[a]['total_sac']        += e['amount_sac']
                area_map[a]['total_complemento']+= e['amount_complemento']
                area_map[a]['total']            += e['amount_total'] + e['amount_complemento']
            by_area = sorted(area_map.values(), key=lambda x: x['total'], reverse=True)
            totals  = {'bruto':        sum(a['total_bruto']        for a in by_area),
                       'no_rem':       sum(a['total_no_rem']       for a in by_area),
                       'sac':          sum(a['total_sac']          for a in by_area),
                       'complemento':  sum(a['total_complemento']  for a in by_area),
                       'total':        sum(a['total']              for a in by_area),
                       'headcount':    sum(a['headcount']          for a in by_area)}
            # Exchange rate: average ARS/USD for the period
            rate_rows = con.execute(
                "SELECT AVG(rate) FROM exchange_rates"
                " WHERE currency_from='ARS' AND year=? AND month BETWEEN ? AND ?",
                (year, month_from, month_to)
            ).fetchone()
            exchange_rate = round(rate_rows[0], 2) if rate_rows and rate_rows[0] else 1
            self._json({'year': year, 'month_from': month_from, 'month_to': month_to,
                        'by_area': by_area, 'employees': employees, 'totals': totals,
                        'exchange_rate': exchange_rate})
            return True

        if p == '/api/areas':
            if not self._require_auth('user'): return True
            qs = parse_qs(urlparse(self.path).query)
            country = qs.get('country', ['AR'])[0]
            con = db.connect()
            rows = con.execute(
                'SELECT code, name, color, parent_code, sort_order, is_direction FROM salary_areas'
                ' WHERE country_code=? ORDER BY COALESCE(parent_code,code), sort_order, code',
                (country,)
            ).fetchall()
            counts = dict(con.execute(
                "SELECT area, COUNT(DISTINCT employee_name) FROM salary_details"
                " WHERE country_code=? GROUP BY area", (country,)
            ).fetchall())
            con.close()
            areas = [{'code': r['code'], 'name': r['name'], 'color': r['color'],
                      'parent_code': r['parent_code'], 'sort_order': r['sort_order'],
                      'is_direction': bool(r['is_direction']),
                      'employee_count': counts.get(r['code'], 0)} for r in rows]
            self._json({'areas': areas})
            return True

        if p == '/api/org':
            if not self._require_auth('user'): return True
            qs      = parse_qs(urlparse(self.path).query)
            country = qs.get('country', ['AR'])[0]
            con     = db.connect()

            # Most recent year/month with data
            latest = con.execute(
                "SELECT year, month FROM salary_details WHERE country_code=?"
                " ORDER BY year DESC, month DESC LIMIT 1", (country,)
            ).fetchone()
            yr, mo = (latest['year'], latest['month']) if latest else (2026, 1)

            # Org divisions (defines directors)
            div_rows = con.execute(
                "SELECT code,name,subtitle,color_class,director_emp,director_title,sort_order"
                " FROM org_divisions WHERE country_code=? ORDER BY sort_order", (country,)
            ).fetchall()

            # Collect all director names to exclude them from area employee lists
            directors = {d['director_emp'] for d in div_rows if d['director_emp']}

            # All employees for the period
            emp_rows = con.execute(
                "SELECT sd.employee_name, sd.area,"
                " COALESCE(se.is_active,1) AS is_active"
                " FROM salary_details sd"
                " LEFT JOIN salary_employees se"
                "   ON se.employee_name=sd.employee_name AND se.country_code=sd.country_code"
                " WHERE sd.country_code=? AND sd.year=? AND sd.month=?"
                " ORDER BY sd.area, sd.employee_name",
                (country, yr, mo)
            ).fetchall()

            # Areas with division mapping
            area_rows = con.execute(
                "SELECT code, name, color, division_code FROM salary_areas"
                " WHERE country_code=? ORDER BY sort_order, code", (country,)
            ).fetchall()
            area_map = {r['code']: dict(r) for r in area_rows}

            # CEO = first employee in DIR area that is not a division director
            ceo = None
            for e in emp_rows:
                if e['area'] == 'DIR' and e['employee_name'] not in directors:
                    ceo = {'name': e['employee_name'], 'is_active': bool(e['is_active'])}
                    break

            # Build division → {area → [employees]} — exclude CEO and all directors
            excluded = directors | ({ceo['name']} if ceo else set())
            div_areas = {r['code']: {} for r in div_rows}

            for e in emp_rows:
                if e['employee_name'] in excluded: continue
                if e['area'] == 'DIR': continue  # remaining DIR members not shown separately
                area = e['area']
                a    = area_map.get(area, {})
                div  = a.get('division_code') or ''
                emp  = {'name': e['employee_name'], 'is_active': bool(e['is_active'])}
                if div and div in div_areas:
                    div_areas[div].setdefault(area, []).append(emp)

            divisions = []
            for d in div_rows:
                dc        = d['code']
                areas_out = []
                for acode, emps in div_areas[dc].items():
                    a = area_map.get(acode, {})
                    areas_out.append({
                        'code':  acode,
                        'name':  a.get('name', acode),
                        'color': a.get('color', '#64748b'),
                        'employees': emps,
                    })
                areas_out.sort(key=lambda x: x['name'])
                divisions.append({
                    'code':          dc,
                    'name':          d['name'],
                    'subtitle':      d['subtitle'],
                    'color_class':   d['color_class'],
                    'director_emp':  d['director_emp'],
                    'director_title':d['director_title'],
                    'areas':         areas_out,
                })

            con.close()
            self._json({
                'period':    {'year': yr, 'month': mo},
                'ceo':       ceo,
                'divisions': divisions,
            })
            return True

        if p == '/api/employees/list':
            if not self._require_auth('user'): return True
            con = db.connect()
            rows = con.execute(
                '''SELECT sd.employee_name, sd.area,
                          COUNT(*) AS months_count,
                          MIN(sd.year*100+sd.month) AS first_ym,
                          MAX(sd.year*100+sd.month) AS last_ym,
                          COALESCE(se.is_active, 1) AS is_active,
                          se.proveedor_complemento
                   FROM salary_details sd
                   LEFT JOIN salary_employees se
                     ON se.employee_name=sd.employee_name AND se.country_code=sd.country_code
                   WHERE sd.country_code='AR'
                   GROUP BY sd.employee_name, sd.area
                   ORDER BY sd.area, sd.employee_name'''
            ).fetchall()
            con.close()
            self._json({'employees': [dict(r) for r in rows]})
            return True

        if p.startswith('/api/salaries/history'):
            sess = self._require_auth('user')
            if not sess: return True
            con = db.connect()
            rows = con.execute(
                '''SELECT year, month, area,
                          SUM(amount_bruto) AS bruto,
                          SUM(amount_no_rem) AS no_rem,
                          SUM(amount_sac) AS sac,
                          SUM(amount_total) AS total,
                          COUNT(*) AS headcount
                   FROM salary_details WHERE country_code='AR'
                   GROUP BY year, month, area
                   ORDER BY year, month, area''',
            ).fetchall()
            con.close()
            # Build month-keyed structure
            month_map = {}
            for r in rows:
                key = (r['year'], r['month'])
                if key not in month_map:
                    month_map[key] = {'year': r['year'], 'month': r['month'], 'areas': {}}
                month_map[key]['areas'][r['area']] = {
                    'bruto': r['bruto'], 'no_rem': r['no_rem'],
                    'sac': r['sac'], 'total': r['total'], 'headcount': r['headcount'],
                }
            months = [{'year': k[0], 'month': k[1], 'areas': v['areas']}
                      for k, v in sorted(month_map.items())]
            self._json({'months': months,
                        'area_names': salary_parser.AREA_NAMES,
                        'area_colors': salary_parser.AREA_COLORS})
            return True

        return False

    def _handle_users_post(self, body):
        p = self.path

        if p == '/api/users/role':
            sess = self._require_auth('superadmin')
            if not sess: return True
            uid  = body.get('id')
            role = body.get('role', '')
            if role not in ('user', 'admin', 'superadmin'):
                self._json({'error': 'rol inválido'}, 400); return True
            con = db.connect()
            row = con.execute('SELECT email, role FROM users WHERE id=?', (uid,)).fetchone()
            old_role = row['role'] if row else None
            con.execute('UPDATE users SET role=? WHERE id=?', (role, uid))
            db.log_audit(con, sess['email'], sess['role'], 'Cambio de rol',
                         table_name='users', record_key=row['email'] if row else uid,
                         field='role', old_val=old_role, new_val=role)
            con.commit(); con.close()
            self._json({'ok': True})
            return True

        if p == '/api/users/toggle':
            sess = self._require_auth('superadmin')
            if not sess: return True
            uid    = body.get('id')
            active = 1 if body.get('active') else 0
            con = db.connect()
            row = con.execute('SELECT email, is_active FROM users WHERE id=?', (uid,)).fetchone()
            if row and row['email'] == auth.SUPERADMIN_EMAIL:
                con.close(); self._json({'error': 'No se puede desactivar al superadmin'}, 400); return True
            con.execute('UPDATE users SET is_active=? WHERE id=?', (active, uid))
            db.log_audit(con, sess['email'], sess['role'],
                         'Activar usuario' if active else 'Desactivar usuario',
                         table_name='users', record_key=row['email'] if row else uid,
                         field='is_active', old_val=row['is_active'] if row else None, new_val=active)
            con.commit(); con.close()
            self._json({'ok': True})
            return True

        if p == '/api/users/update':
            sess = self._require_auth('superadmin')
            if not sess: return True
            uid   = int(body.get('id', 0))
            email = (body.get('email', '') or '').strip().lower()
            name  = (body.get('name',  '') or '').strip()
            if not uid or not email or not name:
                self._json({'error': 'datos incompletos'}, 400); return True
            if not email.endswith('@' + auth.ALLOWED_DOMAIN):
                self._json({'error': 'dominio inválido'}, 400); return True
            con = db.connect()
            old = con.execute('SELECT email, name FROM users WHERE id=?', (uid,)).fetchone()
            if not old: con.close(); self._json({'error': 'usuario no encontrado'}, 404); return True
            if old['email'] == auth.SUPERADMIN_EMAIL and email != auth.SUPERADMIN_EMAIL:
                con.close(); self._json({'error': 'No se puede cambiar el email del superadmin'}, 400); return True
            con.execute('UPDATE users SET email=?, name=? WHERE id=?', (email, name, uid))
            db.log_audit(con, sess['email'], sess['role'], 'Editar usuario', table_name='users',
                         record_key=old['email'], field='email/name',
                         old_val=f"{old['name']} <{old['email']}>", new_val=f"{name} <{email}>")
            con.commit(); con.close()
            self._json({'ok': True})
            return True

        if p == '/api/users/add':
            sess = self._require_auth('superadmin')
            if not sess: return True
            email = (body.get('email','') or '').strip().lower()
            name  = (body.get('name','')  or '').strip()
            role  = body.get('role', 'user')
            if not email or not email.endswith('@' + auth.ALLOWED_DOMAIN):
                self._json({'error': 'Email inválido'}, 400); return True
            if role not in ('user', 'admin', 'superadmin'):
                self._json({'error': 'rol inválido'}, 400); return True
            con = db.connect()
            try:
                con.execute('INSERT INTO users(email,name,role,created_by) VALUES(?,?,?,?)',
                            (email, name, role, sess['email']))
                db.log_audit(con, sess['email'], sess['role'], 'Crear usuario',
                             table_name='users', record_key=email,
                             new_val=role, details=f'nombre={name}')
                con.commit()
                _send_welcome_email(email, name, sess.get('name') or sess['email'])
                self._json({'ok': True})
            except Exception as e:
                self._json({'error': str(e)}, 400)
            finally:
                con.close()
            return True

        if p == '/api/permissions/save':
            sess = self._require_auth('superadmin')
            if not sess: return True
            matrix = body
            valid_roles = ('user', 'admin')
            con = db.connect()
            try:
                for role, resources in matrix.items():
                    if role not in valid_roles: continue
                    for resource, perms in resources.items():
                        can_view = 1 if perms.get('view') else 0
                        can_edit = 1 if perms.get('edit') else 0
                        old = con.execute(
                            'SELECT can_view, can_edit FROM role_permissions WHERE role=? AND resource=?',
                            (role, resource)).fetchone()
                        con.execute(
                            '''INSERT INTO role_permissions(role,resource,can_view,can_edit,updated_by,updated_at)
                               VALUES(?,?,?,?,?,strftime('%Y-%m-%dT%H:%M:%S','now'))
                               ON CONFLICT(role,resource) DO UPDATE SET
                                 can_view=excluded.can_view, can_edit=excluded.can_edit,
                                 updated_by=excluded.updated_by, updated_at=excluded.updated_at''',
                            (role, resource, can_view, can_edit, sess['email'])
                        )
                        old_str = f"ver={old['can_view']},edit={old['can_edit']}" if old else 'nuevo'
                        new_str = f"ver={can_view},edit={can_edit}"
                        if old_str != new_str:
                            db.log_audit(con, sess['email'], sess['role'], 'Cambio de permiso',
                                         table_name='role_permissions',
                                         record_key=f'{role}/{resource}',
                                         old_val=old_str, new_val=new_str)
                con.commit()
                self._json({'ok': True})
            except Exception as e:
                self._json({'error': str(e)}, 400)
            finally:
                con.close()
            return True

        return False

    def _json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False, default=str).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        # ── Public static assets (images used on login/MFA pages) ─────────────
        p = self.path.split('?')[0]
        if p.lower().endswith(('.png', '.jpg', '.jpeg', '.svg', '.ico', '.webp', '.gif')):
            super().do_GET(); return
        # ── Auth gate ─────────────────────────────────────────────────────────
        # Auth routes (login, callback, logout) always handled first — no session required
        if self._handle_auth_get(): return
        # User management reads (internal role checks inside)
        if self._handle_users_get(): return
        # Everything else requires at least 'user' role
        if not self._require_auth('user'): return

        if self.path in ['/refresh', '/api/refresh']:
            try:
                d = build_data()
                with open(DATA_JSON, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=2)
                # Persist to DB (non-blocking; errors logged but don't break the response)
                try:
                    import load_db
                    con = db.connect()
                    load_db.load_exchange_rates(con)
                    load_db.load_ipc(con)
                    load_db.load_pl_actuals(con, d)
                    load_db.load_budget(con, d)
                    con.commit()
                    con.close()
                except Exception as dbe:
                    print(f'[WARN] DB sync error: {dbe}')
                self.send_response(200); self.send_header('Content-Type','application/json'); self.end_headers()
                self.wfile.write(json.dumps({'ok':True}).encode())
            except Exception as e:
                import traceback
                msg = traceback.format_exc()
                print('[ERROR] /refresh:', msg)
                body = msg.encode('utf-8')
                self.send_response(500)
                self.send_header('Content-Type','text/plain; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        elif self.path.startswith('/txns'):
            try:
                params = parse_qs(urlparse(self.path).query)
                year    = params.get('year',    ['2025'])[0]
                account = params.get('account', [''])[0]
                from_m  = int(params.get('from', ['0'])[0])
                to_m    = int(params.get('to',  ['11'])[0])
                is_salary = bool(re.match(r'4\.2\.1/\d+/01$', account.strip()))
                sueldos_path = str(AR_DIR / 'Detalle Sueldos.xlsx')
                result = {}
                for mi in range(from_m, to_m + 1):
                    mm = str(mi + 1).zfill(2)
                    if is_salary:
                        entries = parse_sueldos_detail(sueldos_path, account, year, mi)
                    else:
                        entries = parse_mayores_transactions(str(AR_DIR / f'{mm}-{year}-Mayores.pdf'), account)
                    if entries:
                        result[str(mi)] = entries
                resp = json.dumps({'ok': True, 'is_salary': is_salary, 'data': result}, ensure_ascii=False)
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Access-Control-Allow-Origin', '*')
                self.end_headers()
                self.wfile.write(resp.encode('utf-8'))
            except Exception as e:
                self.send_response(500); self.end_headers(); self.wfile.write(str(e).encode())
        elif self.path == '/api/config':
            self._json(check_ai_status())
        elif self.path == '/api/ai/warmup':
            cfg   = _load_config()
            model = cfg.get('ollama_model','')
            ourl  = cfg.get('ollama_url','http://localhost:11434').rstrip('/')
            def _warmup():
                import urllib.request as _ur
                try:
                    pl = json.dumps({'model':model,
                                     'messages':[{'role':'user','content':'di ok'}],
                                     'stream':False,'options':{'num_predict':2}}).encode()
                    req = _ur.Request(f'{ourl}/api/chat', data=pl,
                                      headers={'Content-Type':'application/json'})
                    with _ur.urlopen(req, timeout=180) as r: r.read()
                    print(f'[warmup] modelo {model} listo')
                except Exception as e:
                    print(f'[warmup] error: {e}')
            if model:
                threading.Thread(target=_warmup, daemon=True).start()
            self._json({'ok': bool(model)})
        elif self.path == '/api/ai/models':
            url = _load_config().get('ollama_url','http://localhost:11434')
            self._json(_check_ollama(url))
        elif self.path == '/api/admin/tables':
            con = db.connect()
            rows = con.execute(
                "SELECT name,type FROM sqlite_master WHERE type IN ('table','view')"
                " AND name NOT LIKE 'sqlite_%' ORDER BY type DESC,name"
            ).fetchall()
            out = []
            for r in rows:
                c = con.execute(f'SELECT COUNT(*) FROM "{r["name"]}"').fetchone()[0]
                out.append({'name':r['name'],'type':r['type'],'count':c})
            con.close(); self._json(out)
        elif self.path.startswith('/api/admin/schema'):
            p = parse_qs(urlparse(self.path).query)
            t = p.get('table',[''])[0]
            if t not in ADMIN_ALL:
                self._json({'error':'tabla no permitida'},400); return
            con = db.connect()
            cols = con.execute(f'PRAGMA table_info("{t}")').fetchall()
            con.close()
            self._json([{'cid':c['cid'],'name':c['name'],'type':c['type'],
                         'notnull':c['notnull'],'pk':c['pk']} for c in cols])
        elif self.path.startswith('/api/admin/data'):
            p   = parse_qs(urlparse(self.path).query)
            t   = p.get('table',[''])[0]
            pg  = int(p.get('page',['0'])[0])
            lim = min(int(p.get('limit',['50'])[0]),500)
            q   = p.get('q',[''])[0]
            if t not in ADMIN_ALL:
                self._json({'error':'tabla no permitida'},400); return
            con  = db.connect()
            ci   = con.execute(f'PRAGMA table_info("{t}")').fetchall()
            cols = [c['name'] for c in ci]
            wh,args = '',[]
            if q:
                conds = [f'CAST("{c}" AS TEXT) LIKE ?' for c in cols]
                wh    = 'WHERE '+' OR '.join(conds)
                args  = [f'%{q}%']*len(cols)
            tot  = con.execute(f'SELECT COUNT(*) FROM "{t}" {wh}',args).fetchone()[0]
            rows = con.execute(f'SELECT * FROM "{t}" {wh} LIMIT ? OFFSET ?',
                               args+[lim,pg*lim]).fetchall()
            con.close()
            self._json({'columns':cols,'rows':[list(r) for r in rows],
                        'total':tot,'page':pg,'limit':lim})
        elif self.path == '/merlin-eerr/eerr':
            self._html('index.html')
        elif self.path == '/merlin-eerr/presupuesto':
            self._html('presupuesto.html')
        elif self.path == '/merlin-eerr/admin':
            self._html('users.html')
        elif self.path == '/merlin-eerr/salarios':
            self._html('salary.html')
        elif self.path == '/merlin-eerr/organigrama':
            self._redirect('/merlin-eerr/salarios', 302)
        # ── Redirects from old URLs ───────────────────────────────────────────
        elif self.path in ('/presupuesto', '/dashboard/presupuesto.html'):
            self._redirect('/merlin-eerr/presupuesto', 301)
        elif self.path == '/dashboard/index.html':
            self._redirect('/merlin-eerr/eerr', 301)
        elif self.path in ('/dashboard/users.html', '/dashboard/admin.html'):
            self._redirect('/merlin-eerr/admin', 301)

        elif self.path.startswith('/api/budget_data'):
            try:
                p  = parse_qs(urlparse(self.path).query)
                country     = p.get('country', ['AR'])[0].upper()
                budget_year = int(p.get('budget_year', [2026])[0])
                real_year   = int(p.get('real_year',   [2025])[0])
                con = db.connect()
                sections_rows = con.execute('''
                    SELECT s.id, s.section_code, s.name_es, s.acct_type, s.sort_order
                    FROM account_sections s JOIN countries c ON c.id=s.country_id
                    WHERE c.code=? ORDER BY s.sort_order
                ''', (country,)).fetchall()
                accts_rows = con.execute('''
                    SELECT a.id, a.code, a.name_es, COALESCE(a.name_en, a.name_es) as name_en, a.section_id
                    FROM accounts a JOIN countries c ON c.id=a.country_id
                    WHERE c.code=? ORDER BY a.code
                ''', (country,)).fetchall()
                real_rows = con.execute('''
                    SELECT a.code, p.month, p.amount_usd
                    FROM pl_monthly p JOIN accounts a ON a.id=p.account_id
                    JOIN countries c ON c.id=a.country_id
                    WHERE c.code=? AND p.year=?
                ''', (country, real_year)).fetchall()
                budget_rows = con.execute('''
                    SELECT b.account_code, b.month, b.amount_usd
                    FROM pl_budget b JOIN countries c ON c.id=b.country_id
                    WHERE c.code=? AND b.year=?
                ''', (country, budget_year)).fetchall()
                # Exchange rates
                fallbacks = {'AR': 1500.0, 'MX': 20.0, 'US': 1.0}
                currency_map = {'AR': 'ARS', 'MX': 'MXN', 'US': None}
                currency = currency_map.get(country)
                rates_real   = [fallbacks.get(country, 1.0)] * 12
                rates_budget = [fallbacks.get(country, 1.0)] * 12
                if currency:
                    for yr, arr in [(real_year, rates_real), (budget_year, rates_budget)]:
                        fx = con.execute(
                            'SELECT month, rate FROM exchange_rates WHERE currency_from=? AND year=? ORDER BY month',
                            (currency, yr)
                        ).fetchall()
                        for r in fx:
                            if 1 <= r['month'] <= 12:
                                arr[r['month']-1] = r['rate']
                # IPC (Argentina only)
                ipc_real   = [None] * 12
                ipc_budget = [None] * 12
                if country == 'AR':
                    for yr, arr in [(real_year, ipc_real), (budget_year, ipc_budget)]:
                        ipc_rows = con.execute(
                            'SELECT month, rate_pct FROM ipc_monthly WHERE year=? ORDER BY month',
                            (yr,)
                        ).fetchall()
                        for r in ipc_rows:
                            if 1 <= r['month'] <= 12:
                                arr[r['month']-1] = r['rate_pct']
                con.close()
                real_map   = {}
                for r in real_rows:
                    real_map.setdefault(r['code'], {})[r['month']] = r['amount_usd'] or 0
                budget_map = {}
                for r in budget_rows:
                    budget_map.setdefault(r['account_code'], {})[r['month']] = r['amount_usd'] or 0
                sections = []
                for sec in sections_rows:
                    accts = []
                    for a in accts_rows:
                        if a['section_id'] != sec['id']: continue
                        accts.append({
                            'code':    a['code'],
                            'name':    a['name_es'],
                            'name_en': a['name_en'],
                            'real':    [real_map.get(a['code'], {}).get(m, 0) for m in range(1, 13)],
                            'budget':  [budget_map.get(a['code'], {}).get(m, 0) for m in range(1, 13)],
                        })
                    sections.append({'code': sec['section_code'], 'name': sec['name_es'],
                                     'type': sec['acct_type'], 'accounts': accts})
                self._json({'country': country, 'budget_year': budget_year, 'real_year': real_year,
                            'sections': sections, 'rates_real': rates_real, 'rates_budget': rates_budget,
                            'ipc_real': ipc_real, 'ipc_budget': ipc_budget})
            except Exception as e:
                import traceback; self._json({'error': str(e), 'trace': traceback.format_exc()}, 500)

        elif self.path.startswith('/api/cons_budget'):
            try:
                p           = parse_qs(urlparse(self.path).query)
                budget_year = int(p.get('budget_year', [2026])[0])
                real_year   = int(p.get('real_year',   [2025])[0])
                con = db.connect()

                # --- cons_account_map with AR section for grouping ---
                map_rows = con.execute('''
                    SELECT cam.cons_code, cam.cons_name, cam.cons_type,
                           cam.ar_code, cam.mx_code, cam.us_code, cam.sort_order,
                           cam.group_id,
                           s.section_code, s.name_es as sec_name, s.sort_order as sec_sort
                    FROM cons_account_map cam
                    LEFT JOIN accounts a ON a.code = cam.ar_code
                        AND a.country_id = (SELECT id FROM countries WHERE code='AR')
                    LEFT JOIN account_sections s ON s.id = a.section_id
                    ORDER BY CASE cam.cons_type WHEN 'income' THEN 0 ELSE 1 END,
                             s.sort_order NULLS LAST,
                             cam.cons_code NULLS LAST,
                             cam.sort_order, cam.id
                ''').fetchall()

                # --- per-country budget and real data (all in USD) ---
                bgt = {}; rel = {}  # {(country, code, month): usd}
                for ctry in ['AR', 'MX', 'US']:
                    cid = con.execute('SELECT id FROM countries WHERE code=?', (ctry,)).fetchone()[0]
                    for r in con.execute(
                            'SELECT account_code, month, amount_usd FROM pl_budget WHERE country_id=? AND year=?',
                            (cid, budget_year)).fetchall():
                        bgt[(ctry, r['account_code'], r['month'])] = r['amount_usd'] or 0
                    for r in con.execute(
                            'SELECT a.code, p.month, p.amount_usd FROM pl_monthly p '
                            'JOIN accounts a ON a.id=p.account_id '
                            'WHERE a.country_id=? AND p.year=?',
                            (cid, real_year)).fetchall():
                        rel[(ctry, r['code'], r['month'])] = r['amount_usd'] or 0
                # Load groups for ordering
                group_rows = con.execute(
                    'SELECT id, name, cons_type, sort_order FROM cons_groups ORDER BY cons_type, sort_order, id'
                ).fetchall()
                group_map = {g['id']: {'name': g['name'], 'type': g['cons_type'], 'sort': idx}
                             for idx, g in enumerate(group_rows)}

                con.close()

                def cd(ctry, code):
                    if not code: return {'b': [0]*12, 'r': [0]*12}
                    return {
                        'b': [bgt.get((ctry, code, m), 0) for m in range(1, 13)],
                        'r': [rel.get((ctry, code, m), 0) for m in range(1, 13)],
                    }

                # --- group into sections ---
                sections = {}
                for row in map_rows:
                    ctype = row['cons_type']
                    gid = row['group_id']
                    if gid and gid in group_map:
                        ginfo = group_map[gid]
                        sk    = f'grp_{gid}'
                        sname = ginfo['name']
                        ssort = ginfo['sort']
                    elif ctype == 'income':
                        sk    = row['section_code'] or 'inc_other'
                        sname = row['sec_name']     or 'Otros Ingresos'
                        ssort = row['sec_sort']      if row['sec_sort'] else 999
                    else:
                        cc    = row['cons_code']
                        base  = (cc // 100) * 100 if cc is not None else 9999
                        sk    = f'exp_{base}'
                        sname = row['sec_name']  or 'Otros Gastos'
                        ssort = row['sec_sort']   if row['sec_sort'] else base

                    if sk not in sections:
                        sections[sk] = {'name': sname, 'type': ctype, 'sort': ssort, 'accounts': []}

                    ar = cd('AR', row['ar_code']); mx = cd('MX', row['mx_code']); us = cd('US', row['us_code'])
                    tot_b = [ar['b'][i]+mx['b'][i]+us['b'][i] for i in range(12)]
                    tot_r = [ar['r'][i]+mx['r'][i]+us['r'][i] for i in range(12)]
                    sections[sk]['accounts'].append({
                        'cons_code': row['cons_code'],
                        'cons_name': row['cons_name'],
                        'ar': ar, 'mx': mx, 'us': us,
                        'tot': {'b': tot_b, 'r': tot_r},
                    })

                inc = sorted([s for s in sections.values() if s['type']=='income'],  key=lambda x: x['sort'])
                exp = sorted([s for s in sections.values() if s['type']=='expense'], key=lambda x: x['sort'])
                self._json({'budget_year': budget_year, 'real_year': real_year, 'sections': inc + exp})
            except Exception as e:
                import traceback; self._json({'error': str(e), 'trace': traceback.format_exc()}, 500)

        elif self.path.startswith('/api/budget'):
            p = parse_qs(urlparse(self.path).query)
            country = (p.get('country',['AR'])[0]).upper()
            year    = int(p.get('year',[2026])[0])
            con = db.connect()
            rows = con.execute(
                'SELECT b.account_code, b.month, b.amount_usd '
                'FROM pl_budget b JOIN countries c ON c.id=b.country_id '
                'WHERE c.code=? AND b.year=? ORDER BY b.account_code, b.month',
                (country, year)
            ).fetchall()
            con.close()
            result = {}
            for row in rows:
                code, month, amount = row['account_code'], row['month'], row['amount_usd']
                if code not in result: result[code] = [0.0]*12
                result[code][month-1] = amount
            self._json(result)
        elif self.path == '/api/cons_map':
            con = db.connect()
            rows = con.execute(
                "SELECT * FROM cons_account_map ORDER BY CASE cons_type WHEN 'income' THEN 0 ELSE 1 END, sort_order, id"
            ).fetchall()
            con.close()
            self._json([dict(r) for r in rows])

        elif self.path == '/api/cons_groups':
            con = db.connect()
            rows = con.execute(
                "SELECT * FROM cons_groups ORDER BY cons_type, sort_order, id"
            ).fetchall()
            con.close()
            self._json([dict(r) for r in rows])

        elif self.path == '/api/cons_map/accounts':
            con = db.connect()
            rows = con.execute(
                'SELECT a.code, a.name_es, c.code as country FROM accounts a '
                'JOIN countries c ON c.id = a.country_id ORDER BY c.code, a.code'
            ).fetchall()
            con.close()
            self._json([dict(r) for r in rows])

        elif self.path == '/api/cons_map/prefill':
            con = db.connect()
            inserted = _prefill_cons_map(con)
            con.close()
            self._json({'ok': True, 'inserted': inserted})

        else: super().do_GET()

    def do_POST(self):
        try:
            n    = int(self.headers.get('Content-Length',0))
            body = json.loads(self.rfile.read(n))

            # ── MFA endpoints — use pre-auth cookie, no full session yet ──
            if self.path == '/mfa/setup/confirm':
                user = auth.consume_preauth(self.headers.get('Cookie',''))
                if not user: self._json({'error': 'Sesión expirada, volvé a hacer login'}, 401); return
                secret = (body.get('secret') or '').strip()
                code   = (body.get('code')   or '').strip()
                if not auth.verify_totp(secret, code):
                    self._json({'error': 'Código incorrecto. Intentá de nuevo.'}); return
                con = db.connect()
                auth.enable_mfa(con, user['id'], secret)
                db.log_audit(con, user['email'], user.get('role',''), 'Activar MFA',
                             table_name='users', record_key=user['email'])
                # Refresh user from DB after MFA enable
                user = dict(con.execute('SELECT * FROM users WHERE id=?', (user['id'],)).fetchone())
                token, expires = auth.create_session(con, user)
                con.close()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Set-Cookie',
                    f'{auth.COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={auth.SESSION_HOURS*3600}')
                self.send_header('Set-Cookie', f'{auth.PREAUTH_COOKIE}=; Path=/; Max-Age=0')
                self.end_headers()
                self.wfile.write(json.dumps({'ok': True}).encode())
                return

            if self.path == '/mfa/verify/confirm':
                user = auth.consume_preauth(self.headers.get('Cookie',''))
                if not user: self._json({'error': 'Sesión expirada, volvé a hacer login'}, 401); return
                code = (body.get('code') or '').strip()
                con  = db.connect()
                row  = con.execute('SELECT mfa_secret FROM users WHERE id=?', (user['id'],)).fetchone()
                if not row or not auth.verify_totp(row['mfa_secret'], code):
                    con.close()
                    self._json({'error': 'Código incorrecto. Intentá de nuevo.'}); return
                token, expires = auth.create_session(con, user)
                con.close()
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Set-Cookie',
                    f'{auth.COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={auth.SESSION_HOURS*3600}')
                self.send_header('Set-Cookie', f'{auth.PREAUTH_COOKIE}=; Path=/; Max-Age=0')
                self.end_headers()
                self.wfile.write(json.dumps({'ok': True}).encode())
                return

            # ── Auth gate ─────────────────────────────────────────────────
            if not self._require_auth('user'): return

            # ── Users management (superadmin only) ────────────────────────
            if self.path in ('/api/users/role', '/api/users/toggle', '/api/users/add',
                             '/api/users/update', '/api/permissions/save'):
                self._handle_users_post(body); return

            # ── Salaries: reload from Excel ───────────────────────────────
            if self.path == '/api/salaries/load':
                if not self._require_auth('superadmin'): return
                con = db.connect()
                try:
                    n = salary_parser.load_all(con)
                    con.close()
                    self._json({'ok': True, 'records': n})
                except Exception as e:
                    con.close()
                    self._json({'error': str(e)}, 500)
                return

            # ── Areas: save (create / update) ────────────────────────────
            if self.path == '/api/areas/save':
                if not self._require_auth('admin'): return
                code         = (body.get('code', '') or '').strip().upper()
                name         = (body.get('name', '') or '').strip()
                color        = (body.get('color', '#64748b') or '#64748b').strip()
                old_code     = (body.get('old_code', '') or '').strip().upper()
                parent_code  = (body.get('parent_code', '') or '').strip().upper() or None
                sort_order   = int(body.get('sort_order', 0) or 0)
                is_direction = int(bool(body.get('is_direction', False)))
                country      = (body.get('country_code', 'AR') or 'AR').strip()
                if not code or not name:
                    self._json({'ok': False, 'error': 'Código y nombre son requeridos'}); return
                if len(code) > 8:
                    self._json({'ok': False, 'error': 'Código máximo 8 caracteres'}); return
                if parent_code == code:
                    self._json({'ok': False, 'error': 'Un área no puede ser su propio padre'}); return
                con = db.connect()
                if old_code and old_code != code:
                    con.execute("UPDATE salary_details SET area=? WHERE area=? AND country_code=?",
                                (code, old_code, country))
                    con.execute("DELETE FROM salary_areas WHERE code=? AND country_code=?",
                                (old_code, country))
                con.execute(
                    "INSERT INTO salary_areas (code, name, color, parent_code, sort_order, is_direction, country_code)"
                    " VALUES (?,?,?,?,?,?,?)"
                    " ON CONFLICT(code, country_code) DO UPDATE SET"
                    "   name=excluded.name, color=excluded.color,"
                    "   parent_code=excluded.parent_code, sort_order=excluded.sort_order,"
                    "   is_direction=excluded.is_direction",
                    (code, name, color, parent_code, sort_order, is_direction, country))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Areas: delete ─────────────────────────────────────────────
            if self.path == '/api/areas/delete':
                if not self._require_auth('admin'): return
                code    = (body.get('code', '') or '').strip().upper()
                country = (body.get('country_code', 'AR') or 'AR').strip()
                if not code:
                    self._json({'ok': False, 'error': 'Falta código'}); return
                con = db.connect()
                n = con.execute(
                    "SELECT COUNT(*) FROM salary_details WHERE area=? AND country_code=?",
                    (code, country)).fetchone()[0]
                if n > 0:
                    con.close()
                    self._json({'ok': False,
                                'error': f'El área tiene {n} registros asignados. Reasigná los empleados primero.'})
                    return
                con.execute("DELETE FROM salary_areas WHERE code=? AND country_code=?", (code, country))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Employees: update area ────────────────────────────────────
            if self.path == '/api/employees/update':
                if not self._require_auth('admin'): return
                emp      = body.get('employee_name', '').strip()
                old_area = body.get('old_area', '').strip()
                new_area = body.get('new_area', '').strip()
                from_ym  = int(body.get('from_ym', 0) or 0)
                if not emp or not new_area:
                    self._json({'ok': False, 'error': 'Faltan campos'}); return
                con = db.connect()
                if from_ym and old_area:
                    yr, mo = divmod(from_ym, 100)
                    cur = con.execute(
                        "UPDATE salary_details SET area=? WHERE employee_name=? AND area=? AND country_code='AR'"
                        " AND (year>? OR (year=? AND month>=?))",
                        (new_area, emp, old_area, yr, yr, mo))
                elif old_area:
                    cur = con.execute(
                        "UPDATE salary_details SET area=? WHERE employee_name=? AND area=? AND country_code='AR'",
                        (new_area, emp, old_area))
                else:
                    cur = con.execute(
                        "UPDATE salary_details SET area=? WHERE employee_name=? AND country_code='AR'",
                        (new_area, emp))
                n = cur.rowcount
                con.commit(); con.close()
                self._json({'ok': True, 'affected': n})
                return

            # ── Employees: delete ─────────────────────────────────────────
            if self.path == '/api/employees/delete':
                if not self._require_auth('admin'): return
                emp  = body.get('employee_name', '').strip()
                area = body.get('area', '').strip()
                if not emp:
                    self._json({'ok': False, 'error': 'Falta employee_name'}); return
                con = db.connect()
                if area:
                    con.execute(
                        "DELETE FROM salary_details WHERE employee_name=? AND area=? AND country_code='AR'",
                        (emp, area))
                else:
                    con.execute(
                        "DELETE FROM salary_details WHERE employee_name=? AND country_code='AR'", (emp,))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Employees: create new collaborator ───────────────────────
            if self.path == '/api/employees/create':
                if not self._require_auth('admin'): return
                emp     = (body.get('employee_name', '') or '').strip().upper()
                area    = (body.get('area', '') or '').strip().upper()
                year    = int(body.get('year',  2026) or 2026)
                month   = int(body.get('month', 1)    or 1)
                country = (body.get('country_code', 'AR') or 'AR').strip()
                if not emp or not area:
                    self._json({'ok': False, 'error': 'Nombre y área son requeridos'}); return
                con = db.connect()
                existing = con.execute(
                    "SELECT COUNT(*) FROM salary_details"
                    " WHERE employee_name=? AND area=? AND year=? AND month=? AND country_code=?",
                    (emp, area, year, month, country)).fetchone()[0]
                if existing:
                    con.close()
                    self._json({'ok': False, 'error': 'Ya existe un registro para ese colaborador en ese período'}); return
                con.execute(
                    "INSERT INTO salary_details"
                    " (employee_name, area, year, month,"
                    "  amount_bruto, amount_no_rem, amount_sac, amount_vac, amount_total, amount_complemento, country_code)"
                    " VALUES (?,?,?,?,0,0,0,0,0,0,?)",
                    (emp, area, year, month, country))
                proveedor = (body.get('proveedor_complemento', '') or '').strip().upper() or None
                con.execute(
                    "INSERT INTO salary_employees (employee_name, country_code, is_active, proveedor_complemento)"
                    " VALUES (?,?,1,?)"
                    " ON CONFLICT(employee_name, country_code) DO UPDATE SET"
                    "   proveedor_complemento=COALESCE(excluded.proveedor_complemento, proveedor_complemento)",
                    (emp, country, proveedor))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Employees: set active/inactive status ─────────────────────
            if self.path == '/api/employees/setstatus':
                if not self._require_auth('admin'): return
                emp       = (body.get('employee_name', '') or '').strip()
                is_active = int(bool(body.get('is_active', True)))
                country   = (body.get('country_code', 'AR') or 'AR').strip()
                if not emp:
                    self._json({'ok': False, 'error': 'Falta employee_name'}); return
                con = db.connect()
                con.execute(
                    "INSERT INTO salary_employees (employee_name, country_code, is_active)"
                    " VALUES (?,?,?)"
                    " ON CONFLICT(employee_name, country_code) DO UPDATE SET is_active=excluded.is_active",
                    (emp, country, is_active))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Employees: set proveedor complemento ──────────────────────
            if self.path == '/api/employees/setprovider':
                if not self._require_auth('admin'): return
                emp       = (body.get('employee_name', '') or '').strip()
                proveedor = (body.get('proveedor_complemento', '') or '').strip().upper() or None
                country   = (body.get('country_code', 'AR') or 'AR').strip()
                if not emp:
                    self._json({'ok': False, 'error': 'Falta employee_name'}); return
                con = db.connect()
                con.execute(
                    "INSERT INTO salary_employees (employee_name, country_code, is_active, proveedor_complemento)"
                    " VALUES (?,?,1,?)"
                    " ON CONFLICT(employee_name, country_code) DO UPDATE SET"
                    "   proveedor_complemento=excluded.proveedor_complemento",
                    (emp, country, proveedor))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Salaries: auto-sync complemento from transactions ─────────
            if self.path == '/api/salaries/synccomplementos':
                if not self._require_auth('admin'): return
                country = (body.get('country_code', 'AR') or 'AR').strip()
                con = db.connect()
                # Get all employees with a proveedor keyword
                proveedores = con.execute(
                    "SELECT employee_name, proveedor_complemento FROM salary_employees"
                    " WHERE country_code=? AND proveedor_complemento IS NOT NULL AND proveedor_complemento != ''",
                    (country,)
                ).fetchall()
                country_id = con.execute(
                    "SELECT id FROM countries WHERE code=?", (country,)
                ).fetchone()
                if not country_id:
                    con.close(); self._json({'ok': False, 'error': 'País no encontrado'}); return
                cid = country_id[0]

                updated = 0
                preview = []
                for row in proveedores:
                    emp_name = row['employee_name']
                    keyword  = row['proveedor_complemento']
                    # Find all salary_details rows for this employee
                    sd_rows = con.execute(
                        "SELECT id, area, year, month FROM salary_details"
                        " WHERE employee_name=? AND country_code=?",
                        (emp_name, country)
                    ).fetchall()
                    for sd in sd_rows:
                        # Sum matching transactions for same month
                        total = con.execute(
                            "SELECT COALESCE(SUM(amount_local),0) FROM transactions"
                            " WHERE country_id=? AND year=? AND month=?"
                            "   AND description LIKE ?",
                            (cid, sd['year'], sd['month'], f'%{keyword}%')
                        ).fetchone()[0]
                        if total > 0:
                            con.execute(
                                "UPDATE salary_details SET amount_complemento=?"
                                " WHERE id=?",
                                (total, sd['id'])
                            )
                            updated += 1
                            preview.append({
                                'employee': emp_name, 'year': sd['year'],
                                'month': sd['month'], 'amount': total
                            })
                con.commit(); con.close()
                self._json({'ok': True, 'updated': updated, 'preview': preview})
                return

            # ── Salaries: set complemento amount ─────────────────────────
            if self.path == '/api/salaries/setcomplemento':
                if not self._require_auth('admin'): return
                emp        = (body.get('employee_name', '') or '').strip()
                area       = (body.get('area', '') or '').strip()
                year       = int(body.get('year', 2026) or 2026)
                month_from = int(body.get('month_from', 1) or 1)
                month_to   = int(body.get('month_to', 12) or 12)
                amount     = float(body.get('amount', 0) or 0)
                country    = (body.get('country_code', 'AR') or 'AR').strip()
                if not emp or not area:
                    self._json({'ok': False, 'error': 'Faltan campos'}); return
                con = db.connect()
                months = con.execute(
                    "SELECT year, month FROM salary_details"
                    " WHERE employee_name=? AND area=? AND year=? AND month>=? AND month<=? AND country_code=?",
                    (emp, area, year, month_from, month_to, country)
                ).fetchall()
                if not months:
                    con.close()
                    self._json({'ok': False, 'error': 'Sin registros para ese período'}); return
                per_month = round(amount / len(months), 2) if len(months) > 1 else amount
                for m in months:
                    con.execute(
                        "UPDATE salary_details SET amount_complemento=?"
                        " WHERE employee_name=? AND area=? AND year=? AND month=? AND country_code=?",
                        (per_month, emp, area, m['year'], m['month'], country))
                con.commit(); con.close()
                self._json({'ok': True, 'months_updated': len(months), 'per_month': per_month})
                return

            # ── Security: verify file integrity ───────────────────────────
            if self.path == '/api/security/verify':
                if not self._require_auth('superadmin'): return
                con = db.connect()
                results = security.verify_all(con)
                db_hash = security.compute_db_hash(con)
                con.close()
                self._json({'results': results, 'db_hash': db_hash, 'ok': all(r['ok'] for r in results)})
                return

            # ── Presupuesto: guardar celdas en batch ──────────────────────
            if self.path == '/api/budget/batch':
                sess  = self._session()
                items = body.get('items', [])
                con   = db.connect()
                for item in items:
                    ctry  = item.get('country','').upper()
                    code  = item.get('code','')
                    year  = int(item.get('year', 2026))
                    month = int(item.get('month', 1))
                    value = float(item.get('value', 0))
                    if ctry and code:
                        # Capture old value for audit
                        cid = con.execute('SELECT id FROM countries WHERE code=?', (ctry,)).fetchone()
                        old_row = con.execute(
                            'SELECT amount_usd FROM pl_budget WHERE country_id=? AND account_code=? AND year=? AND month=?',
                            (cid[0] if cid else 0, code, year, month)).fetchone() if cid else None
                        db.upsert_budget(con, ctry, code, year, month, value,
                                         updated_by=sess['email'] if sess else None)
                        db.log_audit(con,
                                     sess['email'] if sess else 'sistema',
                                     sess['role']  if sess else '',
                                     'Editar presupuesto',
                                     table_name='pl_budget',
                                     record_key=f'{ctry}/{code}/{year}/{month:02d}',
                                     field='amount_usd',
                                     old_val=old_row['amount_usd'] if old_row else None,
                                     new_val=value)
                con.commit(); con.close()
                self._json({'ok': True, 'saved': len(items)})
                return

            # ── Guardar TC / IPC ─────────────────────────────────────────
            if self.path == '/api/rates/save':
                sess    = self._session()
                rtype   = body.get('type', 'tc')
                country = body.get('country', 'AR').upper()
                year    = int(body.get('year', 2026))
                items   = body.get('items', [])
                currency_map = {'AR': 'ARS', 'MX': 'MXN'}
                currency = currency_map.get(country, 'ARS')
                con  = db.connect()
                saved = 0
                for item in items:
                    month = int(item.get('month', 1))
                    value = item.get('value')
                    if value is None or not (1 <= month <= 12): continue
                    value = float(value)
                    if rtype == 'tc':
                        old = con.execute('SELECT rate FROM exchange_rates WHERE currency_from=? AND year=? AND month=?',
                                          (currency, year, month)).fetchone()
                        con.execute('''
                            INSERT INTO exchange_rates(currency_from,currency_to,year,month,rate,source,updated_by,updated_at)
                            VALUES(?,?,?,?,?,?,?,strftime('%Y-%m-%dT%H:%M:%S','now'))
                            ON CONFLICT(currency_from,currency_to,year,month)
                            DO UPDATE SET rate=excluded.rate, source=excluded.source,
                                          updated_by=excluded.updated_by, updated_at=excluded.updated_at
                        ''', (currency, 'USD', year, month, value, 'BNA-estimado',
                              sess['email'] if sess else None))
                        db.log_audit(con, sess['email'] if sess else 'sistema',
                                     sess['role'] if sess else '', 'Editar tipo de cambio',
                                     table_name='exchange_rates',
                                     record_key=f'{currency}/{year}/{month:02d}',
                                     field='rate',
                                     old_val=old['rate'] if old else None, new_val=value)
                    elif rtype == 'ipc':
                        old = con.execute('SELECT rate_pct FROM ipc_monthly WHERE year=? AND month=?',
                                          (year, month)).fetchone()
                        con.execute('''
                            INSERT INTO ipc_monthly(year,month,rate_pct,source,updated_by,updated_at)
                            VALUES(?,?,?,?,?,strftime('%Y-%m-%dT%H:%M:%S','now'))
                            ON CONFLICT(year,month)
                            DO UPDATE SET rate_pct=excluded.rate_pct, source=excluded.source,
                                          updated_by=excluded.updated_by, updated_at=excluded.updated_at
                        ''', (year, month, value, 'estimado', sess['email'] if sess else None))
                        db.log_audit(con, sess['email'] if sess else 'sistema',
                                     sess['role'] if sess else '', 'Editar IPC',
                                     table_name='ipc_monthly',
                                     record_key=f'{year}/{month:02d}',
                                     field='rate_pct',
                                     old_val=old['rate_pct'] if old else None, new_val=value)
                    saved += 1
                con.commit(); con.close()
                self._json({'ok': True, 'saved': saved}); return

            # ── Mapa de cuentas consolidado ───────────────────────────────
            if self.path == '/api/cons_map/save':
                item = body
                mid  = item.get('id')
                con  = db.connect()
                raw_code = item.get('cons_code')
                cons_code = int(raw_code) if raw_code not in (None, '', 'null') else None
                group_id  = item.get('group_id') or None
                fields = (
                    item.get('cons_name','').strip(),
                    item.get('cons_type','income'),
                    cons_code,
                    item.get('ar_code','').strip() or None,
                    item.get('mx_code','').strip() or None,
                    item.get('us_code','').strip() or None,
                    1 if item.get('is_interco') else 0,
                    item.get('from_entity','').strip() or None,
                    item.get('to_entity','').strip()  or None,
                    int(item.get('sort_order', 0)),
                    group_id,
                )
                if mid:
                    con.execute(
                        'UPDATE cons_account_map SET cons_name=?,cons_type=?,cons_code=?,ar_code=?,mx_code=?,'
                        'us_code=?,is_interco=?,from_entity=?,to_entity=?,sort_order=?,group_id=? WHERE id=?',
                        fields + (int(mid),)
                    )
                    new_id = int(mid)
                else:
                    cur = con.execute(
                        'INSERT INTO cons_account_map(cons_name,cons_type,cons_code,ar_code,mx_code,us_code,'
                        'is_interco,from_entity,to_entity,sort_order,group_id) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                        fields
                    )
                    new_id = cur.lastrowid
                con.commit(); con.close()
                self._json({'ok': True, 'id': new_id}); return

            if self.path == '/api/cons_map/delete':
                mid = body.get('id')
                if mid:
                    con = db.connect()
                    con.execute('DELETE FROM cons_account_map WHERE id=?', (int(mid),))
                    con.commit(); con.close()
                self._json({'ok': True}); return

            if self.path == '/api/cons_groups/save':
                sess = self._require_auth('admin')
                if not sess: return True
                gid   = body.get('id')
                name  = (body.get('name') or '').strip()
                gtype = body.get('cons_type', 'income')
                if not name:
                    self._json({'error': 'Nombre requerido'}, 400); return True
                con = db.connect()
                try:
                    if gid:
                        con.execute('UPDATE cons_groups SET name=?, cons_type=? WHERE id=?', (name, gtype, gid))
                    else:
                        max_sort = con.execute(
                            'SELECT COALESCE(MAX(sort_order),0) FROM cons_groups WHERE cons_type=?', (gtype,)
                        ).fetchone()[0]
                        con.execute(
                            'INSERT INTO cons_groups(name,cons_type,sort_order) VALUES(?,?,?)',
                            (name, gtype, max_sort + 10)
                        )
                        gid = con.execute('SELECT last_insert_rowid()').fetchone()[0]
                    con.commit()
                    self._json({'ok': True, 'id': gid})
                except Exception as e:
                    self._json({'error': str(e)}, 400)
                finally:
                    con.close()
                return True

            if self.path == '/api/cons_groups/delete':
                sess = self._require_auth('admin')
                if not sess: return True
                gid = body.get('id')
                con = db.connect()
                try:
                    con.execute('UPDATE cons_account_map SET group_id=NULL WHERE group_id=?', (gid,))
                    con.execute('DELETE FROM cons_groups WHERE id=?', (gid,))
                    con.commit()
                    self._json({'ok': True})
                except Exception as e:
                    self._json({'error': str(e)}, 400)
                finally:
                    con.close()
                return True

            if self.path == '/api/cons_groups/reorder':
                sess = self._require_auth('admin')
                if not sess: return True
                gid = body.get('id')
                direction = body.get('direction', 1)  # -1=up, 1=down
                con = db.connect()
                try:
                    cur = con.execute('SELECT id, cons_type, sort_order FROM cons_groups WHERE id=?', (gid,)).fetchone()
                    if not cur:
                        self._json({'error': 'not found'}, 404); return True
                    if direction < 0:
                        neighbor = con.execute(
                            'SELECT id, sort_order FROM cons_groups WHERE cons_type=? AND sort_order < ? ORDER BY sort_order DESC LIMIT 1',
                            (cur['cons_type'], cur['sort_order'])
                        ).fetchone()
                    else:
                        neighbor = con.execute(
                            'SELECT id, sort_order FROM cons_groups WHERE cons_type=? AND sort_order > ? ORDER BY sort_order ASC LIMIT 1',
                            (cur['cons_type'], cur['sort_order'])
                        ).fetchone()
                    if neighbor:
                        con.execute('UPDATE cons_groups SET sort_order=? WHERE id=?', (neighbor['sort_order'], cur['id']))
                        con.execute('UPDATE cons_groups SET sort_order=? WHERE id=?', (cur['sort_order'], neighbor['id']))
                        con.commit()
                    self._json({'ok': True})
                except Exception as e:
                    self._json({'error': str(e)}, 400)
                finally:
                    con.close()
                return True

            # ── Guardar config AI ─────────────────────────────────────────
            if self.path == '/api/config':
                cfg = _load_config()
                if 'ollama_model' in body:
                    cfg['ai_provider']  = 'ollama'
                    cfg['ollama_model'] = body['ollama_model']
                    cfg['ollama_url']   = body.get('ollama_url','http://localhost:11434')
                elif 'anthropic_api_key' in body:
                    key = body['anthropic_api_key'].strip()
                    if not key.startswith('sk-'):
                        self._json({'error':'API key inválida (debe comenzar con sk-)'},400); return
                    cfg['ai_provider']       = 'anthropic'
                    cfg['anthropic_api_key'] = key
                else:
                    self._json({'error':'payload inválido'},400); return
                _save_config(cfg)
                self._json({'ok':True}); return

            # ── Chat AI ───────────────────────────────────────────────────
            if self.path == '/api/chat':
                q       = body.get('question','').strip()
                country = body.get('country','AR').upper()
                year    = int(body.get('year', 2025))
                if not q: self._json({'error':'pregunta vacía'}, 400); return

                cfg      = _load_config()
                provider = cfg.get('ai_provider', 'ollama')
                context  = build_data_context(country, year)

                if provider == 'ollama':
                    model = cfg.get('ollama_model', '')
                    if not model: self._json({'answer':'__NO_CONFIG__'}); return
                    ourl = cfg.get('ollama_url','http://localhost:11434').rstrip('/')
                    import urllib.request
                    pl = json.dumps({
                        'model': model,
                        'messages': [
                            {'role':'system','content': SYSTEM_PROMPT},
                            {'role':'user',  'content': f"Datos financieros:\n\n{context}\n\n---\nPregunta: {q}"}
                        ],
                        'stream': True,
                        'options': {'temperature':0.2,'num_predict':1200,'num_ctx':4096}
                    }).encode('utf-8')
                    req = urllib.request.Request(f'{ourl}/api/chat', data=pl,
                                                 headers={'Content-Type':'application/json'})
                    self.send_response(200)
                    self.send_header('Content-Type','text/event-stream; charset=utf-8')
                    self.send_header('Cache-Control','no-cache')
                    self.end_headers()
                    try:
                        with urllib.request.urlopen(req, timeout=300) as resp:
                            for raw in resp:
                                raw = raw.strip()
                                if not raw: continue
                                try:
                                    d   = json.loads(raw)
                                    tok = d.get('message',{}).get('content','')
                                    if tok:
                                        self.wfile.write(
                                            ('data: '+json.dumps({'token':tok},ensure_ascii=False)+'\n\n').encode('utf-8')
                                        )
                                        self.wfile.flush()
                                    if d.get('done'):
                                        self.wfile.write(b'data: {"done":true}\n\n')
                                        self.wfile.flush(); break
                                except Exception: continue
                    except Exception as e:
                        try:
                            self.wfile.write(('data: '+json.dumps({'error':str(e)})+'\n\n').encode('utf-8'))
                            self.wfile.flush()
                        except Exception: pass
                    return

                else:  # anthropic
                    self._json({'answer': call_llm_chat(q, context)}); return

            # ── ABM de tablas ─────────────────────────────────────────────
            tbl  = body.get('table','')
            if tbl not in ADMIN_WRITE:
                self._json({'error':'tabla no permitida'},400); return
            sess  = self._session()
            con   = db.connect()
            valid = {c['name'] for c in con.execute(f'PRAGMA table_info("{tbl}")').fetchall()}
            if self.path == '/api/admin/insert':
                data = {k:v for k,v in body.get('data',{}).items() if k in valid}
                cs = ','.join(f'"{c}"' for c in data)
                vs = ','.join('?'*len(data))
                con.execute(f'INSERT INTO "{tbl}" ({cs}) VALUES ({vs})',list(data.values()))
                db.log_audit(con, sess['email'], sess['role'], 'Admin INSERT',
                             table_name=tbl, details=str(data))
                con.commit(); con.close(); self._json({'ok':True})
            elif self.path == '/api/admin/update':
                pk,pv = body.get('pk_col','id'),body.get('pk_val')
                if pk not in valid:
                    self._json({'error':'PK inválida'},400); con.close(); return
                data = {k:v for k,v in body.get('data',{}).items() if k in valid and k!=pk}
                ss   = ','.join(f'"{c}"=?' for c in data)
                con.execute(f'UPDATE "{tbl}" SET {ss} WHERE "{pk}"=?',list(data.values())+[pv])
                db.log_audit(con, sess['email'], sess['role'], 'Admin UPDATE',
                             table_name=tbl, record_key=f'{pk}={pv}', details=str(data))
                con.commit(); con.close(); self._json({'ok':True})
            elif self.path == '/api/admin/delete':
                pk,pv = body.get('pk_col','id'),body.get('pk_val')
                if pk not in valid:
                    self._json({'error':'PK inválida'},400); con.close(); return
                con.execute(f'DELETE FROM "{tbl}" WHERE "{pk}"=?',(pv,))
                db.log_audit(con, sess['email'], sess['role'], 'Admin DELETE',
                             table_name=tbl, record_key=f'{pk}={pv}')
                con.commit(); con.close(); self._json({'ok':True})
            else:
                con.close(); self._json({'error':'endpoint no encontrado'},404)
        except Exception as e:
            import traceback
            self._json({'error':str(e),'trace':traceback.format_exc()},500)

if __name__ == '__main__':
    # ── DB init ───────────────────────────────────────────────────────────────
    db.init_db()

    d = build_data()
    with open(DATA_JSON, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=2)

    _con = db.connect()
    auth.warmup(_con)
    # Auto-load salary data if table is empty or missing area data
    sal_check = _con.execute(
        "SELECT COUNT(*) FROM salary_details WHERE area IS NOT NULL AND area != ''"
    ).fetchone()[0]
    if sal_check == 0:
        salary_parser.load_all(_con)
    _con.close()

    # ── TLS setup ─────────────────────────────────────────────────────────────
    cert_path, key_path = crypto.ensure_tls_cert()

    # Try to install cert into Windows trust store (silently, needs admin once)
    if not crypto.install_cert_windows():
        print('[TLS] Para evitar advertencias del browser, ejecutá UNA VEZ como administrador:')
        print(f'      certutil -addstore -f "Root" "{cert_path}"')

    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(certfile=str(cert_path), keyfile=str(key_path))

    # ── Harden file permissions on datos/ ────────────────────────────────────
    crypto.harden_data_dir(BASE.parent / 'datos')

    # ── HTTP server + SSL wrap ────────────────────────────────────────────────
    server_dir = str(BASE.parent)
    server = HTTPServer(('127.0.0.1', 8765),
                        lambda *a, **kw: Handler(*a, directory=server_dir, **kw))
    server.socket = ctx.wrap_socket(server.socket, server_side=True)

    fp = crypto.cert_fingerprint()
    sep = '-' * 58
    print()
    print(sep)
    print('  Merlin DQ -- HTTPS activo')
    print(sep)
    print(f'  URL:         https://127.0.0.1:8765/merlin-eerr')
    print(f'  Cert SHA256: {fp[:29]}')
    print(f'               {fp[30:]}')
    print(sep)
    print()

    threading.Timer(1.5, lambda: webbrowser.open('https://127.0.0.1:8765/merlin-eerr')).start()
    server.serve_forever()
