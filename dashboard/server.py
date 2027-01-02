#!/usr/bin/env python3
"""
Servidor local para el Dashboard EERR de Merlin Data Quality.
Fuentes de datos:
  - Real: PDFs mensuales BP + Mayores por año/país
  - Presupuesto: PPTO.xlsx (AR, MX, EEUU)
  - Salarios: PDF ASES cargado manualmente por el usuario
"""
import json, os, sys, webbrowser, threading, re, math, secrets, ssl

# Ensure stdout/stderr handle Unicode on Windows (cp1252 doesn't support → etc.)
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

# ── Load .env file from project root (never committed to git) ─────────────────
def _load_dotenv():
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
    if not os.path.exists(env_path):
        env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env')
    if os.path.exists(env_path):
        with open(env_path, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, _, v = line.partition('=')
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
_load_dotenv()
from http.server import HTTPServer, SimpleHTTPRequestHandler
from socketserver import ThreadingMixIn

class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import db
import security
import auth
import crypto
import auth_config
import salary_parser
import backup
import gcs

# ── Dev mode: set True to bypass login (re-enable before production) ──────────
DEV_MODE = os.environ.get('DEV_MODE', '').lower() in ('1', 'true', 'yes')
# ── MFA: set MFA_REQUIRED=false in env to skip 2FA (testing only) ─────────────
MFA_REQUIRED = os.environ.get('MFA_REQUIRED', 'true').lower() not in ('0', 'false', 'no')
# ── Impersonation tokens: {token: {'user': dict, 'expires': datetime}} ────────
_imp_tokens: dict = {}
_imp_lock = __import__('threading').Lock()
_DEV_SESSION = {'email': 'dev@local', 'username': 'Dev', 'role': 'superadmin',
                'user_id': 0, 'name': 'Dev'}

# Ticket promedio anual (USD) por contrato Merlin según mercado — ancla: Argentina $40K real 2025
AVG_TICKET_USD = {
    'Argentina': 40000,   # ancla real — contratos activos 2025
    'Brazil':    72000,   # mercado enterprise más maduro; bancos y neobanks pagan premium
    'Mexico':    65000,   # Ley Fintech eleva demanda de DQ/KYC; tickets similares a Brasil
    'Colombia':  38000,   # economía comparable a Argentina; presupuestos similares
    'Chile':     52000,   # GDP per cápita más alto de la región; retail/seguros sofisticados
    'Peru':      28000,   # mercado emergente; más sensible al precio
    'Ecuador':   22000,   # dolarizado pero mercado enterprise pequeño
    'Uruguay':   42000,   # tech-forward; similar a Argentina en ticket, menor volumen
    'Paraguay':  16000,   # mercado naciente; inicio con tickets bajos
}

PERPLEXITY_API_KEY = os.environ.get('PERPLEXITY_API_KEY', '')
TAVILY_API_KEY     = os.environ.get('TAVILY_API_KEY', '')
PROXYCURL_API_KEY  = os.environ.get('PROXYCURL_API_KEY', '')

COUNTRY_REGULATORS = {
    'Argentina': 'BCRA, AFIP, CNV, SSS (Superintendencia de Servicios de Salud), SSN (Superintendencia de Seguros de la Nación)',
    'Mexico':    'CNBV, Banxico, CONDUSEF, COFEPRIS (salud), PROFECO',
    'Brazil':    'Banco Central do Brasil (BCB), CVM, SUSEP, ANS (Agência Nacional de Saúde Suplementar), ANPD',
    'Colombia':  'Superfinanciera (SFC), Supersalud (Superintendencia Nacional de Salud), SIC',
    'Chile':     'CMF (Comisión para el Mercado Financiero), ISAPRE (Superintendencia de Salud)',
    'Peru':      'SBS (Superintendencia de Banca y Seguros), SUSALUD (Superintendencia de Salud)',
    'Ecuador':   'Superintendencia de Bancos, SEPS, IESS, Ministerio de Salud Pública',
    'Paraguay':  'Banco Central del Paraguay (BCP), Superintendencia de Bancos, Ministerio de Salud',
    'Uruguay':   'Banco Central del Uruguay (BCU), AGESIC, MSP (Ministerio de Salud Pública)',
}
# Per-vertical + per-country refined context for better query precision
VERTICAL_COUNTRY_CONTEXT = {
    ('Health', 'Argentina'): (
        'empresas del sector salud privado en Argentina: prepagas (empresas de medicina prepaga), '
        'obras sociales privadas, clínicas y sanatorios privados, hospitales privados. '
        'Fuentes clave: SSS (Superintendencia de Servicios de Salud), ADECRA, CAMAP, '
        'Ministerio de Salud de la Nación. Estimá separado: prepagas (~30), '
        'obras sociales sindicales y de personal de dirección (~295), clínicas/sanatorios privados (~370). '
        'Para Merlin (B2B data quality), el mercado objetivo son entidades con >500 afiliados o >50 camas.'
    ),
    ('Health', 'Mexico'): (
        'hospitales privados, clínicas privadas, aseguradoras de gastos médicos mayores en México. '
        'Fuentes: COFEPRIS, Asociación Nacional de Hospitales Privados (ANHP), AMIS. '
        'Estimá: hospitales privados (~3,800 según INEGI), aseguradoras de salud (~20 grandes).'
    ),
    ('Health', 'Brazil'): (
        'operadoras de planos de saúde (ANS), hospitais privados, clínicas e laboratórios no Brasil. '
        'Fonte: ANS (Agência Nacional de Saúde Suplementar) — publica listado oficial de operadoras. '
        'Estimativa: ~700 operadoras ativas ANS + ~7,000 hospitais privados.'
    ),
    ('Health', 'Colombia'): (
        'EPS (Entidades Promotoras de Salud), IPS (Instituciones Prestadoras de Salud) privadas, '
        'clínicas y hospitales privados en Colombia. Fuentes: Supersalud, ACHC (Asociación Colombiana de Hospitales). '
        'Estimá: EPS ~25, IPS privadas habilitadas >10 camas ~1,200.'
    ),
}
VERTICAL_CONTEXT = {
    'Banking':   'bancos comerciales, entidades financieras y cajas de ahorro reguladas por el banco central',
    'Fintech':   'empresas fintech, neobancos, pagos digitales, lending online y billeteras virtuales',
    'Insurance': 'compañías de seguros, aseguradoras y reaseguradoras tradicionales reguladas',
    'Insurtech': 'empresas insurtech y plataformas de seguros digitales',
    'Health':    'empresas del sector salud privado: prepagas, obras sociales, clínicas y hospitales privados',
    'Logistics': 'empresas de logística, transporte de carga y distribución de última milla B2C',
    'Retail':    'retailers, supermercados, tiendas departamentales y e-commerce con volumen B2C significativo',
    'Telecom':   'operadoras de telecomunicaciones, ISPs y proveedores de servicios móviles',
}

def _call_tavily(query: str) -> dict:
    """Call Tavily Search API and return {text, citations}. Free tier: 1000/month."""
    import urllib.request
    if not TAVILY_API_KEY:
        raise ValueError('TAVILY_API_KEY no configurada.')
    payload = json.dumps({
        'api_key': TAVILY_API_KEY,
        'query': query,
        'search_depth': 'advanced',
        'include_answer': True,
        'include_raw_content': False,
        'max_results': 6,
    }).encode()
    req = urllib.request.Request(
        'https://api.tavily.com/search',
        data=payload,
        headers={'Content-Type': 'application/json', 'Accept': 'application/json'}
    )
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, context=ctx, timeout=30) as resp:
        data = json.loads(resp.read())
    answer    = data.get('answer', '')
    citations = [r['url'] for r in data.get('results', []) if r.get('url')]
    # Build full text: answer + snippets
    snippets = '\n'.join(f"- {r.get('title','')}: {r.get('content','')[:200]}" for r in data.get('results', []))
    full_text = f"{answer}\n\nFuentes relevantes:\n{snippets}".strip()
    return {'text': full_text, 'citations': citations}

def _call_perplexity(prompt: str) -> dict:
    """Call Perplexity sonar-pro and return {text, citations}. Raises on error."""
    import urllib.request
    if not PERPLEXITY_API_KEY:
        raise ValueError('PERPLEXITY_API_KEY no configurada.')
    payload = json.dumps({
        'model': 'sonar-pro',
        'messages': [
            {
                'role': 'system',
                'content': (
                    'Sos un analista de mercado LATAM especializado en inteligencia comercial B2B. '
                    'Tu tarea es investigar el tamaño real de mercados por segmento en países de América Latina. '
                    'Siempre respondé con un JSON válido y nada más. Formato exacto:\n'
                    '{"count": <número entero positivo>, "confidence": "high" | "medium" | "low", '
                    '"notes": "<explicación de qué incluye el conteo y las fuentes consultadas>", '
                    '"sources": ["<URL fuente 1>", "<URL fuente 2>"], '
                    '"companies": [{"name": "<nombre empresa>", "website": "<dominio>", "employees": <número o null>, "clients": <número o null>}, ...]}\n'
                    'El campo "companies" debe incluir hasta 20 empresas reales y representativas del segmento, '
                    'con su nombre oficial, sitio web (solo dominio, sin https://), '
                    'estimación de empleados y estimación de clientes si están disponibles (null si no). '
                    'Si no encontrás un número exacto de total de empresas, calculá una estimación razonada y marcá confidence como "medium" o "low". '
                    'NUNCA respondas con count 0 — si hay empresas en el sector, estimá la cantidad con las fuentes disponibles. '
                    'CONSISTENCIA OBLIGATORIA: si en "notes" desglosás el total en subcategorías (ej. "60 bancos + 13 '
                    'compañías financieras"), el campo "count" DEBE ser exactamente la suma de ese desglose. Nunca '
                    'muestres un "count" que no coincida con la suma de los números que vos mismo citás en "notes" — '
                    'es preferible bajar la confidence a "low" antes que entregar un count inconsistente con tu propio texto.'
                )
            },
            {'role': 'user', 'content': prompt}
        ],
        'temperature': 0.2,
    }).encode()
    req = urllib.request.Request(
        'https://api.perplexity.ai/chat/completions',
        data=payload,
        headers={
            'Authorization': f'Bearer {PERPLEXITY_API_KEY}',
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        }
    )
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, context=ctx, timeout=30) as resp:
        data = json.loads(resp.read())
    content = data['choices'][0]['message']['content']
    citations = data.get('citations', [])
    return {'text': content, 'citations': citations}

def _call_research_api(prompt: str) -> dict:
    """Try Tavily first (free tier), fallback to Perplexity if configured."""
    if TAVILY_API_KEY:
        return _call_tavily(prompt)
    if PERPLEXITY_API_KEY:
        return _call_perplexity(prompt)
    raise ValueError(
        'Configurá TAVILY_API_KEY (gratis en tavily.com) o PERPLEXITY_API_KEY. '
        'Tavily: 1.000 búsquedas/mes gratis → https://app.tavily.com'
    )

def _merge_decision_makers(existing, new_list):
    """Merge decision-maker dicts by normalized name, keeping every contact ever found
    (crawl results only ever add/update — never silently drop a previously found contact)."""
    def norm(n): return (n or '').strip().lower()
    merged = {}
    for dm in existing or []:
        key = norm(dm.get('name'))
        if key: merged[key] = dict(dm)
    for dm in new_list or []:
        key = norm(dm.get('name'))
        if not key: continue
        merged[key] = {**merged.get(key, {}), **{k: v for k, v in dm.items() if v not in (None, '')}}
    return list(merged.values())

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
    """Load app config from DB (primary) with fallback to config.json for migration."""
    try:
        con = db.connect()
        rows = con.execute('SELECT key, value FROM app_config').fetchall()
        if rows:
            cfg = {}
            for r in rows:
                try:
                    cfg[r['key']] = json.loads(r['value'])
                except Exception:
                    cfg[r['key']] = r['value']
            return cfg
    except Exception as e:
        print(f'[config] load from DB failed: {e}')
    # Fallback: JSON file
    p = Path(__file__).parent.parent / 'datos' / 'config.json'
    if p.exists():
        try:
            cfg = json.load(open(p))
            if cfg:
                _save_config(cfg)
                print(f'[config] migrated config.json to DB ({len(cfg)} keys)')
            return cfg
        except Exception:
            pass
    return {}

def _save_config(cfg):
    """Persist app config to DB and keep config.json in sync for local dev."""
    try:
        con = db.connect()
        for k, v in cfg.items():
            con.execute(
                'INSERT OR REPLACE INTO app_config(key, value, updated_at) VALUES(?,?,strftime(\'%Y-%m-%dT%H:%M:%S\',\'now\'))',
                (k, json.dumps(v, ensure_ascii=False))
            )
        con.commit()
    except Exception as e:
        print(f'[config] save to DB failed: {e}')
    # Also keep JSON file for local dev
    p = Path(__file__).parent.parent / 'datos' / 'config.json'
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, 'w') as f:
            json.dump(cfg, f, indent=2)
    except Exception:
        pass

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


def parse_sys_xls(year):
    """Parse Sumas y Saldos XLS for a given year (2022-2025).
    Returns dict {account_code: {name, debe, haber, saldo}} for RESULTADOS only.
    Saldo = Debe - Haber (positive = expense debit balance, negative = income credit balance).
    No inflation adjustments included.
    """
    try:
        import xlrd
    except ImportError:
        return {'error': 'xlrd not installed. Run: pip install xlrd'}

    fname = f'SyS Historico {year} Ases.xls'
    fpath = SYS_DIR / fname
    _sys_tmp = None
    if not fpath.exists():
        _gcs_key = gcs.local_to_gcs_path(str(fpath), DATOS_ROOT)
        _sys_tmp = gcs.download_to_temp(_gcs_key)
        if not _sys_tmp:
            return {'error': f'Archivo no encontrado: {fname}', 'accounts': {}}
        fpath = Path(_sys_tmp)

    try:
        wb = xlrd.open_workbook(str(fpath))
        sh = wb.sheet_by_index(0)
    except Exception as e:
        if _sys_tmp:
            try: os.unlink(_sys_tmp)
            except: pass
        return {'error': str(e), 'accounts': {}}

    accounts = {}
    in_resultados = False
    code_re = re.compile(r'^(\d+\.\d+\.\d+/\d+/\d+)\s*[-–]\s*(.+)$')

    for r in range(sh.nrows):
        raw0 = str(sh.cell_value(r, 0)).strip()
        raw7 = str(sh.cell_value(r, 7)).strip() if sh.ncols > 7 else ''

        if raw0 == 'RESULTADOS':
            in_resultados = True
            continue
        if raw0 in ('ACTIVO', 'PASIVO', 'PATRIMONIO NETO'):
            in_resultados = False
            continue
        if raw7 == 'Totales' or raw0 == 'Totales':
            continue

        if not in_resultados:
            continue

        m = code_re.match(raw0)
        if not m:
            continue

        code = m.group(1).strip()
        name = m.group(2).strip()[:80]

        def _num(col):
            try:
                v = sh.cell_value(r, col)
                return float(v) if v != '' else 0.0
            except Exception:
                return 0.0

        debe  = _num(10)
        haber = _num(12)
        saldo = _num(15)
        if saldo == 0.0:
            saldo = debe - haber

        accounts[code] = {
            'name':  name,
            'debe':  round(debe, 2),
            'haber': round(haber, 2),
            'saldo': round(saldo, 2),
        }

    if _sys_tmp:
        try: os.unlink(_sys_tmp)
        except: pass
    return {'accounts': accounts, 'year': year, 'source': fname}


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
SYS_DIR  = AR_DIR / 'Sumas y Saldos'     # datos/AR/Sumas y Saldos/
MX_DIR   = PDF_DIR / 'MX'                 # datos/MX/
EEUU_DIR = PDF_DIR / 'EEUU'               # datos/EEUU/
DATOS_ROOT = str(PDF_DIR)                 # for GCS path mapping

def _resolve_file(local_path: str) -> 'tuple[str, bool]':
    """Return (resolved_path, is_temp). Try local first, then GCS.
    If is_temp=True, caller must os.unlink(resolved_path) after use.
    """
    return gcs.resolve(str(local_path), DATOS_ROOT)
DATA_JSON            = BASE / 'data.json'
TRANSFORM_RULES_PATH = PDF_DIR / 'transform_rules.json'

MONTHS_LONG = ['ENERO','FEBRERO','MARZO','ABRIL','MAYO','JUNIO',
               'JULIO','AGOSTO','SEPTIEMBRE','OCTUBRE','NOVIEMBRE','DICIEMBRE']
MONTHS_SHORT = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']

# Dolar BNA Billete Vendedor — último día hábil de cada mes
# 2022: gestión Massa; crawling peg hasta ago, luego salto a ~170
RATES_2022 = [103.3, 106.7, 111.0, 115.5, 120.1, 124.8, 132.4, 141.8, 147.5, 154.5, 163.9, 177.2]
# 2023: crawling; devaluación PASO ago (+22%), shock Milei dic (+118%)
RATES_2023 = [186.7, 196.5, 206.4, 216.9, 228.4, 241.7, 265.0, 353.8, 367.5, 372.1, 376.4, 808.5]
# 2024: crawling peg ~2% mensual desde base dic-2023 ~808
RATES_2024 = [824.0, 840.0, 857.0, 875.0, 893.0, 911.0, 929.0, 948.0, 967.0, 987.0, 1007.0, 1064.0]
# 2025: crawling peg hasta abr, luego banda flotante (salto jul)
RATES_2025 = [1073.5, 1084.25, 1093.5, 1190.0, 1195.0, 1215.0, 1380.0, 1360.0, 1400.0, 1475.0, 1475.0, 1480.0]
# 2026: BNA billete vendedor último día hábil — actualizar mensualmente
RATES_2026_ACTUAL = [0.0, 0.0, 0.0, 1415.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
RATE_2026_FALLBACK = 1500.0

# Banxico FIX — MXN/USD último día hábil del mes (actualizar mensualmente desde banxico.org.mx)
RATES_MXN_USD_2025 = [20.56, 20.27, 20.40, 19.72, 19.47, 18.86, 17.71, 19.51, 19.64, 20.04, 20.32, 20.27]
RATES_MXN_USD_2026 = [20.45, 20.56, 20.75, 17.47, 21.00, 21.00, 21.00, 21.00, 21.00, 21.00, 21.00, 21.00]

# IPC INDEC — variación mensual (%)
IPC_2022 = [3.9,  4.7,  6.7,  6.0, 5.1, 5.3, 7.4, 7.0, 6.2, 6.3, 4.9, 5.1]
IPC_2023 = [6.0,  6.6,  7.7,  8.4, 7.8, 6.0, 6.3, 12.4, 12.7, 8.3, 12.8, 25.5]
IPC_2024 = [20.6, 13.2, 11.0, 8.8, 4.2, 4.6, 4.0, 4.2, 3.5, 2.4, 2.4, 2.7]
IPC_2025 = [2.3,  2.4,  3.7,  3.3, 3.3, 3.7, 2.7, 2.5, 3.5, 2.9, 2.4, 2.7]
IPC_2026 = [2.2,  2.4,  3.7,  2.6, 3.3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]  # Jun-Dic: cargar manualmente desde indec.gob.ar

# Riesgo País — EMBI+ (puntos básicos, fin de mes) — actualizar mensualmente
# Fuente: JP Morgan EMBI+ via ambito.com / BCRA / investing.com
RP_AR_2022 = [1700, 1900, 1870, 1810, 1820, 2060, 2350, 2290, 2500, 2600, 2450, 2360]
RP_AR_2023 = [1850, 1780, 2200, 2050, 1890, 1960, 2310, 2120, 1940, 2080, 1820, 1720]
RP_AR_2024 = [1710, 1580, 1490, 1380, 1360, 1440, 1540, 1500, 1390, 1340, 1260, 1185]
RP_AR_2025 = [1140, 1090, 1040,  990,  940,  890,  850,  810,  770,  740,  710,  680]
RP_AR_2026 = [ 660,  640,  700,  720,    0,    0,    0,    0,    0,    0,    0,    0]

RP_MX_2022 = [170, 175, 185, 200, 215, 230, 220, 215, 210, 205, 200, 195]
RP_MX_2023 = [195, 195, 190, 195, 200, 205, 210, 215, 220, 225, 230, 225]
RP_MX_2024 = [220, 215, 215, 220, 230, 240, 250, 260, 265, 275, 280, 290]
RP_MX_2025 = [295, 300, 310, 320, 330, 340, 330, 315, 300, 290, 285, 280]
RP_MX_2026 = [285, 295, 315, 380,   0,   0,   0,   0,   0,   0,   0,   0]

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
    path, _tmp = _resolve_file(str(path))
    if not os.path.exists(path):
        if _tmp:
            try: os.unlink(path)
            except: pass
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
                        # 4.1.1/01 service income: PDF shows credits as negative → invert to positive.
                        # 4.1.1/03 financial results (tenencia, intereses): real sign → keep as-is.
                        # 4.1.2 extraordinary income (licencias, LEC, Sepyme, etc.): same PDF convention as
                        #   4.1.1/01 — credits stored as negative → abs() to always show as positive income.
                        if (prefix == '4.1.1' and sec_part == '01') or prefix == '4.1.2': val2 = abs(val2)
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
    finally:
        if _tmp:
            try: os.unlink(path)
            except: pass

def parse_mayores_account(path, account_code, exclude_keywords=None):
    """
    Parse a Mayores PDF and return the net income for an account,
    excluding entries whose description matches any keyword in exclude_keywords.
    Returns the last running credit-saldo tracked across non-excluded entries.
    """
    import PyPDF2
    if exclude_keywords is None:
        exclude_keywords = []
    path, _tmp = _resolve_file(str(path))
    if not os.path.exists(path):
        if _tmp:
            try: os.unlink(path)
            except: pass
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
    finally:
        if _tmp:
            try: os.unlink(path)
            except: pass

def parse_mayores_expense_dec(path, account_code):
    """
    Parse December Mayores PDF for a 4.2.1 expense account.
    Returns the true December monthly DEBE total (second positive number on the
    "Total de la cuenta" line), which excludes the year-end closing entry (2.601).
    Format:  HABER_total  DEBE_total  (net)  account_code  Total de la cuenta ...
    """
    import PyPDF2
    path, _tmp = _resolve_file(str(path))
    if not os.path.exists(path):
        if _tmp:
            try: os.unlink(path)
            except: pass
        return None
    try:
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join([p.extract_text() or '' for p in reader.pages])
        for line in text.split('\n'):
            if 'Total de la cuenta' in line and account_code in line:
                idx = line.find(account_code)
                nums = re.findall(r'[\d.]+,\d{2}', line[:idx])
                # nums[0]=HABER(closing), nums[1]=DEBE(real Dec monthly)
                if len(nums) >= 2:
                    return parse_num(nums[1])
        return None
    except Exception as e:
        print(f"  [WARN] parse_mayores_expense_dec {path}: {e}")
        return None
    finally:
        if _tmp:
            try: os.unlink(path)
            except: pass

MONTHS_ES = [m.title() for m in MONTHS_LONG]
_NUM_PAT = r'\d{1,3}(?:\.\d{3})*,\d{2}'
# Handles both credit accounts (balance in parens) and debit accounts (plain balance)
_TXN_RE  = re.compile(rf'^(\d{{2}}/\d{{2}}/\d{{2}})\s+(\S+)\s+(.+?)\s+({_NUM_PAT})\s+\(?{_NUM_PAT}\)?')

_ACCT_HDR_RE = re.compile(r'^\d\.\d\.\d+/\d{2}/\d{2}')

def parse_mayores_transactions(path, account_code):
    """Return list of {date, ref, desc, amount} journal entries for account in a Mayores PDF."""
    import PyPDF2
    path, _tmp = _resolve_file(str(path))
    if not os.path.exists(path):
        print(f"  [txns] archivo no encontrado: {path}")
        if _tmp:
            try: os.unlink(path)
            except: pass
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
                    print(f"  [txns] header '{account_code}': {line[:80]!r}")
                continue
            # Stop at the total line for this account
            if 'Total de la cuenta' in line and account_code in line:
                break
            # Stop at any "Total de la cuenta" that belongs to another account
            if 'Total de la cuenta' in line:
                stripped = line.strip()
                if _ACCT_HDR_RE.search(stripped) and account_code not in stripped:
                    break
                # Bare "Total de la cuenta:" line (account code on next line)
                if not _ACCT_HDR_RE.search(stripped):
                    break
            # Stop when entering a new account section
            if _ACCT_HDR_RE.match(line.strip()) and account_code not in line:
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
        print(f"  [txns] {account_code} → {len(entries)} movs en {path}")
        return entries
    except Exception as e:
        print(f"  [WARN] parse_mayores_transactions {path}: {e}")
        return []
    finally:
        if _tmp:
            try: os.unlink(path)
            except: pass

def parse_mx_balanza(path):
    """Parse a Balanza de Comprobación PDF. Returns {account_code: {desc, saldo_fin}}.
    Column order confirmed: Debe | Haber | Saldo_fin | Saldo_ini."""
    import PyPDF2
    results = {}
    path, _tmp = _resolve_file(str(path))
    if not os.path.exists(path):
        if _tmp:
            try: os.unlink(path)
            except: pass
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
    finally:
        if _tmp:
            try: os.unlink(path)
            except: pass
    return results

# ── AR Sales sync from Mayores PDFs ──────────────────────────────────────────

import unicodedata, re as _re

def _norm(s):
    """Normalize string for fuzzy client matching."""
    s = unicodedata.normalize('NFD', s or '')
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    s = _re.sub(r'[^A-Z0-9 ]', ' ', s.upper())
    return _re.sub(r'\s+', ' ', s).strip()

_COMPANY_LEGAL_SUFFIXES = [
    r'\bS\.?A\.?U\.?\b', r'\bS\.?A\.?\b', r'\bS\.?R\.?L\.?\b', r'\bLTDA\.?\b',
    r'\bCORP\.?\b', r'\bINC\.?\b', r'\bLLC\b',
]

def _norm_company_name(s):
    """Normalize a company name for duplicate detection: strips accents, legal
    suffixes (S.A., S.R.L., ...) and parenthetical/trailing alt-names, so
    'Claro Argentina S.A.' and 'Claro Argentina (AMX Argentina S.A.)' match."""
    s = unicodedata.normalize('NFD', s or '')
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    s = _re.sub(r'\([^)]*\)', ' ', s)
    s = _re.sub(r'/.*$', ' ', s)
    s = s.upper()
    for suf in _COMPANY_LEGAL_SUFFIXES:
        s = _re.sub(suf, ' ', s)
    s = _re.sub(r'[^A-Z0-9 ]', ' ', s)
    return _re.sub(r'\s+', ' ', s).strip()

def _detect_product_type(desc, amount):
    d = (desc or '').upper()
    if 'NCM' in d or 'NDM' in d or '/NC ' in d or '/ND ' in d:
        return 'licencia'
    if 'FMP' in d:
        return 'license_monthly'
    if 'FC B' in d:
        return 'license_payg'
    # FC A: large amounts → monthly, small → payg
    return 'license_monthly' if abs(amount or 0) >= 5_000_000 else 'license_payg'

_INV_RE = _re.compile(r'(\d{4}-\d{8})')

_bna_rate_cache: dict = {}

def get_bna_rate_for_date(con, fecha: str) -> float:
    """Return BNA billete vendedor (ARS/USD) for a specific date (YYYY-MM-DD).

    Lookup order:
    1. In-process cache (_bna_rate_cache)
    2. exchange_rates_daily table (cached from previous API calls)
    3. argentinadatos.com public API (BNA oficial venta)
    4. Monthly rate from exchange_rates table (fallback)
    5. 1500 (last resort)
    """
    if fecha in _bna_rate_cache:
        return _bna_rate_cache[fecha]

    # 1. Check daily DB table
    row = con.execute(
        "SELECT rate_venta FROM exchange_rates_daily"
        " WHERE fecha=? AND currency_from='ARS' AND currency_to='USD'",
        (fecha,)
    ).fetchone()
    if row:
        _bna_rate_cache[fecha] = row[0]
        return row[0]

    # 2. Fetch from argentinadatos.com BNA oficial
    try:
        import urllib.request as _ur, json as _json, datetime as _dt2
        url = f'https://apis.argentinadatos.com/v1/cotizaciones/dolares/oficial'
        req = _ur.Request(url, headers={'User-Agent': 'Merlin-DQ/1.0', 'Accept': 'application/json'})
        with _ur.urlopen(req, timeout=8) as resp:
            data = _json.loads(resp.read())

        # Build a dict fecha→venta
        rate_map = {d['fecha']: float(d.get('venta') or d.get('compra') or 0)
                    for d in data if d.get('fecha')}

        # Exact date or closest prior business day
        rate = rate_map.get(fecha)
        if not rate:
            candidates = [(k, v) for k, v in rate_map.items() if k <= fecha and v]
            if candidates:
                rate = max(candidates, key=lambda x: x[0])[1]

        if rate:
            # Persist all fetched rates for future use
            compra_map = {d['fecha']: float(d.get('compra') or 0) for d in data if d.get('fecha')}
            con.executemany(
                "INSERT OR IGNORE INTO exchange_rates_daily"
                " (fecha, currency_from, currency_to, rate_compra, rate_venta, source)"
                " VALUES (?,?,?,?,?,?)",
                [(f, 'ARS', 'USD', compra_map.get(f, 0), v, 'BNA-argentinadatos')
                 for f, v in rate_map.items() if v]
            )
            con.commit()
            _bna_rate_cache[fecha] = rate
            return rate
    except Exception as _e:
        print(f'[BNA rate] fetch failed for {fecha}: {_e}')

    # 3. Fallback: monthly rate from exchange_rates
    try:
        yr, mo = int(fecha[:4]), int(fecha[5:7])
        row2 = con.execute(
            "SELECT rate FROM exchange_rates WHERE currency_from='ARS' AND currency_to='USD'"
            " AND year=? AND month=?", (yr, mo)
        ).fetchone()
        if row2:
            _bna_rate_cache[fecha] = row2[0]
            return row2[0]
    except Exception:
        pass

    _bna_rate_cache[fecha] = 1500.0
    return 1500.0


def sync_sales_from_mayores(year):
    """
    Parse AR Mayores PDFs for income account 4.1.1/01/01 and sync to merlin_sales.
    Returns dict: inserted, skipped, unmatched per month.
    """
    con = db.connect()
    # Load clients once — build normalised name → id map
    clients = con.execute('SELECT id, name FROM merlin_clients').fetchall()
    norm_map = {_norm(r['name']): r['id'] for r in clients}

    def match_client(raw_name):
        n = _norm(raw_name)
        if n in norm_map:
            return norm_map[n]
        # substring: return first client whose normalised name is contained in raw or vice-versa
        for k, cid in norm_map.items():
            if k and (k in n or n in k) and len(n) > 6:
                return cid
        # word-overlap: ≥ 3 common tokens of length > 3
        toks = set(w for w in n.split() if len(w) > 3)
        best_id, best_score = None, 0
        for k, cid in norm_map.items():
            ktoks = set(w for w in k.split() if len(w) > 3)
            score = len(toks & ktoks)
            if score > best_score:
                best_score, best_id = score, cid
        return best_id if best_score >= 3 else None

    # Rates for conversion
    rates = {r['month']: r['rate'] for r in con.execute(
        "SELECT month, rate FROM exchange_rates WHERE currency_from='ARS' AND currency_to='USD' AND year=?",
        (year,)).fetchall()}

    now = __import__('datetime').datetime.now().strftime('%Y-%m-%dT%H:%M:%S')
    result = {'year': year, 'months': {}}

    for mi in range(1, 13):
        path = str(AR_DIR / f'{str(mi).zfill(2)}-{year}-Mayores.pdf')
        if not __import__('os').path.exists(path):
            continue

        txns = parse_mayores_transactions(path, '4.1.1/01/01')
        if not txns:
            continue

        inserted, skipped, unmatched = [], [], []
        for t in txns:
            desc  = t.get('desc', '')
            amt   = t.get('amount', 0)
            date  = t.get('date', '')  # DD/MM/YY
            # Parse date → YYYY-MM-DD
            try:
                parts = date.split('/')
                inv_date = f'20{parts[2]}-{parts[1]}-{parts[0]}'
            except Exception:
                inv_date = f'{year}-{str(mi).zfill(2)}-01'

            m = _INV_RE.search(desc)
            inv_num = m.group(1) if m else ''

            # Skip if already loaded
            if inv_num and con.execute(
                'SELECT 1 FROM merlin_sales WHERE year=? AND month=? AND invoice_number=?',
                (year, mi, inv_num)).fetchone():
                skipped.append(inv_num)
                continue

            # Extract raw client name (everything after the invoice number)
            raw_name = desc
            if inv_num:
                raw_name = desc[desc.index(inv_num) + len(inv_num):].strip()
            # Remove leading FC/FMP prefix if inv_num not found
            raw_name = _re.sub(r'^S/\S+\s+', '', raw_name).strip()

            client_id = match_client(raw_name)
            if not client_id:
                unmatched.append({'desc': desc, 'amount': amt})
                continue

            rate       = rates.get(mi, 1500)
            amount_usd = round(abs(amt) / rate) * (1 if amt >= 0 else -1)
            prod_type  = _detect_product_type(desc, amt)
            is_rec     = 0 if prod_type == 'licencia' else 1
            sale_desc  = f'Licencia Merlin Cloud – FC {inv_num}' if inv_num else desc[:80]

            con.execute('''INSERT INTO merlin_sales
                (year,month,invoice_date,entity,client_id,product_type,description,
                 currency,amount_local,amount_usd,invoice_number,is_recurring,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                (year, mi, inv_date, 'AR', client_id, prod_type, sale_desc,
                 'ARS', amt, amount_usd, inv_num, is_rec, now, now))
            inserted.append({'inv': inv_num, 'client_id': client_id, 'usd': amount_usd})

        con.commit()
        result['months'][mi] = {'inserted': len(inserted), 'skipped': len(skipped),
                                 'unmatched': unmatched}
        if inserted or unmatched:
            print(f'  [sync] {year}-{mi:02d}: +{len(inserted)} inserted, '
                  f'{len(skipped)} skipped, {len(unmatched)} unmatched')

    con.close()
    return result


# ── Accrued-revenue (devengo) ─────────────────────────────────────────────────

import datetime as _dt

_INV_NUM_RE  = _re.compile(r'((?:FCE?\s?[A-Z]?|FB|FA|NC|ND[A-Z]?|DN|E)\s?\d{4,6}[-_]\d{7,8})', _re.IGNORECASE)
# AR AFIP format: "Período Facturado Desde: DD/MM/YYYY Hasta: DD/MM/YYYY"
_PERIOD_RE   = _re.compile(
    r'[Pp]er[íi]odo\s+[Ff]acturado\s+[Dd]esde[:\s]+(\d{2}/\d{2}/\d{4})\s+[Hh]asta[:\s]+(\d{2}/\d{2}/\d{4})')
# Layout variant: labels "Desde: Hasta:" on one line, then dates on the NEXT line (multi-copy PDFs)
_PERIOD_RE3  = _re.compile(
    r'[Pp]er[íi]odo\s+[Ff]acturado\s+[Dd]esde:.*?[Hh]asta:[^\n]*\n\s*(\d{2}/\d{2}/\d{4})\s+(\d{2}/\d{2}/\d{4})',
    _re.DOTALL)
# USA/Perú format: "Período del Servicio: desde el DD/MM/YYYY AL DD/MM/YYYY"
# (sometimes no space between "el" and the date)
_PERIOD_RE2  = _re.compile(
    r'[Pp]er[íi]odo\s+del\s+[Ss]ervicio[:\s]+desde\s+el\s*(\d{2}/\d{2}/\d{4})\s+AL\s+(\d{2}/\d{2}/\d{4})',
    _re.IGNORECASE)
_EMIT_RE     = _re.compile(r'[Ff]echa de [Ee]misi[óo]n[:\s]+(\d{2}/\d{2}/\d{4})')
# USA/Perú format: "Date of Issue : MM/DD/YYYY" (US date order)
_EMIT_RE2    = _re.compile(r'Date\s+of\s+Issue\s*:\s*(\d{2}/\d{2}/\d{4})', _re.IGNORECASE)
# Fallback: emission date appears directly before the sender's CUIT (11 digits) on next line.
# Covers multi-copy PDFs where "ORIGINAL/DUPLICADO" watermark breaks the label→value adjacency.
_EMIT_RE_CUIT = _re.compile(r'(\d{2}/\d{2}/\d{4})\s*\n\s*(\d{11})')
_CLIENT_RE   = _re.compile(r'Apellido y Nombre / Raz[óo]n Social[:\s]+(.+?)(?:\n|CUIT|Condici[óo]n)')
# Amount patterns: \$? makes peso sign optional — handles ARS ("$ 1.275.000") and USD ("190000,00")
_NET_RE      = _re.compile(r'Importe Neto Gravado[:\s]*(?:\$|USD)?\s*([\d.,]+)')
_SUBTOTAL_RE = _re.compile(r'(?<!\w)Subtotal[:\s]*(?:\$|USD)?\s*([\d.,]+)')
_TOTAL_RE    = _re.compile(r'Importe Total[:\s]*(?:\$|USD)?\s*([\d.,]+)')
# Factura B / reversed column layout: pdfplumber extracts right column first.
# Text reads "44437,25\nSubtotal:\nImporte Otros Tributos:" — value BEFORE label.
_SUBTOTAL_REV_RE = _re.compile(r'([\d.,]+)\s*\n\s*Subtotal:\s*\n\s*Importe Otros Tributos')
# USA/Perú format: "usd759,65" or "Subtotal USD 892" (with or without space)
_SUBTOTAL_USD_RE = _re.compile(r'(?:Subtotal|Total)\s+[Uu][Ss][Dd]\s*([\d.,]+)', _re.IGNORECASE)
# Detect FCE invoices billed in USD (AR entity but USD currency — common for large corporates)
_CURRENCY_USD_RE = _re.compile(r'Moneda\s*:\s*USD|USD\s*[-–]\s*D[oó]lar\s+Estadounidense', _re.IGNORECASE)
_CUOTA_RE    = _re.compile(r'[Cc]uota\s+(\d+)\s+de\s+(\d+)')


def _parse_ars(s):
    """'1.275.000,06' → float"""
    s = s.replace('.', '').replace(',', '.')
    try: return float(s)
    except: return 0.0


def _ym_add(year, month, delta):
    """Add delta months to (year, month) → (year, month)."""
    m = month - 1 + delta
    return year + m // 12, m % 12 + 1


def _period_months(from_d, to_d):
    """Inclusive list of (year, month) from from_d to to_d."""
    result, y, m = [], from_d.year, from_d.month
    while (y, m) <= (to_d.year, to_d.month):
        result.append((y, m))
        y, m = _ym_add(y, m, 1)
    return result


def _accrual_months(from_d, to_d):
    """Compute accrual month list with AFIP billing-date normalization.

    Quirks fixed:
    1. Billing on last days of month (day > 25): the license actually starts
       the following month (AFIP records the billing date as the period start).
    2. Period_to on day 1 for ~12-month periods (360-372 days): the license ended
       at end of the previous month. Not applied to shorter spans (e.g. Sep1→Aug1
       which is a valid 12-month period, not a 1-day overshoot).
    3. After normalization, if from/to calendar months collide (e.g. Aug→Aug),
       it is a 12-month contract — trim the extra month.
    """
    import calendar as _cal
    original_days = (to_d - from_d).days
    from_was_late  = from_d.day > 25
    approx_one_yr  = 360 <= original_days <= 372

    f, t = from_d, to_d

    if f.day > 25:
        f = _dt.date(f.year + (f.month == 12), f.month % 12 + 1, 1)

    # Normalize "day 1" to-date only when:
    #  a) from was late (> 25th) — both ends are AFIP billing-date artifacts, OR
    #  b) the period is ~12 months and ends on day 1 (e.g. Apr30→May1 classic)
    # Do NOT normalize mid-year periods like Sep1→Aug1 (335d, correct 12m).
    if t.day == 1 and (from_was_late or approx_one_yr):
        prev_m = t.month - 1 or 12
        prev_y = t.year - (t.month == 1)
        t = _dt.date(prev_y, prev_m, _cal.monthrange(prev_y, prev_m)[1])

    months = _period_months(f, t)

    # 13 → 12: annual licenses where the from/to calendar months collide
    if len(months) == 13 and (original_days <= 367 or from_was_late):
        months = months[:-1]

    return months


def parse_invoice_pdf(path):
    """Extract key fields from a Merlin invoice PDF.

    Returns dict with keys: invoice_number, invoice_date, client_name_raw,
    description, amount_net, period_from, period_to, cuota_num, cuota_total.
    Returns None on failure.
    """
    import pdfplumber as _pp
    try:
        with _pp.open(path) as doc:
            text = '\n'.join(p.extract_text() or '' for p in doc.pages[:2])
    except Exception:
        return None

    # Invoice number — prefer from text, fallback to filename
    inv_m = _INV_NUM_RE.search(text)
    if inv_m:
        inv_num = inv_m.group(1).upper().replace(' ', '')
    else:
        fname = _os.path.basename(path)
        # Use same pattern as _INV_NUM_RE (accepts both hyphen and underscore separators)
        fm = _re.search(r'((?:FCE?\s?[A-Z]?|FB|FA|NC|ND[A-Z]?|DN|E)\s?\d{4,6}[-_]\d{7,8})', fname, _re.IGNORECASE)
        inv_num = fm.group(1).upper().replace(' ', '') if fm else _os.path.splitext(fname)[0]

    # Emission date: try AR format (DD/MM/YYYY) first, then USA format, then CUIT-proximity fallback.
    # The CUIT fallback covers multi-copy PDFs where "ORIGINAL/DUPLICADO" watermark appears between
    # "Fecha de Emisión:" and the actual date, breaking standard adjacency.
    em_ar   = _EMIT_RE.search(text)
    em_us   = _EMIT_RE2.search(text)
    em_cuit = _EMIT_RE_CUIT.search(text)
    inv_date = ''
    if em_ar:
        parts = em_ar.group(1).split('/')
        try: inv_date = f'{parts[2]}-{parts[1]}-{parts[0]}'  # DD/MM/YYYY → YYYY-MM-DD
        except: pass
    elif em_us:
        parts = em_us.group(1).split('/')
        try: inv_date = f'{parts[2]}-{parts[0]}-{parts[1]}'  # MM/DD/YYYY → YYYY-MM-DD
        except: pass
    elif em_cuit:
        parts = em_cuit.group(1).split('/')
        try: inv_date = f'{parts[2]}-{parts[1]}-{parts[0]}'  # DD/MM/YYYY → YYYY-MM-DD
        except: pass

    # Client name (AR AFIP format; USA invoices have "Billed To\nNAME")
    cl_m = _CLIENT_RE.search(text)
    if cl_m:
        client_name_raw = cl_m.group(1).strip()
    else:
        bt_m = _re.search(r'Billed To\s*\n(.+)', text)
        client_name_raw = bt_m.group(1).strip() if bt_m else ''

    # Period (AR AFIP format, then split-line variant, then USA/Perú format)
    per_m = _PERIOD_RE.search(text) or _PERIOD_RE3.search(text) or _PERIOD_RE2.search(text)
    period_from = period_to = None
    if per_m:
        def _parse_date(s):
            p = s.split('/')
            return _dt.date(int(p[2]), int(p[1]), int(p[0]))
        try:
            period_from = _parse_date(per_m.group(1))
            period_to   = _parse_date(per_m.group(2))
        except Exception:
            period_from = period_to = None

    # Currency detection — must happen before amount parsing.
    # AR FCE invoices billed in USD have "Moneda: USD - Dólar Estadounidense" in the footer.
    invoice_currency = 'USD' if _CURRENCY_USD_RE.search(text) else 'ARS'

    # Net amount (before IVA).
    # For ARS invoices amounts look like "$ 1.275.000,06"; for USD like "190000,00" (no $).
    # _NET_RE now accepts both thanks to (?:\$|USD)? being optional.
    net_m = _NET_RE.search(text)
    if net_m:
        amount_net = _parse_ars(net_m.group(1))
    else:
        sub_m = _SUBTOTAL_RE.search(text)
        if sub_m:
            amount_net = _parse_ars(sub_m.group(1))
        else:
            # Factura B / reversed column layout: value appears BEFORE label in extracted text
            rev_m = _SUBTOTAL_REV_RE.search(text)
            if rev_m:
                amount_net = _parse_ars(rev_m.group(1))
            else:
                # USA/Perú format: "Subtotal usd759,65" or "Total usd759,65"
                usd_m = _SUBTOTAL_USD_RE.search(text)
                if usd_m:
                    amount_net = _parse_ars(usd_m.group(1))
                    invoice_currency = 'USD'
                else:
                    tot_m = _TOTAL_RE.search(text)
                    amount_net = _parse_ars(tot_m.group(1)) / 1.21 if tot_m else 0.0

    # Extract TC printed in FCE USD invoices ("tipo de cambio consignado de 1625.000000")
    # Always extract when present — used for USD→ARS conversion and stored in merlin_sales.tc
    tc_pdf = None
    rate_m = _re.search(r'tipo de cambio[^\d]+([\d.,]+)', text, _re.IGNORECASE)
    if rate_m:
        try:
            rate_val = float(rate_m.group(1).replace(',', '.'))
            if rate_val > 10:
                tc_pdf = rate_val
        except Exception:
            pass

    # Guard: USD amounts from AR FCE never have thousands-dot separators; if parsed value
    # looks like it came from the ARS-equivalent line (e.g. 167,131,250 instead of 85,000),
    # divide by the PDF TC to recover the original USD net.
    if invoice_currency == 'USD' and amount_net > 5_000_000 and tc_pdf:
        amount_net = round(amount_net / tc_pdf, 2)

    # Description (first product/service line)
    desc_lines = [l.strip() for l in text.splitlines()
                  if _re.search(r'[Ll]icencia|[Ss]ervicio', l) and len(l.strip()) > 10]
    description = desc_lines[0][:120] if desc_lines else ''

    # Cuota X de Y
    cuota_m = _CUOTA_RE.search(text)
    cuota_num   = int(cuota_m.group(1)) if cuota_m else None
    cuota_total = int(cuota_m.group(2)) if cuota_m else None

    # Normalize to hyphen as canonical format; pad comp nro to 8 digits if short (e.g. 7-digit)
    inv_num = inv_num.replace('_', '-')
    _pad_m = _re.match(r'^([A-Z]+\d+)-(\d{6,7})$', inv_num)
    if _pad_m:
        inv_num = _pad_m.group(1) + '-' + _pad_m.group(2).zfill(8)

    return {
        'invoice_number':   inv_num,
        'invoice_date':     inv_date,
        'client_name_raw':  client_name_raw,
        'description':      description,
        'amount_net':       amount_net,
        'invoice_currency': invoice_currency,
        'period_from':      period_from,
        'period_to':        period_to,
        'cuota_num':        cuota_num,
        'cuota_total':      cuota_total,
        'tc_pdf':           tc_pdf,   # TC consignado en FCE USD; None para facturas en ARS
    }


def sync_devengo_from_invoices(invoices_dir):
    """Parse invoice PDFs from invoices_dir and populate merlin_devengo.

    Idempotent: existing (invoice_number, year, month) rows are skipped.
    Returns dict with inserted, skipped, errors lists.
    """
    import pathlib as _pl
    db.init_db()  # ensure table exists
    con = db.connect()
    clients = con.execute('SELECT id, name FROM merlin_clients').fetchall()
    norm_map = {_norm(r['name']): r['id'] for r in clients}

    def _match_client(raw):
        n = _norm(raw)
        if n in norm_map: return norm_map[n]
        for k, cid in norm_map.items():
            if k and (k in n or n in k) and len(n) > 5:
                return cid
        toks = set(w for w in n.split() if len(w) > 3)
        best_id, best_score = None, 0
        for k, cid in norm_map.items():
            ktoks = set(w for w in k.split() if len(w) > 3)
            score = len(toks & ktoks)
            if score > best_score:
                best_score, best_id = score, cid
        return best_id if best_score >= 2 else None

    rates_cache = {}
    def _get_rate(year, month):
        k = (year, month)
        if k not in rates_cache:
            r = con.execute(
                "SELECT rate FROM exchange_rates WHERE currency_from='ARS' AND currency_to='USD' AND year=? AND month=?",
                (year, month)).fetchone()
            rates_cache[k] = r['rate'] if r else 1500
        return rates_cache[k]

    # Scan recursively; skip credit/debit notes for devengo
    _skip_re = _re.compile(r'(?:NC|ND)\d{5}|NOTA.DE.CR|NOTA.DE.DE', _re.IGNORECASE)
    pdfs = sorted(p for p in _pl.Path(invoices_dir).rglob('*.pdf')
                  if not _skip_re.search(p.name))
    inserted, skipped, errors = [], [], []
    now = _dt.datetime.now().strftime('%Y-%m-%dT%H:%M:%S')

    for pdf_path in pdfs:
        try:
            inv = parse_invoice_pdf(str(pdf_path))
            if not inv:
                errors.append({'file': pdf_path.name, 'reason': 'parse failed'})
                continue

            inv_num    = inv['invoice_number']
            amount_net = inv['amount_net']
            client_id  = _match_client(inv['client_name_raw'])
            cuota_num  = inv['cuota_num']

            # Determine billing period dates
            if inv['period_from'] and inv['period_to']:
                period_from = inv['period_from']
                period_to   = inv['period_to']
            else:
                # No explicit period — use invoice month as the single recognition month
                if inv['invoice_date']:
                    try:
                        _p = inv['invoice_date'].split('-')
                        period_from = period_to = _dt.date(int(_p[0]), int(_p[1]), 1)
                    except Exception:
                        errors.append({'file': pdf_path.name, 'reason': 'no period and invalid invoice date'})
                        continue
                else:
                    errors.append({'file': pdf_path.name, 'reason': 'no period found'})
                    continue

            # Determine which months get revenue
            if cuota_num is not None and inv['cuota_total']:
                # Monthly installment: recognize in the invoice emission month
                if inv['invoice_date']:
                    _p = inv['invoice_date'].split('-')
                    months = [(int(_p[0]), int(_p[1]))]
                else:
                    y, m = _ym_add(period_from.year, period_from.month, cuota_num - 1)
                    months = [(y, m)]
            else:
                months = _accrual_months(period_from, period_to)

            n_months = len(months)
            monthly_amount = amount_net / n_months if n_months else amount_net

            # Replace all existing rows for this invoice (so re-sync is always current).
            # Also delete zombie rows where old parser stored the full filename as invoice_number.
            inv_num_us = inv_num.replace('-', '_')
            con.execute(
                "DELETE FROM merlin_devengo WHERE invoice_number=? OR invoice_number=?"
                " OR (invoice_number LIKE ? AND amount_usd=0)"
                " OR (invoice_number LIKE ? AND amount_usd=0)",
                (inv_num, inv_num_us,
                 '%' + inv_num, '%' + inv_num_us))

            inv_currency = inv.get('invoice_currency', 'ARS')
            for (yr, mo) in months:
                if inv_currency == 'USD':
                    # USD invoices: amount_net is already in USD
                    amount_usd    = round(monthly_amount, 2)
                    amount_local  = round(monthly_amount * _get_rate(yr, mo), 2)
                else:
                    rate          = _get_rate(yr, mo)
                    amount_usd    = round(monthly_amount / rate, 2)
                    amount_local  = round(monthly_amount, 2)
                entity = 'AR'  # All invoices here are Argentine entity regardless of currency
                con.execute('''
                    INSERT INTO merlin_devengo
                        (invoice_number, invoice_date, entity, client_id, client_name_raw,
                         description, currency, amount_invoice, period_from, period_to,
                         period_months, year, month, amount_monthly_local, amount_usd,
                         source_file, created_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                ''', (inv_num, inv['invoice_date'], entity, client_id,
                      inv['client_name_raw'], inv['description'], inv_currency,
                      amount_net,
                      period_from.strftime('%Y-%m-%d'), period_to.strftime('%Y-%m-%d'),
                      n_months, yr, mo, amount_local, amount_usd,
                      pdf_path.name, now))
                inserted.append({'inv': inv_num, 'year': yr, 'month': mo,
                                  'usd': amount_usd, 'client_id': client_id})
            con.commit()
        except Exception as _e:
            errors.append({'file': pdf_path.name, 'reason': str(_e)})

    con.close()
    return {'inserted': len(inserted), 'errors': errors, 'rows': inserted}


# Invoice-type patterns (filenames start with client name, then invoice type)
_SALE_INV_RE    = _re.compile(r'(?:FCE?\s?[A-Z]?|FB|FA)\d{5}', _re.IGNORECASE)
_CREDIT_NOTE_RE = _re.compile(r'(?:NC|NOTA.DE.CR)\d{5}|NOTA.DE.CR', _re.IGNORECASE)
_DEBIT_NOTE_RE  = _re.compile(r'(?:ND|NOTA.DE.DE)\d{5}|NOTA.DE.DE', _re.IGNORECASE)


GCS_SALES_SNAPSHOT = 'backups/sales_snapshot.json'

def export_sales_snapshot():
    """Export all merlin_sales to GCS as a JSON snapshot for fast restore."""
    if not gcs.enabled():
        return False
    con = db.connect()
    rows = con.execute(
        'SELECT * FROM merlin_sales ORDER BY year, month, id'
    ).fetchall()
    clients = con.execute('SELECT id, name FROM merlin_clients').fetchall()
    con.close()
    data = {
        'sales': [dict(r) for r in rows],
        'clients': [dict(r) for r in clients],
        'exported_at': _dt.datetime.now().isoformat(),
    }
    raw = json.dumps(data, ensure_ascii=False, default=str).encode('utf-8')
    ok = gcs.upload_bytes(raw, GCS_SALES_SNAPSHOT, 'application/json')
    print(f'[Merlin] Sales snapshot → GCS: {len(rows)} ventas, ok={ok}')
    return ok

def import_sales_snapshot():
    """Import merlin_sales from GCS snapshot — fast path for Cloud Run cold start."""
    if not gcs.enabled():
        return 0
    data_bytes = gcs.download_bytes(GCS_SALES_SNAPSHOT)
    if not data_bytes:
        return 0
    data = json.loads(data_bytes.decode('utf-8'))
    sales = data.get('sales', [])
    clients = data.get('clients', [])
    if not sales:
        return 0
    con = db.connect()
    db.init_db()
    # Restore clients first
    for c in clients:
        try:
            con.execute(
                'INSERT OR IGNORE INTO merlin_clients(id,name,industry_id,country,notes,created_at,fecha_alta)'
                ' VALUES(?,?,?,?,?,?,?)',
                (c['id'], c['name'], c.get('industry_id'), c.get('country','AR'),
                 c.get('notes'), c.get('created_at'), c.get('fecha_alta'))
            )
        except Exception:
            pass
    # Restore sales
    inserted = 0
    for s in sales:
        try:
            con.execute('DELETE FROM merlin_sales WHERE invoice_number=?', (s['invoice_number'],))
            con.execute(
                'INSERT INTO merlin_sales(invoice_number,invoice_date,year,month,client_id,client_name,'
                'amount_local,amount_usd,currency,tc,description,entity,pdf_path,created_at,updated_at)'
                ' VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (s['invoice_number'], s['invoice_date'], s['year'], s['month'],
                 s.get('client_id'), s.get('client_name'), s.get('amount_local',0),
                 s.get('amount_usd',0), s.get('currency','ARS'), s.get('tc',0),
                 s.get('description'), s.get('entity','AR'), s.get('pdf_path'),
                 s.get('created_at'), s.get('updated_at'))
            )
            inserted += 1
        except Exception:
            pass
    con.commit()
    con.close()
    print(f'[Merlin] Sales snapshot importado: {inserted}/{len(sales)} ventas')
    return inserted

def sync_sales_from_invoices(invoices_dir):
    """Parse invoice PDFs from invoices_dir (recursively) and populate merlin_sales.

    NC (Nota de Crédito) → negative amount (returns/refunds).
    ND (Nota de Débito)  → positive adjustment.
    FCE / FA / FB        → regular sales.
    Idempotent: DELETE + INSERT per invoice_number.
    """
    import pathlib as _pl
    db.init_db()
    con = db.connect()
    clients = con.execute('SELECT id, name FROM merlin_clients').fetchall()
    norm_map = {_norm(r['name']): r['id'] for r in clients}

    def _match_client(raw):
        n = _norm(raw)
        if n in norm_map: return norm_map[n]
        for k, cid in norm_map.items():
            if k and (k in n or n in k) and len(n) > 5:
                return cid
        toks = set(w for w in n.split() if len(w) > 3)
        best_id, best_score = None, 0
        for k, cid in norm_map.items():
            ktoks = set(w for w in k.split() if len(w) > 3)
            score = len(toks & ktoks)
            if score > best_score:
                best_score, best_id = score, cid
        return best_id if best_score >= 2 else None

    # Use daily BNA billete vendedor rate; falls back to monthly table or 1500
    def _get_rate(year, month, fecha=None):
        if fecha:
            return get_bna_rate_for_date(con, fecha)
        k = (year, month)
        # Try monthly table as last resort
        r = con.execute(
            "SELECT rate FROM exchange_rates WHERE currency_from='ARS' AND currency_to='USD'"
            " AND year=? AND month=?", (year, month)).fetchone()
        return r['rate'] if r else 1500.0

    pdfs = sorted(_pl.Path(invoices_dir).rglob('*.pdf'))

    # If no local PDFs found, download from GCS (Cloud Run scenario)
    _gcs_tmpdir = None
    if not pdfs and gcs.enabled():
        import tempfile as _tempfile
        gcs_prefix = 'AR/Ventas/'
        blobs = gcs.list_files(gcs_prefix)
        if blobs:
            _gcs_tmpdir = _tempfile.mkdtemp()
            for blob in blobs:
                blob_name = blob['name'] if isinstance(blob, dict) else blob
                if not blob_name.lower().endswith('.pdf'):
                    continue
                try:
                    data = gcs.download_bytes(blob_name)
                    if data:
                        fname_b = blob_name.split('/')[-1]
                        dest = _pl.Path(_gcs_tmpdir) / fname_b
                        dest.write_bytes(data)
                except Exception:
                    pass
            pdfs = sorted(_pl.Path(_gcs_tmpdir).rglob('*.pdf'))

    inserted, errors = [], []
    now = _dt.datetime.now().strftime('%Y-%m-%dT%H:%M:%S')

    for pdf_path in pdfs:
        fname = pdf_path.name
        is_credit = bool(_CREDIT_NOTE_RE.search(fname))
        is_debit  = bool(_DEBIT_NOTE_RE.search(fname))
        is_sale   = bool(_SALE_INV_RE.search(fname))
        if not (is_sale or is_credit or is_debit):
            continue  # skip unknown file types

        try:
            inv = parse_invoice_pdf(str(pdf_path))
            if not inv:
                errors.append({'file': fname, 'reason': 'parse failed'})
                continue

            inv_num = inv['invoice_number']
            if not inv_num:
                errors.append({'file': fname, 'reason': 'no invoice number'})
                continue

            if not inv['invoice_date']:
                errors.append({'file': fname, 'reason': 'no invoice date'})
                continue

            _p = inv['invoice_date'].split('-')
            yr, mo = int(_p[0]), int(_p[1])

            sign         = -1 if is_credit else 1
            inv_currency = inv.get('invoice_currency', 'ARS')
            tc_pdf       = inv.get('tc_pdf')   # TC consignado en FCE USD (ya en el PDF)

            if inv_currency == 'USD':
                # Factura USD (FCE): usar TC del PDF si existe, sino BNA del día
                tc           = tc_pdf or _get_rate(yr, mo, fecha=inv['invoice_date'])
                amount_usd   = round(inv['amount_net'] * sign, 2)
                amount_local = round(amount_usd * tc, 2)
            else:
                # Factura ARS: usar BNA billete vendedor del día de emisión
                tc           = _get_rate(yr, mo, fecha=inv['invoice_date'])
                amount_local = round(inv['amount_net'] * sign, 2)
                amount_usd   = round(amount_local / tc, 2) if tc else 0.0
            client_id    = _match_client(inv['client_name_raw'])
            desc         = (inv['description'] or f'Licencia Merlin – {inv_num}')[:120]

            # Auto-create client if not found
            if not client_id and inv['client_name_raw']:
                raw = inv['client_name_raw'].strip()
                con.execute(
                    "INSERT INTO merlin_clients"
                    " (name, country_code, industry, segment, is_active, notes, created_at)"
                    " VALUES (?,?,?,?,?,?,?)",
                    (raw, 'AR', 'Otro', 'Enterprise', 1, 'Auto-creado desde factura PDF', now))
                con.commit()
                client_id = con.execute(
                    "SELECT id FROM merlin_clients WHERE name=?", (raw,)).fetchone()['id']
                norm_map[_norm(raw)] = client_id

            if not client_id:
                errors.append({'file': fname, 'reason': 'no client match'})
                continue

            pf = inv['period_from'].strftime('%Y-%m-%d') if inv.get('period_from') else ''
            pt = inv['period_to'].strftime('%Y-%m-%d')   if inv.get('period_to')   else ''
            cn = (inv.get('client_name_raw') or '').strip()
            # Delete: exact match (hyphen), underscore variant, and zombie rows where the full
            # filename was stored as invoice_number (old parser fallback bug).
            inv_num_us = inv_num.replace('-', '_')
            con.execute(
                "DELETE FROM merlin_sales WHERE invoice_number=? OR invoice_number=?"
                " OR (invoice_number LIKE ? AND amount_usd=0)"
                " OR (invoice_number LIKE ? AND amount_usd=0)",
                (inv_num, inv_num_us,
                 '%' + inv_num, '%' + inv_num_us))
            con.execute('''INSERT INTO merlin_sales
                (year, month, invoice_date, entity, client_id, product_type, description,
                 currency, amount_local, amount_usd, tc, invoice_number, is_recurring,
                 period_from, period_to, client_name, created_at, updated_at)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                (yr, mo, inv['invoice_date'], 'AR', client_id, 'licencia', desc,
                 inv_currency, amount_local, amount_usd, tc, inv_num, 1, pf, pt, cn, now, now))
            con.commit()
            inserted.append({'inv': inv_num, 'year': yr, 'month': mo,
                             'usd': amount_usd, 'tc': tc, 'client_id': client_id})
        except Exception as _e:
            errors.append({'file': fname, 'reason': str(_e)})

    con.close()
    # Cleanup GCS temp dir if used
    if _gcs_tmpdir:
        import shutil as _shutil
        try: _shutil.rmtree(_gcs_tmpdir)
        except Exception: pass
    return {'inserted': len(inserted), 'errors': errors, 'rows': inserted}


def _merlin_devengo_data(year):
    """Return accrued-revenue analytics for `year`."""
    db.init_db()
    con = db.connect()
    rows = con.execute('''
        SELECT d.invoice_number, d.invoice_date, d.entity,
               d.client_id, d.client_name_raw, d.description,
               d.currency, d.amount_invoice, d.period_from, d.period_to,
               d.period_months, d.year, d.month,
               d.amount_monthly_local, d.amount_usd,
               COALESCE(c.name, d.client_name_raw) AS client_name,
               c.industry, c.segment
        FROM merlin_devengo d
        LEFT JOIN merlin_clients c ON c.id = d.client_id
        WHERE d.year = ?
        ORDER BY d.month, d.invoice_number
    ''', (year,)).fetchall()

    # Also get cash sales for comparison (USD and ARS)
    cash_rows = con.execute('''
        SELECT s.month,
               SUM(CASE WHEN s.currency='ARS' AND e.rate > 0
                        THEN ROUND(s.amount_local / e.rate) ELSE s.amount_usd END) AS t_usd,
               SUM(CASE WHEN s.currency='ARS' THEN s.amount_local
                        ELSE s.amount_usd * COALESCE(e.rate, 1) END) AS t_ars
        FROM merlin_sales s
        LEFT JOIN exchange_rates e ON e.currency_from='ARS' AND e.currency_to='USD'
            AND e.year=s.year AND e.month=s.month
        WHERE s.year=? AND s.entity='AR'
        GROUP BY s.month
    ''', (year,)).fetchall()

    # Totals across ALL years per invoice (to compute "other period" split)
    inv_numbers = list({r['invoice_number'] for r in rows})
    all_year_totals = {}
    if inv_numbers:
        placeholders = ','.join('?' * len(inv_numbers))
        all_rows = con.execute(f'''
            SELECT invoice_number,
                   SUM(amount_usd)           AS total_usd_all,
                   SUM(amount_monthly_local)  AS total_ars_all,
                   COUNT(*)                   AS months_all
            FROM merlin_devengo
            WHERE invoice_number IN ({placeholders})
            GROUP BY invoice_number
        ''', inv_numbers).fetchall()
        for ar in all_rows:
            all_year_totals[ar['invoice_number']] = {
                'total_usd_all': round(ar['total_usd_all'] or 0, 2),
                'total_ars_all': round(ar['total_ars_all'] or 0, 2),
                'months_all':    ar['months_all'] or 0,
            }

    con.close()

    cash_by_month_usd = {r['month']: round(r['t_usd'] or 0, 2) for r in cash_rows}
    cash_by_month_ars = {r['month']: round(r['t_ars'] or 0, 2) for r in cash_rows}

    # Monthly devengado totals (USD and ARS)
    dev_by_month_usd = {}
    dev_by_month_ars = {}
    for r in rows:
        m = r['month']
        dev_by_month_usd[m] = dev_by_month_usd.get(m, 0) + r['amount_usd']
        dev_by_month_ars[m] = dev_by_month_ars.get(m, 0) + r['amount_monthly_local']

    monthly = [{'month': m,
                'devengado':     round(dev_by_month_usd.get(m, 0), 2),
                'cobrado':       cash_by_month_usd.get(m, 0),
                'devengado_ars': round(dev_by_month_ars.get(m, 0), 2),
                'cobrado_ars':   cash_by_month_ars.get(m, 0)}
               for m in range(1, 13)]

    total_devengado     = sum(dev_by_month_usd.values())
    total_cobrado       = sum(cash_by_month_usd.values())
    total_devengado_ars = sum(dev_by_month_ars.values())
    total_cobrado_ars   = sum(cash_by_month_ars.values())

    # Per-invoice summary
    inv_map = {}
    for r in rows:
        k = r['invoice_number']
        if k not in inv_map:
            inv_map[k] = {
                'invoice_number':  r['invoice_number'],
                'invoice_date':    r['invoice_date'],
                'client_name':     r['client_name'],
                'client_id':       r['client_id'],
                'industry':        r['industry'],
                'description':     r['description'],
                'period_from':     r['period_from'],
                'period_to':       r['period_to'],
                'period_months':   r['period_months'],
                'amount_invoice':  r['amount_invoice'],
                'months_in_year':  [],
                'total_usd_year':  0,
                'total_ars_year':  0,
            }
        inv_map[k]['months_in_year'].append({
            'month': r['month'], 'usd': round(r['amount_usd'], 2),
            'ars': round(r['amount_monthly_local'], 2)
        })
        inv_map[k]['total_usd_year'] += r['amount_usd']
        inv_map[k]['total_ars_year'] += r['amount_monthly_local']

    invoices = sorted(inv_map.values(), key=lambda x: -x['total_usd_year'])
    for inv in invoices:
        inv['total_usd_year'] = round(inv['total_usd_year'], 2)
        inv['total_ars_year'] = round(inv['total_ars_year'], 2)
        at = all_year_totals.get(inv['invoice_number'], {})
        inv['total_usd_all']   = at.get('total_usd_all', inv['total_usd_year'])
        inv['total_ars_all']   = at.get('total_ars_all', inv['total_ars_year'])
        inv['months_all']      = at.get('months_all',    len(inv['months_in_year']))

    return {
        'year':                 year,
        'total_devengado':      round(total_devengado, 2),
        'total_cobrado':        round(total_cobrado, 2),
        'total_devengado_ars':  round(total_devengado_ars, 2),
        'total_cobrado_ars':    round(total_cobrado_ars, 2),
        'monthly':              monthly,
        'invoices':             invoices,
    }


_os = __import__('os')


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

def _ars(s):
    """Convert '1.234.567,89' → 1234567.89"""
    try:
        return float(str(s).replace('.', '').replace(',', '.').strip())
    except Exception:
        return 0.0

# Area → P&L account code mapping
_AREA_ACCOUNT = {
    # Implementación
    'INF': '4.2.1/01/01', 'SOP': '4.2.1/01/01', 'TES': '4.2.1/01/01',
    'ISD': '4.2.1/01/01',
    # I&D
    'BA':  '4.2.1/02/01', 'BIG': '4.2.1/02/01', 'DES': '4.2.1/02/01',
    'PRO': '4.2.1/02/01', 'QMO': '4.2.1/02/01',
    # Administración
    'ADM': '4.2.1/03/01', 'RRHH': '4.2.1/03/01',
    # Comercialización
    'COM': '4.2.1/04/01', 'MKT': '4.2.1/04/01', 'SAL': '4.2.1/04/01',
}

def _parse_cfdi_mx(path):
    """Parse Mexican CFDI invoice PDF. Returns dict or None."""
    try:
        import pdfplumber, re as _re
        with pdfplumber.open(path) as pdf:
            text = '\n'.join(p.extract_text() or '' for p in pdf.pages)

        # Date — "YYYY-MM-DD HH:MM:SS" emission field
        m_date = _re.search(r'(\d{4}-\d{2}-\d{2})\s+\d{2}:\d{2}:\d{2}', text)
        if not m_date:
            m_date = _re.search(r'(\d{4}-\d{2}-\d{2})', text)
        inv_date = m_date.group(1) if m_date else '2026-01-01'
        yr, mo = int(inv_date[:4]), int(inv_date[5:7])

        # pdfplumber sometimes strips spaces from compound words — normalize
        text_ns = text.replace(' ', '')  # no-space version for field lookups

        # Currency — "Moneda: Dólar americano" (may appear as "D?laramericano")
        m_currency = _re.search(r'Moneda[:\s]*(.+?)(?:Subtotal|Forma|$)', text_ns, _re.I)
        currency_raw = m_currency.group(1).strip().lower() if m_currency else ''
        is_usd = 'd' in currency_raw and ('lar' in currency_raw or 'llar' in currency_raw or 'usd' in currency_raw)

        # TC from PDF — "Tipodecambio: 16.9660" or "Tipo de cambio: 16.9660"
        m_tc_pdf = _re.search(r'Tipodecambio[:\s]*([\d]+[.,][\d]+)', text_ns, _re.I)
        if not m_tc_pdf:
            m_tc_pdf = _re.search(r'Tipo\s+de\s+cambio[:\s]*([\d]+[.,][\d]+)', text, _re.I)
        tc_pdf = float(m_tc_pdf.group(1).replace(',', '.')) if m_tc_pdf else 0

        # Subtotal — "Subtotal $23,000.00" (may be "Subtotal$23,000.00" in no-space)
        m_subtotal = _re.search(r'Subtotal\s*\$?\s*([\d,]+\.?\d*)', text, _re.I)
        subtotal = float(m_subtotal.group(1).replace(',', '')) if m_subtotal else 0

        # Fallback: Total line
        if subtotal == 0:
            m_total = _re.search(r'\bTotal\b\s*\$?\s*([\d,]+\.?\d*)', text, _re.I)
            subtotal = float(m_total.group(1).replace(',', '')) if m_total else 0

        # Compute amounts based on currency
        if is_usd:
            amount_usd = subtotal
            tc = tc_pdf if tc_pdf > 0 else 17.5
            amount_mxn = round(amount_usd * tc, 2)
        else:
            amount_mxn = subtotal
            tc = tc_pdf if tc_pdf > 0 else 17.5
            amount_usd = round(amount_mxn / tc, 2) if tc else 0

        # Fallback TC from DB exchange_rates
        if tc_pdf == 0:
            try:
                import sqlite3 as _sq3
                con_r = _sq3.connect(str(db.DB_PATH)); con_r.row_factory = _sq3.Row
                rate = con_r.execute(
                    'SELECT rate FROM exchange_rates WHERE currency_from=? AND currency_to=? AND year=? AND month=?',
                    ('MXN','USD', yr, mo)
                ).fetchone()
                con_r.close()
                if rate and rate['rate'] > 0:
                    tc = rate['rate']
                    if is_usd: amount_mxn = round(amount_usd * tc, 2)
                    else: amount_usd = round(amount_mxn / tc, 2)
            except Exception: pass

        # Client name — look for "Nombre receptor:" in original text first, then no-space version
        m_client2 = _re.search(r'Nombre\s+receptor\s*:\s*([A-Z][A-Z0-9\s&,\.]+?)(?:\n|C.digo|emisi)', text, _re.I)
        if m_client2:
            client = m_client2.group(1).strip()
        else:
            # Fallback: no-space text — extract up to next field marker
            m_client = _re.search(r'Nombrereceptor\s*:\s*([A-Z][A-Z0-9&]+?)(?:emisi|C.digo|RFC)', text_ns, _re.I)
            client = m_client.group(1).strip() if m_client else 'CLIENTE MX'

        # RFC receptor
        m_rfc = _re.search(r'RFCreceptor[:\s]*([A-Z&Ñ]{3,4}\d{6}[A-Z0-9]{2,3})', text_ns, _re.I)
        if not m_rfc:
            m_rfc = _re.search(r'RFC\s+receptor[:\s]+([A-Z&Ñ]{3,4}\d{6}[A-Z0-9]{2,3})', text, _re.I)
        rfc = m_rfc.group(1).strip() if m_rfc else ''

        # Folio fiscal (UUID) — always present in CFDI
        m_folio = _re.search(r'Folio\s+fiscal[:\s]+([0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12})', text, _re.I)
        if not m_folio:
            m_folio = _re.search(r'([0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12})', text, _re.I)
        folio = m_folio.group(1).upper() if m_folio else ''

        # Invoice number — "Folio: 2" or "Serie: A Folio: 2"
        m_inv_num = _re.search(r'\bFolio[:\s]+(\d+)', text, _re.I)
        serie_m = _re.search(r'\bSerie[:\s]+([A-Z])\b', text, _re.I)
        serie = serie_m.group(1) if serie_m else ''
        inv_num = f'{serie}{m_inv_num.group(1)}' if m_inv_num else Path(path).stem

        # Description — text after "Descripción" label before Impuesto/Número
        m_desc = _re.search(r'Descripci[oó]n\s+(.+?)(?:Impuesto|N[uú]mero|$)', text, _re.I | _re.S)
        desc = ' '.join(m_desc.group(1).split())[:200] if m_desc else ''

        return {'year': yr, 'month': mo, 'invoice_date': inv_date, 'client': client,
                'rfc_receptor': rfc, 'description': desc, 'amount_mxn': amount_mxn,
                'tc_mxn_usd': tc, 'amount_usd': amount_usd,
                'invoice_number': inv_num, 'folio_fiscal': folio}
    except Exception as e:
        print(f'[CFDI MX parser] {path}: {e}')
        return None


def _parse_usd_amount(s):
    """Parse USD string with European or US number format.
    usd87.785,00 → 87785.00  (European: dot=thousands, comma=decimal)
    usd208,41    → 208.41    (European: comma=decimal only)
    usd87,785.00 → 87785.00  (US: comma=thousands, dot=decimal)
    """
    import re as _re
    s = s.lower().replace('usd', '').strip()
    if _re.match(r'^\d{1,3}(\.\d{3})+,\d{2}$', s):
        # European thousands.decimal format: 87.785,00
        s = s.replace('.', '').replace(',', '.')
    elif _re.match(r'^\d+,\d{1,2}$', s):
        # European comma-decimal only: 208,41
        s = s.replace(',', '.')
    elif ',' in s and '.' in s and s.rindex('.') > s.rindex(','):
        # US: 87,785.00
        s = s.replace(',', '')
    else:
        # Remove any remaining commas (thousands)
        s = s.replace(',', '')
    try:
        return float(s)
    except ValueError:
        return 0.0


def _parse_invoice_us(path):
    """Parse Data Quality USA LLC invoice PDF. Returns dict or None."""
    try:
        import pdfplumber, re as _re
        with pdfplumber.open(path) as pdf:
            text = '\n'.join(p.extract_text() or '' for p in pdf.pages)
        # Invoice number
        m_inv = _re.search(r'Invoice\s*#\s*(\d+)', text, _re.I)
        inv_num = m_inv.group(1) if m_inv else Path(path).stem
        # Date of issue — DD/MM/YYYY format
        m_date = _re.search(r'Date of Issue\s*[:\s]*(\d{1,2}/\d{1,2}/\d{4})', text, _re.I)
        if m_date:
            parts = m_date.group(1).split('/')
            inv_date = f'{parts[2]}-{int(parts[1]):02d}-{int(parts[0]):02d}'
        else:
            inv_date = '2026-01-01'
        yr, mo = int(inv_date[:4]), int(inv_date[5:7])
        # Billed To — client name (next line after "Billed To")
        m_client = _re.search(r'Billed To\s*\n(.+)', text, _re.I)
        client = m_client.group(1).strip() if m_client else 'CLIENT US'
        # Amount USD — parse all usd amounts and take the max (Subtotal/Total)
        raw_amounts = _re.findall(r'usd[\s]?[\d\.,]+', text.lower())
        amounts = [_parse_usd_amount(x) for x in raw_amounts]
        amount_usd = max(amounts) if amounts else 0
        # Description — "Licencia Merlin..." line
        m_desc = _re.search(r'(Licencia Merlin[^\n]+)', text, _re.I)
        if not m_desc:
            m_desc = _re.search(r'Descripci.n\s*\n(.+?)\n', text, _re.I)
        desc = m_desc.group(1).strip()[:200] if m_desc else ''
        return {'year': yr, 'month': mo, 'invoice_date': inv_date, 'client': client,
                'description': desc, 'amount_usd': amount_usd, 'invoice_number': inv_num}
    except Exception as e:
        print(f'[US Invoice parser] {path}: {e}')
        return None


def parse_sueldos_pdf(pdf_path):
    """Parse ASES salary PDF. Returns list of employee dicts with full concept detail."""
    try:
        import pdfplumber
    except ImportError:
        print('[WARN] pdfplumber not installed — pip install pdfplumber')
        return []

    if not os.path.exists(pdf_path):
        return []

    _SKIP = {
        'ASES CONSULTING S.A. (ASE)', 'Informe de Liquidación',
        'Liquidación Período Tipo de la Liquidación',
        'Nro.Legajo Apellido y Nombre Sector Calificación Personal Ingreso Egreso Categoria Básico/Jornal Lugar de Trabajo Mod. de Contratación',
        'Reg. Jubilatorio Clase de legajo Fecha de Nacimiento Estado Civil Domicilio Provincia CUIL Documento',
        'Codigo Concepto Unidades Importe Codigo Concepto Unidades Importe',
    }
    _PAGE_FOOTER = re.compile(r'^Página:\s*\d+\s*de\s*\d+$')
    _PERIOD_LINE = re.compile(r'^(Enero|Febrero|Marzo|Abril|Mayo|Junio|Julio|Agosto|Septiembre|Octubre|Noviembre|Diciembre)\s+\d{4}')
    _EMP_START   = re.compile(r'^(\d{1,3})\s+([A-ZÁÉÍÓÚÑÜ].{3,})')
    _HABERES     = re.compile(
        r'Haberes remunerativos:\s*([\d\.]+,\d{2})'
        r'.*?Haberes No remunerativos:\s*([\d\.]+,\d{2})'
        r'.*?Retenciones y descuentos:\s*([\d\.]+,\d{2})'
        r'.*?Neto:\s*([\d\.]+,\d{2})'
    )
    _GRAND_TOTAL = re.compile(
        r'Haberes remunerativos:\s*[\d\.]+,\d{2}'
        r'.*?Haberes No remunerativos:\s*[\d\.]+,\d{2}'
        r'.*?Retenciones y descuentos:\s*[\d\.]+,\d{2}'
        r'.*?Neto:\s*[\d\.]+,\d{2}\s*$'
    )
    _CUIL      = re.compile(r'(\d{2}-\d{6,9}-\d)')
    _AMOUNT_RE = re.compile(r'[\d\.]+,\d{2}')
    # Splits line by 4-digit concept codes followed by a capital letter
    _CODE_SPLIT = re.compile(r'(?<!\S)(\d{4})(?=\s+[A-ZÁÉÍÓÚÑÜ/])')
    # Sector keyword → area code (more specific keywords first)
    _SECTOR_MAP = [
        ('PROG / SERV',      'BA'),
        ('IMPLEMENTACION',   'BA'),
        ('GERENTE DE ADMIN', 'ADM'),
        ('DIRECTOR',         'DIR'),
        ('GERENTE',          'ADM'),
        ('ADMINISTRACION',   'ADM'),
        ('RRHH',             'ADM'),
        ('VENTAS',           'COM'),
        ('MARKETING',        'COM'),
        ('SISTEMAS',         'INF'),
        ('INFORMATICA',      'INF'),
        ('SOPORTE',          'SOP'),
    ]
    _PROVS = (
        'Capital Federal', 'Buenos Aires', 'San Luis', 'Córdoba', 'Mendoza',
        'Santa Fe', 'Tucumán', 'Corrientes', 'Entre Ríos', 'Chaco', 'Neuquén',
        'Jujuy', 'Salta', 'Misiones', 'Santiago del Estero', 'La Rioja',
        'San Juan', 'La Pampa', 'Catamarca', 'Formosa', 'Río Negro',
        'Santa Cruz', 'Chubut', 'Tierra del Fuego',
    )
    _CIVIL = re.compile(
        r'(Soltero|Soltera|Casado|Casada|Divorciado|Divorciada|Viudo|Viuda|SIN ESTADO CIVIL ASOCIADO)',
        re.I
    )
    _DATE = re.compile(r'\d{2}/\d{2}/\d{4}')

    def _ard(s):
        if not s or s == '00/00/0000': return ''
        p = s.split('/')
        return f'{p[2]}-{p[1]}-{p[0]}' if len(p) == 3 else ''

    def _parse_concept_line(ln, concepts):
        """Extract all concept code→amount pairs (handles 2-column PDF layout).
        Last number in each block = importe."""
        parts = _CODE_SPLIT.split(ln)
        i = 1
        while i < len(parts) - 1:
            code = parts[i]
            rest = parts[i + 1]
            amounts = _AMOUNT_RE.findall(rest)
            if amounts:
                concepts[code] = concepts.get(code, 0) + _ars(amounts[-1])
            i += 2

    try:
        lines = []
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                txt = page.extract_text() or ''
                for ln in txt.split('\n'):
                    s = ln.strip()
                    if not s or s in _SKIP:
                        continue
                    if _PAGE_FOOTER.match(s) or _PERIOD_LINE.match(s):
                        continue
                    lines.append(s)
    except Exception as e:
        print(f'[WARN] parse_sueldos_pdf open: {e}')
        return []

    employees = []
    i = 0

    while i < len(lines):
        line = lines[i]

        # Grand total line at end — skip
        if _GRAND_TOTAL.match(line):
            i += 1
            continue

        m = _EMP_START.match(line)
        if not m:
            i += 1
            continue

        legajo = m.group(1)

        # ── Name + sector from header line ───────────────────────────────
        rest   = m.group(2)
        date_m = _DATE.search(rest)
        name_chunk    = rest[:date_m.start()].strip() if date_m else rest.strip()
        fecha_ingreso = _ard(date_m.group()) if date_m else ''

        cut = len(name_chunk)
        sector_area = ''
        for kw, area_code in _SECTOR_MAP:
            idx = name_chunk.upper().find(kw.upper())
            if 0 < idx < cut:
                cut = idx
                sector_area = area_code
        name = name_chunk[:cut].strip().rstrip(',').strip()

        # ── REPARTO line ─────────────────────────────────────────────────
        domicilio = cuil = fecha_nac = estado_civil = ''
        if i + 1 < len(lines) and lines[i + 1].startswith('REPARTO'):
            info = lines[i + 1]
            cm = _CUIL.search(info)
            if cm: cuil = cm.group(1)
            dates_info = _DATE.findall(info)
            if dates_info: fecha_nac = dates_info[0]
            civ_m = _CIVIL.search(info)
            if civ_m:
                estado_civil = civ_m.group(1)
                after_civil  = info[civ_m.end():].strip()
                for prov in _PROVS:
                    pi = after_civil.find(prov)
                    if pi > 0:
                        domicilio = after_civil[:pi].strip().rstrip(',').strip()
                        break
                if not domicilio and cuil:
                    ci = after_civil.find(cuil)
                    if ci > 0: domicilio = after_civil[:ci].strip()

        # ── Concept lines → summary ───────────────────────────────────────
        concepts = {}
        summary  = None
        j = i + 2

        while j < len(lines):
            ln = lines[j]

            hm = _HABERES.match(ln)
            if hm:
                summary = {
                    'bruto':       _ars(hm.group(1)),
                    'no_rem':      _ars(hm.group(2)),
                    'retenciones': _ars(hm.group(3)),
                    'neto':        _ars(hm.group(4)),
                }
                j += 1
                break

            if _GRAND_TOTAL.match(ln):
                break
            if _EMP_START.match(ln) and not ln.startswith('0'):
                break

            _parse_concept_line(ln, concepts)
            j += 1

        i = j

        if not summary:
            bruto  = sum(concepts.get(c, 0) for c in ('0201','0208','0245','0246'))
            no_rem = concepts.get('0222', 0)
            ret    = sum(v for k, v in concepts.items() if k.startswith('04') or k == '0460')
            summary = {'bruto': bruto, 'no_rem': no_rem, 'retenciones': ret,
                       'neto': bruto + no_rem - ret}

        if summary.get('bruto', 0) > 0 or summary.get('no_rem', 0) > 0:
            employees.append({
                'legajo':           legajo,
                'name':             name,
                'area':             sector_area,
                'domicilio':        domicilio,
                'cuil':             cuil,
                'fecha_nacimiento': fecha_nac,
                'fecha_ingreso':    fecha_ingreso,
                'estado_civil':     estado_civil,
                'bruto':            summary['bruto'],
                'no_rem':           summary.get('no_rem', 0),
                'retenciones':      summary.get('retenciones', 0),
                'sac':              concepts.get('0248', 0),
                'vac':              concepts.get('0247', 0),
                'neto':             summary.get('neto', 0),
                'concepts':         concepts,
            })

    return employees


def parse_sueldos_detail(account_code, year, month_idx):
    """Return salary entries for given account/month from salary_details DB."""
    month = month_idx + 1
    try:
        con = db.connect()
        rows = con.execute(
            """SELECT employee_name, amount_bruto, amount_no_rem, amount_sac, amount_vac,
                      amount_total, concepts_json
               FROM salary_details
               WHERE account_code=? AND year=? AND month=? AND country_code='AR'
               ORDER BY amount_total DESC""",
            (account_code, str(year), month)
        ).fetchall()
        con.close()
        result = []
        for r in rows:
            concepts = None
            try: concepts = json.loads(r['concepts_json'] or '{}')
            except Exception: pass
            result.append({
                'name':    r['employee_name'],
                'bruto':   r['amount_bruto']  or 0,
                'no_rem':  r['amount_no_rem'] or 0,
                'sac':     r['amount_sac']    or 0,
                'vac':     r['amount_vac']    or 0,
                'total':   r['amount_total']  or 0,
                'concepts': concepts,
            })
        return result
    except Exception as e:
        print(f'[WARN] parse_sueldos_detail DB: {e}')
        return []

    if not emps:
        return []

    con = db.connect()
    result = []
    for emp in emps:
        row = con.execute(
            "SELECT sd.account_code FROM salary_details sd"
            " JOIN salary_employees se ON se.employee_name=sd.employee_name AND se.country_code=sd.country_code"
            " WHERE (se.legajo=? OR sd.employee_name LIKE ?)"
            " ORDER BY sd.year DESC, sd.month DESC LIMIT 1",
            (emp.get('legajo', ''), f"%{emp.get('legajo', '')}%")
        ).fetchone()
        ac = row['account_code'] if row else _AREA_ACCOUNT.get('', '4.2.1/02/01')
        if ac == account_code:
            result.append({
                'name': emp.get('name', ''), 'bruto': emp['bruto'],
                'no_rem': emp['no_rem'], 'sac': emp['sac'],
                'vac': emp['vac'], 'total': emp['neto'], 'concepts': None,
            })
    con.close()
    return result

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

        # Column layout (PPTO-2026-AR.xlsx current format):
        # Row 1: Title
        # Row 2: Month headers (ENE at col 4, FEB at col 6 …)
        # Row 3: TC Oficial presupuestado (same even columns as ARS)
        # Row 4: Sub-headers "Pesos | Dolares" per month
        # Row 5: 4.1.0/00/00  INGRESOS total
        # Row 6+: Detail accounts
        # Each month occupies 2 columns: ARS (even) + USD (odd)
        # ENE:4-5, FEB:6-7, MAR:8-9, ABR:10-11, MAY:12-13, JUN:14-15
        # JUL:16-17, AGO:18-19, SET:20-21, OCT:22-23, NOV:24-25, DIC:26-27
        # Total PPTO 2026: ARS=col28, USD=col29
        ppto_ars_cols = [4,  6,  8, 10, 12, 14, 16, 18, 20, 22, 24, 26]
        ppto_usd_cols = [5,  7,  9, 11, 13, 15, 17, 19, 21, 23, 25, 27]
        tc_cols       = [4,  6,  8, 10, 12, 14, 16, 18, 20, 22, 24, 26]  # same as ARS cols
        tot_usd_col   = 29  # Total PPTO 2026 USD column

        # Exchange rates from row 3 (TC Oficial presupuestado)
        for m, c in enumerate(tc_cols):
            rv = ws.cell(row=3, column=c).value
            result['rates_2026'][m] = safe_float(rv, RATE_2026_FALLBACK)
        print(f"  [Excel TC] ENE={result['rates_2026'][0]:.0f} … DIC={result['rates_2026'][11]:.0f}")

        # Ingresos ppto USD (row 5 = 4.1.0/00/00 total income)
        for m, c in enumerate(ppto_usd_cols):
            result['ingresos'][m] = safe_float(ws.cell(row=5, column=c).value)

        # Area definitions: (total_row, area_idx, sub_rows_range)
        # Row 9:  4.2.1/01/00 Implementación  (detail rows 10-16)
        # Row 17: 4.2.1/02/00 I&D              (detail rows 18-23)
        # Row 24: 4.2.1/03/00 Administración   (detail rows 25-40)
        # Row 41: 4.2.1/04/00 Comercialización (detail rows 42-48)
        # Row 49: 4.2.1/05/00 Financieros      (detail rows 50-53)
        # Row 54: 4.2.1/07/00 Impuestos        (detail rows 55-59)
        area_def = [
            ( 9, 0, range(10, 17)),   # Implementación
            (17, 1, range(18, 24)),   # I&D
            (24, 2, range(25, 41)),   # Administración
            (41, 3, range(42, 49)),   # Comercialización
            (49, 4, range(50, 54)),   # Financieros
            (54, 5, range(55, 60)),   # Impuestos
        ]

        def cell_usd(r, c):
            v = ws.cell(row=r, column=c).value
            if v is None or (isinstance(v, str) and v.startswith('#')): return None
            return safe_float(v)

        # Gastos ppto USD: use area total row, fallback to summing sub-rows on #REF!
        for m, c in enumerate(ppto_usd_cols):
            total_gas = 0.0
            for area_row, _, subs in area_def:
                v = cell_usd(area_row, c)
                if v is None:
                    v = sum(safe_float(ws.cell(row=sr, column=c).value) for sr in subs)
                total_gas += v
            result['gastos'][m] = total_gas

        result['resultado'] = [i - g for i, g in zip(result['ingresos'], result['gastos'])]

        # Area yearly totals for donut chart (USD total column)
        for area_row, area_idx, subs in area_def:
            v = cell_usd(area_row, tot_usd_col)
            if v is None:
                v = sum(safe_float(ws.cell(row=sr, column=tot_usd_col).value) for sr in subs)
            result['areas'][area_idx] = abs(v)

        # Detail rows for breakdown (from row 6 = first detail account)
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

def _build_us26_ing():
    """Monthly USD income for EEUU 2026 from us_license_sales table."""
    con = db.connect()
    rows = con.execute(
        'SELECT month, SUM(amount_usd) AS total FROM us_license_sales WHERE year=2026 GROUP BY month'
    ).fetchall()
    con.close()
    arr = [0.0] * 12
    for r in rows:
        arr[r['month'] - 1] = r['total'] or 0.0
    return arr

def _build_us26_det():
    """Details dict for EEUU 2026 income, one entry per client/description."""
    con = db.connect()
    rows = con.execute(
        'SELECT month, client, description, amount_usd FROM us_license_sales WHERE year=2026 ORDER BY month'
    ).fetchall()
    con.close()
    if not rows:
        return {}
    vals = [0.0] * 12
    for r in rows:
        vals[r['month'] - 1] += r['amount_usd'] or 0.0
    return {'00_1': {'license_sales_us': {
        'name': 'Ventas de Licencias', 'name_en': 'License Sales', 'vals_ars': vals
    }}}

def _merlin_analytics(year, entity=None):
    con = db.connect()
    ent_filter = 'AND s.entity=?' if entity else ''
    ent_args   = (entity,) if entity else ()
    rows = con.execute(f'''
        SELECT s.id, s.year, s.month, s.invoice_date, s.entity,
               s.product_type, s.description, s.currency,
               s.amount_local, s.invoice_number, s.is_recurring,
               s.client_id, c.name AS client_name, c.country_code AS client_country,
               c.industry, c.segment,
               CASE
                   WHEN s.currency='ARS' AND e.rate IS NOT NULL AND e.rate > 0
                   THEN ROUND(s.amount_local / e.rate)
                   ELSE s.amount_usd
               END AS amount_usd
        FROM merlin_sales s
        JOIN merlin_clients c ON c.id = s.client_id
        LEFT JOIN exchange_rates e ON e.currency_from='ARS' AND e.currency_to='USD'
            AND e.year=s.year AND e.month=s.month
        WHERE s.year=? {ent_filter} ORDER BY s.month, s.id
    ''', (year,) + ent_args).fetchall()
    prev_rows = con.execute(f'''
        SELECT s.month,
               SUM(CASE WHEN s.currency='ARS' AND e.rate IS NOT NULL AND e.rate > 0
                        THEN ROUND(s.amount_local / e.rate)
                        ELSE s.amount_usd END) AS t
        FROM merlin_sales s
        LEFT JOIN exchange_rates e ON e.currency_from='ARS' AND e.currency_to='USD'
            AND e.year=s.year AND e.month=s.month
        WHERE s.year=? {ent_filter} GROUP BY s.month
    ''', (year - 1,) + ent_args).fetchall()
    clients_all = con.execute('SELECT id, name, country_code, industry, segment, is_active FROM merlin_clients ORDER BY name').fetchall()
    prev_client_rev = {r['client_id']: r['rev'] for r in con.execute(f'''
        SELECT s.client_id,
               SUM(CASE WHEN s.currency='ARS' AND e.rate IS NOT NULL AND e.rate > 0
                        THEN ROUND(s.amount_local / e.rate) ELSE s.amount_usd END) AS rev
        FROM merlin_sales s
        LEFT JOIN exchange_rates e ON e.currency_from='ARS' AND e.currency_to='USD'
            AND e.year=s.year AND e.month=s.month
        WHERE s.year=? {ent_filter} AND s.is_recurring=1
        GROUP BY s.client_id
    ''', (year - 1,) + ent_args).fetchall()}
    con.close()

    prev_monthly = {r['month']: r['t'] or 0 for r in prev_rows}
    EMPTY = {'total_ytd':0,'mrr':0,'arr':0,'active_clients':0,'retention_rate':0,
             'recurring_pct':0,'avg_ticket':0,'mom_growth':0,'total_sales':0,'annual_nrr':None}

    if not rows:
        return {
            'year': year, 'kpis': EMPTY,
            'monthly': [{'month':m,'total':0,'recurring':0,'one_time':0,'clients':0,'prev_year':prev_monthly.get(m,0)} for m in range(1,13)],
            'by_client':[], 'by_industry':[], 'by_product':[], 'by_entity':[],
            'heatmap':{}, 'concentration':{'top1_pct':0,'top3_pct':0,'top5_pct':0},
            'recurrence':[], 'nrr_monthly':[],
            'clients_list':[dict(c) for c in clients_all],
        }

    total_ytd  = sum(r['amount_usd'] for r in rows)
    recurring  = sum(r['amount_usd'] for r in rows if r['is_recurring'])
    rec_pct    = round(recurring / total_ytd * 100, 1) if total_ytd else 0

    # Monthly buckets
    mbkt = {}
    for r in rows:
        m = r['month']
        if m not in mbkt:
            mbkt[m] = {'total':0,'recurring':0,'one_time':0,'clients':set()}
        mbkt[m]['total']    += r['amount_usd']
        mbkt[m]['recurring' if r['is_recurring'] else 'one_time'] += r['amount_usd']
        mbkt[m]['clients'].add(r['client_id'])
    monthly = [{'month':m,'total':round(mbkt[m]['total'],2) if m in mbkt else 0,
                'recurring':round(mbkt[m]['recurring'],2) if m in mbkt else 0,
                'one_time':round(mbkt[m]['one_time'],2) if m in mbkt else 0,
                'clients':len(mbkt[m]['clients']) if m in mbkt else 0,
                'prev_year':round(prev_monthly.get(m,0),2)} for m in range(1,13)]

    months_w = [m for m in monthly if m['total'] > 0]
    mrr = months_w[-1]['total'] if months_w else 0
    mom_growth = 0
    if len(months_w) >= 2:
        last, prev = months_w[-1]['total'], months_w[-2]['total']
        mom_growth = round((last - prev) / prev * 100, 1) if prev else 0

    # Retention: % clients from month N still in month N+1
    ret_rates = []
    for i in range(len(months_w) - 1):
        m1, m2 = months_w[i]['month'], months_w[i+1]['month']
        c1 = {r['client_id'] for r in rows if r['month'] == m1}
        c2 = {r['client_id'] for r in rows if r['month'] == m2}
        if c1:
            ret_rates.append(len(c1 & c2) / len(c1) * 100)
    retention = round(sum(ret_rates) / len(ret_rates), 1) if ret_rates else 100.0

    # By client
    cbkt = {}
    for r in rows:
        cid = r['client_id']
        if cid not in cbkt:
            cbkt[cid] = {'client_id':cid,'client_name':r['client_name'],
                         'client_country':r['client_country'],'industry':r['industry'],
                         'segment':r['segment'],'total':0,'total_ars':0,'months':set(),'cnt':0}
        cbkt[cid]['total']     += r['amount_usd']
        cbkt[cid]['total_ars'] += (r['amount_local'] or 0)
        cbkt[cid]['months'].add(r['month'])
        cbkt[cid]['cnt']   += 1
    by_client = []
    for d in sorted(cbkt.values(), key=lambda x: -x['total']):
        by_client.append({'client_id':d['client_id'],'client_name':d['client_name'],
            'client_country':d['client_country'],'industry':d['industry'],'segment':d['segment'],
            'total':round(d['total'],2),'total_ars':round(d['total_ars'],2),
            'pct':round(d['total']/total_ytd*100,1) if total_ytd else 0,
            'months_active':len(d['months']),'avg_ticket':round(d['total']/d['cnt'],2),
            'sales_count':d['cnt'],'first_month':min(d['months']),'last_month':max(d['months'])})

    # By industry / product / entity
    def _group(key_fn):
        g = {}
        for r in rows:
            k = key_fn(r) or 'other'
            g[k] = g.get(k,0) + r['amount_usd']
        return [{'key':k,'total':round(v,2),'pct':round(v/total_ytd*100,1) if total_ytd else 0}
                for k,v in sorted(g.items(), key=lambda x:-x[1])]
    by_industry = _group(lambda r: r['industry'])
    by_product  = _group(lambda r: r['product_type'])
    by_entity   = _group(lambda r: r['entity'])

    # Heatmap client_id → month → amount
    heatmap = {}
    for r in rows:
        cid, m = str(r['client_id']), str(r['month'])
        if cid not in heatmap: heatmap[cid] = {}
        heatmap[cid][m] = round(heatmap[cid].get(m,0) + r['amount_usd'], 2)

    # Concentration
    top = [d['total'] for d in by_client]
    t1  = sum(top[:1]); t3 = sum(top[:3]); t5 = sum(top[:5])
    concentration = {'top1_pct':round(t1/total_ytd*100,1) if total_ytd else 0,
                     'top3_pct':round(t3/total_ytd*100,1) if total_ytd else 0,
                     'top5_pct':round(t5/total_ytd*100,1) if total_ytd else 0}

    # Recurrence per month (new / retained / churned)
    recurrence, prev_c = [], set()
    for m in sorted(mbkt.keys()):
        curr = {r['client_id'] for r in rows if r['month'] == m}
        new_c  = curr - prev_c
        ret_c  = curr & prev_c if prev_c else set()
        churn  = prev_c - curr if prev_c else set()
        recurrence.append({'month':m,'new':len(new_c),'retained':len(ret_c),
                           'churned':len(churn),'total':len(curr)})
        prev_c = curr

    # ── NRR ───────────────────────────────────────────────────────────────────
    rec_rows = [r for r in rows if r['is_recurring']]
    cm_rev = {}  # {client_id: {month: amount_usd}}
    for r in rec_rows:
        cid, m = r['client_id'], r['month']
        if cid not in cm_rev: cm_rev[cid] = {}
        cm_rev[cid][m] = cm_rev[cid].get(m, 0) + r['amount_usd']

    # Annual NRR: cohort = clients with recurring rev in year-1
    cohort_ids   = set(prev_client_rev.keys())
    starting_rev = sum(prev_client_rev.values())
    ending_rev   = sum(sum(cm_rev.get(cid, {}).values()) for cid in cohort_ids)
    annual_nrr   = round(ending_rev / starting_rev * 100, 1) if starting_rev > 0 else None

    # Monthly NRR (MoM cohort)
    nrr_monthly = []
    active_months = sorted(mbkt.keys())
    for i in range(1, len(active_months)):
        m, prev_m = active_months[i], active_months[i - 1]
        cohort = {cid for cid in cm_rev if cm_rev[cid].get(prev_m, 0) > 0}
        start  = sum(cm_rev[cid].get(prev_m, 0) for cid in cohort)
        if start == 0: continue
        end        = sum(cm_rev[cid].get(m, 0) for cid in cohort)
        expansion  = sum(max(0, cm_rev[cid].get(m, 0) - cm_rev[cid].get(prev_m, 0)) for cid in cohort)
        contraction= sum(max(0, cm_rev[cid].get(prev_m, 0) - cm_rev[cid].get(m, 0))
                         for cid in cohort if cm_rev[cid].get(m, 0) > 0)
        churn      = sum(cm_rev[cid].get(prev_m, 0) for cid in cohort if cm_rev[cid].get(m, 0) == 0)
        nrr_monthly.append({
            'month': m, 'starting_mrr': round(start, 2), 'ending_mrr': round(end, 2),
            'expansion': round(expansion, 2), 'contraction': round(contraction, 2),
            'churn': round(churn, 2), 'nrr_pct': round(end / start * 100, 1),
        })

    return {
        'year': year,
        'kpis': {'total_ytd':round(total_ytd,2),'mrr':round(mrr,2),'arr':round(mrr*12,2),
                 'active_clients':len(cbkt),'retention_rate':retention,'recurring_pct':rec_pct,
                 'avg_ticket':round(total_ytd/len(rows),2) if rows else 0,
                 'mom_growth':mom_growth,'total_sales':len(rows),'annual_nrr':annual_nrr},
        'monthly':monthly,'by_client':by_client,'by_industry':by_industry,
        'by_product':by_product,'by_entity':by_entity,'heatmap':heatmap,
        'concentration':concentration,'recurrence':recurrence,
        'nrr_monthly':nrr_monthly,
        'clients_list':[dict(c) for c in clients_all],
    }


def _fetch_cct_tope(cct_code):
    """Scrape tope indemnizatorio vigente para el CCT indicado.
    Intenta múltiples fuentes públicas con urllib (sin dependencias externas).
    Retorna dict con {tope, fuente, url, fecha} o {message, url} si falla.
    """
    import urllib.request as _ur
    import re as _re
    from html.parser import HTMLParser as _HP
    from datetime import datetime as _dt

    # Mapa: código → (nombre, lista de estrategias de scraping)
    CCT_CONFIG = {
        '130_75': {
            'nombre': 'Empleados de Comercio (CCT 130/75)',
            'fuente_manual': 'https://www.faecys.org.ar/escala-salarial/',
            'estrategias': [_cct_scrape_faecys, _cct_scrape_boletinoficial_130],
        },
        'usdra': {
            'nombre': 'Sistemas y Datos — USDRA (CCT 1115/10)',
            'fuente_manual': 'https://usdra.com.ar/tabla-salarial/',
            'estrategias': [_cct_scrape_usdra],
        },
        'smata': {
            'nombre': 'SMATA (CCT 260/75)',
            'fuente_manual': 'https://www.smata.org.ar/convenios',
            'estrategias': [_cct_scrape_smata],
        },
        'bancario': {
            'nombre': 'Bancario (CCT 18/75)',
            'fuente_manual': 'https://www.abappra.com.ar/convenio-colectivo',
            'estrategias': [_cct_scrape_bancario],
        },
        'uom': {
            'nombre': 'Metalúrgico UOM',
            'fuente_manual': 'https://www.uom.org.ar/noticias/escalas-salariales',
            'estrategias': [_cct_scrape_uom],
        },
        'SOESGYPE': {
            'nombre': 'Seguros SOESGYPE (CCT 189/75)',
            'fuente_manual': 'https://www.aacs.org.ar/convenio-colectivo',
            'estrategias': [_cct_scrape_soesgype],
        },
    }

    cfg = CCT_CONFIG.get(cct_code)
    if not cfg:
        return {'message': f'CCT "{cct_code}" no configurado.', 'url': ''}

    last_error = None
    for estrategia in cfg['estrategias']:
        try:
            result = estrategia()
            if result and result.get('tope'):
                result['fuente'] = cfg['nombre']
                result['fecha']  = _dt.now().strftime('%d/%m/%Y %H:%M')
                return result
        except Exception as e:
            last_error = str(e)

    return {
        'message': (f'No se pudo obtener el tope automáticamente para {cfg["nombre"]}. '
                    f'Consultá la fuente oficial o ingresalo manualmente.'),
        'url': cfg['fuente_manual'],
    }


def _cct_http(url, timeout=12):
    """GET simple con user-agent genérico. Retorna HTML como str."""
    import urllib.request as _ur
    req = _ur.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'text/html,application/xhtml+xml,*/*',
        'Accept-Language': 'es-AR,es;q=0.9',
    })
    with _ur.urlopen(req, timeout=timeout) as r:
        charset = 'utf-8'
        ct = r.headers.get_content_charset()
        if ct: charset = ct
        return r.read().decode(charset, errors='replace'), r.geturl()


def _extract_ars_amounts(html, min_val=500_000, max_val=50_000_000):
    """Extrae números ARS del HTML que estén en rango de tope indemnizatorio plausible."""
    import re
    # Busca patrones como: $ 1.234.567 o 1.234.567 o 1234567
    patterns = [
        r'\$\s*([\d]{1,3}(?:[.,\s][\d]{3})+)',  # $ 1.234.567
        r'([\d]{1,3}(?:\.[\d]{3}){2,})',          # 1.234.567
    ]
    candidates = []
    for p in patterns:
        for m in re.finditer(p, html):
            raw = m.group(1).replace('.', '').replace(',', '').replace(' ', '')
            try:
                v = float(raw)
                if min_val <= v <= max_val:
                    candidates.append(v)
            except ValueError:
                pass
    return candidates


def _cct_scrape_faecys():
    """Empleados de Comercio — FAECYS escala salarial."""
    html, final_url = _cct_http('https://www.faecys.org.ar/escala-salarial/')
    # Busca "tope" o "indemnizatori" cerca de un número
    import re
    ctx = re.findall(r'(?:tope|indemnizatori).{0,200}', html, re.I)
    for block in ctx:
        amounts = _extract_ars_amounts(block)
        if amounts:
            return {'tope': max(amounts), 'url': final_url}
    # Fallback: mayor número en rango plausible de tope
    amounts = _extract_ars_amounts(html)
    if amounts:
        return {'tope': max(amounts), 'url': final_url}
    return None


def _cct_scrape_boletinoficial_130():
    """Boletín Oficial — busca última resolución de tope CCT 130/75."""
    import json, urllib.request as _ur, urllib.parse
    payload = json.dumps({
        'terminoBusqueda': 'tope indemnizatorio empleados comercio',
        'jurisdiccion': 0, 'rubro': 0,
        'numeroBoletin': '', 'anio': 0,
        'pagina': 1, 'cantidadPorPagina': 5,
    }).encode()
    req = _ur.Request(
        'https://www.boletinoficial.gob.ar/busquedaAvanzada/buscar',
        data=payload,
        headers={'Content-Type': 'application/json', 'Accept': 'application/json',
                 'User-Agent': 'Mozilla/5.0'},
        method='POST'
    )
    with _ur.urlopen(req, timeout=15) as r:
        data = json.loads(r.read())
    # Intenta extraer número de la primera resolución encontrada
    results = data.get('avisos', []) or data.get('resultados', [])
    for item in results:
        text = str(item.get('titulo', '')) + ' ' + str(item.get('texto', ''))
        amounts = _extract_ars_amounts(text, min_val=500_000)
        if amounts:
            return {'tope': max(amounts), 'url': 'https://www.boletinoficial.gob.ar'}
    return None


def _cct_scrape_usdra():
    html, url = _cct_http('https://usdra.com.ar/tabla-salarial/')
    import re
    ctx = re.findall(r'(?:tope|indemnizatori|máximo).{0,300}', html, re.I)
    for block in ctx:
        amounts = _extract_ars_amounts(block)
        if amounts:
            return {'tope': max(amounts), 'url': url}
    amounts = _extract_ars_amounts(html)
    return {'tope': max(amounts), 'url': url} if amounts else None


def _cct_scrape_smata():
    html, url = _cct_http('https://www.smata.org.ar/convenios')
    amounts = _extract_ars_amounts(html)
    return {'tope': max(amounts), 'url': url} if amounts else None


def _cct_scrape_bancario():
    html, url = _cct_http('https://www.abappra.com.ar/convenio-colectivo')
    amounts = _extract_ars_amounts(html)
    return {'tope': max(amounts), 'url': url} if amounts else None


def _cct_scrape_uom():
    html, url = _cct_http('https://www.uom.org.ar/noticias/escalas-salariales')
    amounts = _extract_ars_amounts(html)
    return {'tope': max(amounts), 'url': url} if amounts else None


def _cct_scrape_soesgype():
    html, url = _cct_http('https://www.aacs.org.ar/convenio-colectivo')
    amounts = _extract_ars_amounts(html)
    return {'tope': max(amounts), 'url': url} if amounts else None


_DEFAULT_ETL_RULES = [
    {"id": "rule-espba001", "name": "ESPBA S.A — I&D → Comercialización",
     "country": "AR", "provider_keyword": "ESPBA", "from_account": "4.2.1/02/26",
     "from_name": "Honorarios - I & D", "to_name": "", "to_account": "", "years": "all",
     "active": True, "rule_type": "reclassify",
     "destinations": [{"account": "4.2.1/04/06", "name": "Honorarios - Comercialización", "pct": 50},
                      {"account": "4.2.1/03/04", "name": "Honorarios - Administración", "pct": 50}]},
    {"id": "rule-afe76647", "name": "Latin Medios - Oficina",
     "country": "AR", "provider_keyword": "LATINMEDIOS.COM S.A.",
     "from_account": "4.2.1/04/06", "to_account": "4.2.1/03/12",
     "from_name": "Honorarios - Comercialización", "to_name": "Alquiler - Administración",
     "years": "all", "active": True, "destinations": None},
    {"id": "rule-278c6818", "name": "Cambio de Signo - LEC",
     "country": "AR", "provider_keyword": "", "from_account": "4.1.2/04/00",
     "from_name": "Ganancia por LEC", "to_name": "", "to_account": "",
     "years": "all", "active": True, "destinations": None,
     "rule_type": "negate_sign", "created_at": "2026-07-30"},
]

def _load_transform_rules():
    """Load ETL rules from DB (primary) with fallback to JSON file, then to defaults."""
    try:
        con = db.connect()
        rows = con.execute(
            'SELECT rule_json FROM transform_rules ORDER BY sort_order, id'
        ).fetchall()
        if rows:
            return [json.loads(r[0]) for r in rows]
    except Exception as e:
        print(f'[ETL] load from DB failed: {e}')
    # Fallback: JSON file (legacy / local dev)
    if TRANSFORM_RULES_PATH.exists():
        try:
            with open(TRANSFORM_RULES_PATH, 'r', encoding='utf-8') as f:
                rules = json.load(f)
            if rules:
                _save_transform_rules(rules)
                print(f'[ETL] migrated {len(rules)} rules from JSON to DB')
            return rules
        except Exception:
            pass
    # Seed defaults if DB table is empty and no JSON (first run in Cloud Run)
    _save_transform_rules(_DEFAULT_ETL_RULES)
    print(f'[ETL] seeded {len(_DEFAULT_ETL_RULES)} default ETL rules into DB')
    return _DEFAULT_ETL_RULES

def _save_transform_rules(rules):
    """Persist ETL rules to DB and keep JSON file in sync for local dev."""
    try:
        con = db.connect()
        con.execute('DELETE FROM transform_rules')
        for i, rule in enumerate(rules):
            con.execute(
                'INSERT OR REPLACE INTO transform_rules(id, rule_json, sort_order) VALUES(?,?,?)',
                (rule.get('id', f'rule-{i}'), json.dumps(rule, ensure_ascii=False), i)
            )
        con.commit()
    except Exception as e:
        print(f'[ETL] save to DB failed: {e}')
    # Also keep the JSON file updated for local dev
    try:
        TRANSFORM_RULES_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(TRANSFORM_RULES_PATH, 'w', encoding='utf-8') as f:
            json.dump(rules, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

_ALL_MODULES = [
    {'id': 'eerr',         'label': 'Estado de Resultados', 'group': 'Módulos',      'icon': '📊'},
    {'id': 'presupuesto',  'label': 'Presupuesto',           'group': 'Módulos',      'icon': '📋'},
    {'id': 'salarios',     'label': 'Gestión del Talento',   'group': 'Módulos',      'icon': '💰'},
    {'id': 'ventas',       'label': 'Ventas Merlin',         'group': 'Módulos',      'icon': '📈'},
    {'id': 'latam',        'label': 'Mercado LATAM',         'group': 'Módulos',      'icon': '🌎'},
    {'id': 'valuation',    'label': 'EBITDA & Valorización', 'group': 'Módulos',      'icon': '💼'},
    {'id': 'consolidado26','label': '2026 — Consolidado',    'group': 'Holding',      'icon': '🌐'},
    {'id': 'consolidado25','label': '2025 — Consolidado',    'group': 'Holding',      'icon': '🌐'},
    {'id': 'hist',         'label': 'P&L Histórico',         'group': 'Holding',      'icon': '📊'},
    {'id': 'ppto2026',     'label': 'Presupuesto 2026',      'group': 'Holding',      'icon': '📋'},
    {'id': 'etl',          'label': 'Reglas ETL',            'group': 'Holding',      'icon': '⚙'},
    {'id': 'teaser',       'label': 'Investment Teaser',     'group': 'Inversores',   'icon': '📑'},
    {'id': 'dataroom',     'label': 'Data Room',             'group': 'Inversores',   'icon': '🔒'},
    {'id': 'audit',        'label': 'Auditoría P&L',         'group': 'Auditoría',    'icon': '🔍'},
]

_ALL_ROLES = ['superadmin', 'admin', 'user']

def _load_modules_config(user_role=None, user_id=None):
    """Return list of modules visible to the given user/role.
    If user_role is None, return full config (for admin ABM).
    """
    cfg = {}
    try:
        con = db.connect()
        row = con.execute("SELECT value FROM app_config WHERE key='modules_config'").fetchone()
        if row:
            saved = json.loads(row['value'])
            for mid, v in saved.items():
                # Migrate old bool format to new dict format
                if isinstance(v, (bool, int)):
                    cfg[mid] = {'roles': _ALL_ROLES if v else [], 'users': []}
                else:
                    cfg[mid] = v
    except Exception as e:
        print(f'[modules] load failed: {e}')

    result = []
    for m in _ALL_MODULES:
        mcfg = cfg.get(m['id'], {'roles': _ALL_ROLES, 'users': []})
        allowed_roles = mcfg.get('roles', _ALL_ROLES)
        allowed_users = [int(u) for u in mcfg.get('users', []) if str(u).isdigit()]

        if user_role is None:
            # Admin view: return full config without filtering
            enabled = True
        elif user_role == 'superadmin':
            enabled = True
        else:
            enabled = (user_role in allowed_roles) or (user_id in allowed_users)

        result.append({**m, 'enabled': enabled, 'roles': allowed_roles, 'users': allowed_users})
    return result

def _module_allowed(module_id: str, user_role: str, user_id) -> bool:
    """Return True if the given user/role may access this module."""
    if user_role == 'superadmin':
        return True
    mods = _load_modules_config(user_role=user_role, user_id=user_id)
    for m in mods:
        if m['id'] == module_id:
            return m.get('enabled', False)
    return False

def _save_modules_config(config_map):
    """Persist {module_id: {roles, users}} map to app_config DB."""
    try:
        con = db.connect()
        con.execute(
            "INSERT OR REPLACE INTO app_config(key, value, updated_at) VALUES('modules_config',?,strftime('%Y-%m-%dT%H:%M:%S','now'))",
            (json.dumps(config_map, ensure_ascii=False),)
        )
        con.commit()
    except Exception as e:
        print(f'[modules] save failed: {e}')

def _fetch_macro_err(e):
    m = str(e)
    if 'getaddrinfo' in m or 'Errno 11001' in m or 'Name or service' in m or 'socket' in m.lower():
        return 'sin acceso a la red'
    if 'timed out' in m or 'timeout' in m.lower():
        return 'tiempo de espera agotado'
    if '403' in m or 'Forbidden' in m:
        return 'acceso denegado por el servidor'
    if '404' in m or 'Not Found' in m:
        return 'datos no disponibles'
    return 'error de conexión'


def _fetch_macro_data_online(year):
    """Fetch IPC AR (INDEC), TC ARS/USD (BNA via bluelytics), TC MXN/USD (CDN API) in parallel."""
    import calendar, datetime, threading
    import urllib.request as _ur
    import ssl as _ssl

    ctx = _ssl._create_unverified_context()
    now = datetime.datetime.now()

    results = {
        'tc':  [0.0] * 12,
        'ipc': [0.0] * 12,
        'mxn': [0.0] * 12,
        'sources': {'tc': '', 'ipc': '', 'mxn': ''},
        'errors': []
    }
    lock = threading.Lock()

    def _get(url, timeout=12):
        req = _ur.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 MerlinDQ/1.0',
            'Accept': 'application/json'
        })
        with _ur.urlopen(req, context=ctx, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8', errors='replace'))

    def fetch_ipc():
        try:
            url = (f'https://apis.indec.gob.ar/series/api/series/'
                   f'?ids=148.3_INIVELNAL_DICI_M_26&format=json&limit=24'
                   f'&start_date={year}-01-01&end_date={year}-12-31')
            data = _get(url, timeout=15)
            filled = 0
            for row in data.get('data', []):
                date_s, val = row[0], row[1]
                m = int(date_s[5:7]) - 1
                if 0 <= m < 12 and val is not None:
                    with lock:
                        results['ipc'][m] = round(float(val), 2)
                    filled += 1
            with lock:
                if filled:
                    results['sources']['ipc'] = 'INDEC API oficial (apis.indec.gob.ar)'
        except Exception as e:
            with lock:
                results['errors'].append(f'IPC INDEC: {_fetch_macro_err(e)}')

    def fetch_tc_month(m):
        month_num = m + 1
        if year == now.year and month_num > now.month:
            return
        last_day = calendar.monthrange(year, month_num)[1]
        for delta in range(6):
            try:
                day = last_day - delta
                if day < 1:
                    break
                dt = datetime.date(year, month_num, day)
                if dt > now.date():
                    continue
                url = f'https://api.bluelytics.com.ar/v2/historical?day={dt.isoformat()}'
                data = _get(url, timeout=8)
                val = data.get('oficial', {}).get('value_sell', 0)
                if val and float(val) > 0:
                    with lock:
                        results['tc'][m] = round(float(val), 2)
                    return
            except Exception:
                continue

    def fetch_mxn_month(m):
        month_num = m + 1
        if year == now.year and month_num > now.month:
            return
        last_day = calendar.monthrange(year, month_num)[1]
        dt = min(datetime.date(year, month_num, last_day), now.date())
        for attempt_dt in [dt, dt - datetime.timedelta(days=1), dt - datetime.timedelta(days=2)]:
            try:
                url = (f'https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api'
                       f'@{attempt_dt.isoformat()}/v1/currencies/usd.min.json')
                data = _get(url, timeout=10)
                mxn = data.get('usd', {}).get('mxn', 0)
                if mxn and float(mxn) > 0:
                    with lock:
                        results['mxn'][m] = round(float(mxn), 4)
                    return
            except Exception:
                continue

    threads = [threading.Thread(target=fetch_ipc, daemon=True)]
    threads += [threading.Thread(target=fetch_tc_month, args=(m,), daemon=True) for m in range(12)]
    threads += [threading.Thread(target=fetch_mxn_month, args=(m,), daemon=True) for m in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=18)

    with lock:
        if any(v > 0 for v in results['tc']):
            results['sources']['tc'] = 'Bluelytics (BNA oficial vendedor)'
        else:
            results['errors'].append('TC ARS/USD: sin datos disponibles')
        if any(v > 0 for v in results['mxn']):
            results['sources']['mxn'] = 'Currency API vía JSDelivr (fawazahmed0)'
        else:
            results['errors'].append('TC MXN/USD: sin datos disponibles')

    return results


def _etl_destinations(rule):
    """Return normalized destinations list [{account, name, pct}] supporting legacy and multi-dest formats."""
    dests = rule.get('destinations')
    if dests and isinstance(dests, list) and len(dests) > 0:
        return dests
    to_code = rule.get('to_account', '')
    if to_code:
        return [{'account': to_code, 'name': rule.get('to_name', to_code), 'pct': 100}]
    return []

def _apply_transform_rules(det, year, country_code):
    """Apply ETL transform rules: reclassify amounts between accounts or negate signs."""
    rules = _load_transform_rules()
    for rule in rules:
        if not rule.get('active', True): continue
        if rule.get('country') and rule['country'] != country_code: continue
        rule_years = rule.get('years', 'all')
        if rule_years != 'all':
            allowed = [str(y) for y in (rule_years if isinstance(rule_years, list) else [rule_years])]
            if str(year) not in allowed: continue
        from_code = rule.get('from_account', '')
        if not from_code: continue
        rule_type = rule.get('rule_type', 'reclassify')

        # ── Cambio de signo ─────────────────────────────────────────────────
        if rule_type == 'negate_sign':
            # Buscar la cuenta en todas las secciones (la clave de sección no
            # coincide necesariamente con el segundo segmento del código)
            for _sec, _codes in det.items():
                if from_code not in _codes: continue
                vals = _codes[from_code].setdefault('vals_ars', [0.0] * 12)
                for i in range(12):
                    if vals[i] == 0: continue
                    vals[i] = -vals[i]
                    print(f"  [ETL '{rule.get('name', rule.get('id','?'))}'] {year} M{i+1:02d}: signo invertido  {from_code} sec={_sec}  nuevo={vals[i]:,.0f} ARS")
                break
            continue

        # ── Reclasificación ─────────────────────────────────────────────────
        keyword = (rule.get('provider_keyword', '') or '').upper().strip()
        dests   = _etl_destinations(rule)
        if not dests: continue
        parts_f = from_code.split('/')
        if len(parts_f) < 2: continue
        from_sec = parts_f[1]
        if from_sec not in det or from_code not in det[from_sec]: continue
        for i in range(12):
            mm = str(i + 1).zfill(2)
            if country_code == 'AR':
                may_path = str(AR_DIR / f'{mm}-{year}-Mayores.pdf')
            else:
                continue
            txns = parse_mayores_transactions(may_path, from_code)
            adj = sum(t['amount'] for t in txns if keyword in t['desc'].upper()) if keyword else sum(t['amount'] for t in txns)
            if adj <= 0:
                _ma = rule.get('monthly_amounts') or []
                if i < len(_ma) and _ma[i]:
                    adj = float(_ma[i])
            if adj <= 0: continue
            det[from_sec][from_code]['vals_ars'][i] -= adj
            for dest in dests:
                to_code = dest.get('account', '')
                pct     = float(dest.get('pct', 100)) / 100.0
                if not to_code: continue
                parts_t = to_code.split('/')
                if len(parts_t) < 2: continue
                to_sec   = parts_t[1]
                dest_adj = round(adj * pct, 2)
                if to_sec not in det: det[to_sec] = {}
                if to_code not in det[to_sec]:
                    det[to_sec][to_code] = {'name': dest.get('name', to_code), 'vals_ars': [0.0] * 12}
                det[to_sec][to_code]['vals_ars'][i] += dest_adj
                pct_label = f' ({pct*100:.0f}%)' if len(dests) > 1 else ''
                print(f"  [ETL '{rule.get('name', rule.get('id','?'))}'] {year} M{i+1:02d}: {dest_adj:,.0f} ARS{pct_label}  {from_code} -> {to_code}")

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

    # ARG 2022 — archivos MM-2022-BP.pdf
    ing22_ars=[]; gas22_ars=[]; det22={}
    for i in range(12):
        d = extract_pdf(str(AR_DIR / f'{str(i+1).zfill(2)}-2022-BP.pdf'))
        if d:
            ing22_ars.append(d['ingresos']); gas22_ars.append(d['gastos'])
            for sec, codes in d['det'].items():
                if sec not in det22: det22[sec] = {}
                for code, info in codes.items():
                    if code not in det22[sec]: det22[sec][code] = {'name':info['name'],'vals_ars':[0.0]*12}
                    det22[sec][code]['vals_ars'][i] = info['val']
        else: ing22_ars.append(0); gas22_ars.append(0)

    for i in range(12):
        _may_path = str(AR_DIR / f'{str(i+1).zfill(2)}-2022-Mayores.pdf')
        _adj = parse_mayores_account(_may_path, '4.1.1/01/01', ['devengar'])
        if _adj is not None and '00_1' in det22 and '4.1.1/01/01' in det22['00_1']:
            _old = det22['00_1']['4.1.1/01/01']['vals_ars'][i]
            if abs(_old - _adj) > 1:
                det22['00_1']['4.1.1/01/01']['vals_ars'][i] = _adj
                ing22_ars[i] = ing22_ars[i] - _old + _adj
                print(f"  [2022 M{i+1:02d}] 4.1.1/01/01: {_old:>18,.0f} -> {_adj:>18,.0f} ARS (diff {_adj-_old:+,.0f})")
    # Fix December: BP shows annual cumulative with inverted signs. Zero out first,
    # then override each expense account with real December monthly from Mayores.
    _may22_dec = str(AR_DIR / '12-2022-Mayores.pdf')
    _gas22_dec_total = 0.0
    for _sec in det22:
        for _code in det22[_sec]:
            _v = det22[_sec][_code]['vals_ars']
            if len(_v) == 12 and _v[11] < 0:
                _v[11] = 0.0
                if _code.startswith('4.2.1'):
                    _dec_val = parse_mayores_expense_dec(_may22_dec, _code)
                    if _dec_val is not None and _dec_val > 0:
                        _v[11] = round(_dec_val, 2)
                        _gas22_dec_total += _dec_val
    if len(gas22_ars) == 12:
        gas22_ars[11] = round(_gas22_dec_total, 2)
    print(f"  [2022 DIC] Gastos reales del mes (Mayores): {_gas22_dec_total:>20,.2f} ARS")
    _apply_transform_rules(det22, 2022, 'AR')

    # ARG 2023 — archivos MM-2023-BP.pdf
    ing23_ars=[]; gas23_ars=[]; det23={}
    for i in range(12):
        d = extract_pdf(str(AR_DIR / f'{str(i+1).zfill(2)}-2023-BP.pdf'))
        if d:
            ing23_ars.append(d['ingresos']); gas23_ars.append(d['gastos'])
            for sec, codes in d['det'].items():
                if sec not in det23: det23[sec] = {}
                for code, info in codes.items():
                    if code not in det23[sec]: det23[sec][code] = {'name':info['name'],'vals_ars':[0.0]*12}
                    det23[sec][code]['vals_ars'][i] = info['val']
        else: ing23_ars.append(0); gas23_ars.append(0)

    for i in range(12):
        _may_path = str(AR_DIR / f'{str(i+1).zfill(2)}-2023-Mayores.pdf')
        _adj = parse_mayores_account(_may_path, '4.1.1/01/01', ['devengar'])
        if _adj is not None and '00_1' in det23 and '4.1.1/01/01' in det23['00_1']:
            _old = det23['00_1']['4.1.1/01/01']['vals_ars'][i]
            if abs(_old - _adj) > 1:
                det23['00_1']['4.1.1/01/01']['vals_ars'][i] = _adj
                ing23_ars[i] = ing23_ars[i] - _old + _adj
                print(f"  [2023 M{i+1:02d}] 4.1.1/01/01: {_old:>18,.0f} -> {_adj:>18,.0f} ARS (diff {_adj-_old:+,.0f})")
    _may23_dec = str(AR_DIR / '12-2023-Mayores.pdf')
    _gas23_dec_total = 0.0
    for _sec in det23:
        for _code in det23[_sec]:
            _v = det23[_sec][_code]['vals_ars']
            if len(_v) == 12 and _v[11] < 0:
                _v[11] = 0.0
                if _code.startswith('4.2.1'):
                    _dec_val = parse_mayores_expense_dec(_may23_dec, _code)
                    if _dec_val is not None and _dec_val > 0:
                        _v[11] = round(_dec_val, 2)
                        _gas23_dec_total += _dec_val
    if len(gas23_ars) == 12:
        gas23_ars[11] = round(_gas23_dec_total, 2)
    print(f"  [2023 DIC] Gastos reales del mes (Mayores): {_gas23_dec_total:>20,.2f} ARS")
    _apply_transform_rules(det23, 2023, 'AR')

    # ARG 2024 — archivos MM-2024-BP.pdf
    ing24_ars=[]; gas24_ars=[]; det24={}
    for i in range(12):
        d = extract_pdf(str(AR_DIR / f'{str(i+1).zfill(2)}-2024-BP.pdf'))
        if d:
            ing24_ars.append(d['ingresos']); gas24_ars.append(d['gastos'])
            for sec, codes in d['det'].items():
                if sec not in det24: det24[sec] = {}
                for code, info in codes.items():
                    if code not in det24[sec]: det24[sec][code] = {'name':info['name'],'vals_ars':[0.0]*12}
                    det24[sec][code]['vals_ars'][i] = info['val']
        else: ing24_ars.append(0); gas24_ars.append(0)

    for i in range(12):
        _may_path = str(AR_DIR / f'{str(i+1).zfill(2)}-2024-Mayores.pdf')
        _adj = parse_mayores_account(_may_path, '4.1.1/01/01', ['devengar'])
        if _adj is not None and '00_1' in det24 and '4.1.1/01/01' in det24['00_1']:
            _old = det24['00_1']['4.1.1/01/01']['vals_ars'][i]
            if abs(_old - _adj) > 1:
                det24['00_1']['4.1.1/01/01']['vals_ars'][i] = _adj
                ing24_ars[i] = ing24_ars[i] - _old + _adj
                print(f"  [2024 M{i+1:02d}] 4.1.1/01/01: {_old:>18,.0f} -> {_adj:>18,.0f} ARS (diff {_adj-_old:+,.0f})")
    _may24_dec = str(AR_DIR / '12-2024-Mayores.pdf')
    _gas24_dec_total = 0.0
    for _sec in det24:
        for _code in det24[_sec]:
            _v = det24[_sec][_code]['vals_ars']
            if len(_v) == 12 and _v[11] < 0:
                _v[11] = 0.0
                if _code.startswith('4.2.1'):
                    _dec_val = parse_mayores_expense_dec(_may24_dec, _code)
                    if _dec_val is not None and _dec_val > 0:
                        _v[11] = round(_dec_val, 2)
                        _gas24_dec_total += _dec_val
    if len(gas24_ars) == 12:
        gas24_ars[11] = round(_gas24_dec_total, 2)
    print(f"  [2024 DIC] Gastos reales del mes (Mayores): {_gas24_dec_total:>20,.2f} ARS")
    _apply_transform_rules(det24, 2024, 'AR')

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
    _apply_transform_rules(det25, 2025, 'AR')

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
    _apply_transform_rules(det26, 2026, 'AR')

    # Build name_en lookup from DB for AR account names from PDFs
    try:
        _ncon = db.connect()
        _nrows = _ncon.execute('SELECT name_es, COALESCE(NULLIF(name_en,""), name_es) as en FROM accounts').fetchall()
        _ncon.close()
        _name_en_map = {r['name_es']: r['en'] for r in _nrows}
    except Exception:
        _name_en_map = {}
    for _det in (det22, det23, det24, det25, det26):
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

    _IPC_DEFAULTS = {
        '2022': IPC_2022, '2023': IPC_2023, '2024': IPC_2024, '2025': IPC_2025, '2026': IPC_2026,
    }
    def _build_ipc():
        result = {}
        _icon = db.connect()
        for _yr in ['2022', '2023', '2024', '2025', '2026']:
            rows = _icon.execute(
                'SELECT month, rate_pct FROM ipc_monthly WHERE year=? ORDER BY month',
                (int(_yr),)
            ).fetchall()
            if rows:
                arr = list(_IPC_DEFAULTS.get(_yr, [0.0] * 12))
                for _m, _r in rows:
                    if 1 <= int(_m) <= 12:
                        arr[int(_m) - 1] = float(_r)
                result[_yr] = arr
            else:
                result[_yr] = list(_IPC_DEFAULTS.get(_yr, [0.0] * 12))
        _icon.close()
        return result

    _RP_DEFAULTS = {
        'AR': {'2022': RP_AR_2022, '2023': RP_AR_2023, '2024': RP_AR_2024, '2025': RP_AR_2025, '2026': RP_AR_2026},
        'MX': {'2022': RP_MX_2022, '2023': RP_MX_2023, '2024': RP_MX_2024, '2025': RP_MX_2025, '2026': RP_MX_2026},
    }
    def _build_rp(country):
        result = {}
        _rcon = db.connect()
        for _yr in ['2022', '2023', '2024', '2025', '2026']:
            rows = _rcon.execute(
                "SELECT month, rate FROM exchange_rates WHERE currency_from='EMBI' AND currency_to=? AND year=? ORDER BY month",
                (country, int(_yr))
            ).fetchall()
            if rows:
                arr = [0.0] * 12
                for _m, _r in rows:
                    arr[int(_m) - 1] = float(_r)
                result[_yr] = arr
            else:
                result[_yr] = list(_RP_DEFAULTS[country].get(_yr, [0.0] * 12))
        _rcon.close()
        return result

    data = {
        'ppto_2026': ppto.get('det', {}),
        'arg2022': build_country_entry('Argentina 2022', '<img src="https://flagcdn.com/w28/ar.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#10b981', ing22_ars, gas22_ars, [round(x/r) for x,r in zip(ing22_ars, RATES_2022)], [round(x/r) for x,r in zip(gas22_ars, RATES_2022)], det22, RATES_2022),
        'arg2023': build_country_entry('Argentina 2023', '<img src="https://flagcdn.com/w28/ar.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#10b981', ing23_ars, gas23_ars, [round(x/r) for x,r in zip(ing23_ars, RATES_2023)], [round(x/r) for x,r in zip(gas23_ars, RATES_2023)], det23, RATES_2023),
        'arg2024': build_country_entry('Argentina 2024', '<img src="https://flagcdn.com/w28/ar.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#10b981', ing24_ars, gas24_ars, [round(x/r) for x,r in zip(ing24_ars, RATES_2024)], [round(x/r) for x,r in zip(gas24_ars, RATES_2024)], det24, RATES_2024),
        'arg2025': build_country_entry('Argentina 2025', '<img src="https://flagcdn.com/w28/ar.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#10b981', ing25_ars, gas25_ars, [round(x/r) for x,r in zip(ing25_ars, RATES_2025)], [round(x/r) for x,r in zip(gas25_ars, RATES_2025)], det25, RATES_2025),

        'arg2026': build_country_entry('Argentina 2026', '<img src="https://flagcdn.com/w28/ar.png" width="24" style="display:inline-block; margin-bottom:4px; margin-right:8px; vertical-align:middle; border-radius:3px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);" alt="">', '#6366f1', ing26_r_ars, gas26_r_ars, ppto['ingresos'], ppto['gastos'], det26, r26_bna, ppto['areas']),
        'mx2025': build_country_entry('México 2025', mx_flag, mx_color, mx25_ing, mx25_gas, [0]*12, [0]*12, mx25_det, RATES_MXN_USD_2025),
        'mx2026': build_country_entry('México 2026', mx_flag, mx_color, mx26_ing, mx26_gas, ppto_mx['ingresos'], ppto_mx['gastos'], mx26_det, RATES_MXN_USD_2026),
        'eeuu2025': build_country_entry('EEUU 2025', us_flag, us_color, us25_ing, us25_gas, [0]*12, [0]*12, us25_det, [1.0]*12),
        'eeuu2026': build_country_entry('EEUU 2026', us_flag, us_color, _build_us26_ing(), [0]*12, ppto_eeuu['ingresos'], ppto_eeuu['gastos'], _build_us26_det(), [1.0]*12),
        'rates':     {'2022': RATES_2022, '2023': RATES_2023, '2024': RATES_2024, '2025': RATES_2025, '2026': r26},
        'rates_mxn': {'2025': RATES_MXN_USD_2025, '2026': RATES_MXN_USD_2026},
        'ipc':       _build_ipc(),
        'rp_ar':     _build_rp('AR'),
        'rp_mx':     _build_rp('MX'),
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

    # Persist exchange rates to DB
    # - 2025: historical BNA rates
    # - 2026: budget TC from Excel row 3 (presupuestado), not actual BNA
    try:
        _rcon = db.connect()
        for _m, _rate in enumerate(RATES_2025, 1):
            db.upsert_exchange_rate(_rcon, 'ARS', 2025, _m, _rate, 'RATES_2025-pl')
        # Save Excel budget TC (r26) so presupuesto shows correct rates_budget
        for _m, _rate in enumerate(r26, 1):
            if _rate and _rate > 0:
                db.upsert_exchange_rate(_rcon, 'ARS', 2026, _m, _rate, 'PPTO-Excel-TC')
        _rcon.commit()
        _rcon.close()
        print(f"  [rates] 2026 budget TC saved: {[round(x) for x in r26]}")
    except Exception as _ex:
        print(f'[rates] Error persisting exchange rates: {_ex}')

    # Sync Excel budget values -> pl_budget for AR 2026
    # Accounts not in Excel -> 0. Excel is the sole source of truth for 2026 budget.
    try:
        _bcon = db.connect()
        _ar_accts = set(r[0] for r in _bcon.execute(
            "SELECT a.code FROM accounts a JOIN countries c ON c.id=a.country_id WHERE c.code='AR'"
        ).fetchall())
        _synced = 0
        _zeroed = []
        _excel_codes = set()
        for _code, _vals in ppto['det'].items():
            if _code not in _ar_accts:
                continue
            _excel_codes.add(_code)
            for _m, _usd in enumerate(_vals, 1):
                db.upsert_budget(_bcon, 'AR', _code, 2026, _m, float(_usd), 'PPTO-Excel-Import')
            _synced += 1
        _missing = _ar_accts - _excel_codes
        for _code in _missing:
            for _m in range(1, 13):
                db.upsert_budget(_bcon, 'AR', _code, 2026, _m, 0.0, 'PPTO-Excel-Import-zero')
            _zeroed.append(_code)
        _bcon.commit()
        _bcon.close()
        print(f"  [ppto-ar] Budget synced: {_synced} from Excel, {len(_zeroed)} zeroed (not in Excel)")
    except Exception as _bex:
        import traceback; print(f'[ppto-ar] Error syncing budget: {_bex}\n{traceback.format_exc()}')

    return clean_json(data)

# ── DB-only rebuild (no PDF parsing) ─────────────────────────────────────────
def build_data_from_db():
    """Rebuild dashboard JSON from DB only — no PDF parsing. Used at startup."""
    _FLAG = {
        'AR': '<img src="https://flagcdn.com/w28/ar.png" width="24" style="display:inline-block;margin-bottom:4px;margin-right:8px;vertical-align:middle;border-radius:3px;box-shadow:0 1px 3px rgba(0,0,0,.1)" alt="">',
        'MX': '<img src="https://flagcdn.com/w28/mx.png" width="24" style="display:inline-block;margin-bottom:4px;margin-right:8px;vertical-align:middle;border-radius:3px;box-shadow:0 1px 3px rgba(0,0,0,.1)" alt="">',
        'US': '<img src="https://flagcdn.com/w28/us.png" width="24" style="display:inline-block;margin-bottom:4px;margin-right:8px;vertical-align:middle;border-radius:3px;box-shadow:0 1px 3px rgba(0,0,0,.1)" alt="">',
    }
    _ENTRIES = [
        ('arg2022','AR',2022,'Argentina 2022','#10b981'),
        ('arg2023','AR',2023,'Argentina 2023','#10b981'),
        ('arg2024','AR',2024,'Argentina 2024','#10b981'),
        ('arg2025','AR',2025,'Argentina 2025','#10b981'),
        ('arg2026','AR',2026,'Argentina 2026','#6366f1'),
        ('mx2025', 'MX',2025,'México 2025',  '#f59e0b'),
        ('mx2026', 'MX',2026,'México 2026',  '#f59e0b'),
        ('eeuu2025','US',2025,'EEUU 2025',   '#ef4444'),
        ('eeuu2026','US',2026,'EEUU 2026',   '#ef4444'),
    ]
    _RATE_CONSTS = {
        ('ARS',2022):RATES_2022,('ARS',2023):RATES_2023,
        ('ARS',2024):RATES_2024,('ARS',2025):RATES_2025,
        ('MXN',2025):RATES_MXN_USD_2025,('MXN',2026):RATES_MXN_USD_2026,
    }
    _IPC_C = {'2022':IPC_2022,'2023':IPC_2023,'2024':IPC_2024,'2025':IPC_2025,'2026':IPC_2026}
    _RP_C  = {
        'AR':{'2022':RP_AR_2022,'2023':RP_AR_2023,'2024':RP_AR_2024,'2025':RP_AR_2025,'2026':RP_AR_2026},
        'MX':{'2022':RP_MX_2022,'2023':RP_MX_2023,'2024':RP_MX_2024,'2025':RP_MX_2025,'2026':RP_MX_2026},
    }

    con = db.connect()

    def _rates(currency, year):
        rows = con.execute(
            "SELECT month,rate FROM exchange_rates WHERE currency_from=? AND currency_to='USD' AND year=? ORDER BY month",
            (currency, year)
        ).fetchall()
        arr = list(_RATE_CONSTS.get((currency, year), [RATE_2026_FALLBACK]*12))
        for r in rows:
            mi = int(r['month'])-1
            if 0<=mi<12: arr[mi]=float(r['rate'])
        return arr

    def _ar26_rates():
        db_r = _rates('ARS', 2026)
        return [RATES_2026_ACTUAL[i] if RATES_2026_ACTUAL[i]>0 else db_r[i] for i in range(12)]

    data = {}
    for key, ccode, year, label, color in _ENTRIES:
        if ccode=='US': rates=[1.0]*12
        elif ccode=='AR' and year==2026: rates=_ar26_rates()
        else: rates=_rates('ARS' if ccode=='AR' else 'MXN', year)

        rows = con.execute('''
            SELECT s.section_code, s.acct_type, a.code, a.name_es,
                   COALESCE(a.name_en,a.name_es) AS name_en,
                   p.month,
                   COALESCE(p.amount_local,0) AS al,
                   COALESCE(p.amount_usd,0)   AS au
            FROM pl_monthly p
            JOIN accounts a ON a.id=p.account_id
            JOIN account_sections s ON s.id=a.section_id
            JOIN countries c ON c.id=a.country_id
            WHERE c.code=? AND p.year=?
            ORDER BY s.sort_order, a.code, p.month
        ''', (ccode, year)).fetchall()

        if key=='eeuu2026' and not rows:
            ing_l=_build_us26_ing(); gas_l=[0.0]*12
            ing_u=ing_l[:]; gas_u=[0.0]*12
            details=_build_us26_det()
        else:
            details={}; ing_l=[0.0]*12; gas_l=[0.0]*12; ing_u=[0.0]*12; gas_u=[0.0]*12
            for r in rows:
                sec=r['section_code']; code=r['code']; mi=int(r['month'])-1
                loc=float(r['al']); usd=float(r['au'])
                if sec not in details: details[sec]={}
                if code not in details[sec]:
                    details[sec][code]={'name':r['name_es'],'name_en':r['name_en'],'vals_ars':[0.0]*12,'vals':[0.0]*12}
                details[sec][code]['vals_ars'][mi]=loc
                details[sec][code]['vals'][mi]=usd
                if r['acct_type']=='income': ing_l[mi]+=loc; ing_u[mi]+=usd
                else:                        gas_l[mi]+=loc; gas_u[mi]+=usd

        # ── ETL reclassify (AR only; negate_sign ya está en la DB) ────────────
        if ccode == 'AR':
            for _rule in _load_transform_rules():
                if not _rule.get('active', True): continue
                if _rule.get('country', 'AR') != 'AR': continue
                if _rule.get('rule_type', 'reclassify') != 'reclassify': continue
                _ry = _rule.get('years', 'all')
                if _ry != 'all':
                    _ya = [str(y) for y in (_ry if isinstance(_ry, list) else [_ry])]
                    if str(year) not in _ya: continue
                _fc  = _rule.get('from_account', '')
                if not _fc: continue
                _kw  = (_rule.get('provider_keyword', '') or '').upper().strip()
                _dst = _etl_destinations(_rule)
                if not _dst: continue
                _fsec = next((s for s, c in details.items() if _fc in c), None)
                if _fsec is None: continue
                for i in range(12):
                    _mp = str(AR_DIR / f'{str(i+1).zfill(2)}-{year}-Mayores.pdf')
                    _txns = parse_mayores_transactions(_mp, _fc)
                    _adj = (sum(t['amount'] for t in _txns if _kw in t['desc'].upper())
                            if _kw else sum(t['amount'] for t in _txns))
                    if _adj <= 0:
                        _ma = _rule.get('monthly_amounts') or []
                        if i < len(_ma) and _ma[i]:
                            _adj = float(_ma[i])
                    if _adj <= 0: continue
                    _r = rates[i] if rates[i] else 1.0
                    details[_fsec][_fc]['vals_ars'][i] -= _adj
                    details[_fsec][_fc]['vals'][i] = round(details[_fsec][_fc]['vals_ars'][i] / _r)
                    for _d in _dst:
                        _tc = _d.get('account', ''); _pct = float(_d.get('pct', 100)) / 100.0
                        if not _tc: continue
                        _da = round(_adj * _pct, 2)
                        _tsec = next((s for s, c in details.items() if _tc in c), None)
                        if _tsec is None:
                            _tsec = _tc.split('/')[1] if '/' in _tc else '99'
                            if _tsec not in details: details[_tsec] = {}
                            details[_tsec][_tc] = {'name': _d.get('name', _tc), 'name_en': _d.get('name', _tc), 'vals_ars': [0.0]*12, 'vals': [0.0]*12}
                        details[_tsec][_tc]['vals_ars'][i] += _da
                        details[_tsec][_tc]['vals'][i] = round(details[_tsec][_tc]['vals_ars'][i] / _r)
                        print(f"  [ETL DB] {year} M{i+1:02d}: {_da:,.0f} ARS  {_fc} -> {_tc}")

        # Normalize all account vals to exchange_rates TC so consolidado and per-country EERR
        # stay consistent. Without this, BP upload TC vs exchange_rates TC mismatch causes
        # the same entity to show different totals in the two views (and even sign flips).
        if ccode == 'AR':
            _AR_GAS = {'01','02','03','04','05','07'}
            _AR_INC = {'00_1','00_2'}
            for _sec, _codes in details.items():
                for _info in _codes.values():
                    for _m in range(12):
                        if _info['vals_ars'][_m]:
                            _r = rates[_m] if rates[_m] else 1.0
                            _info['vals'][_m] = round(_info['vals_ars'][_m] / _r)
            gas_u = [0.0]*12; gas_l = [0.0]*12
            ing_u = [0.0]*12; ing_l = [0.0]*12
            for _sec, _codes in details.items():
                _is_gas = _sec in _AR_GAS
                _is_ing = _sec in _AR_INC
                if not _is_gas and not _is_ing: continue
                for _info in _codes.values():
                    for _m in range(12):
                        if _is_gas:
                            gas_u[_m] += (_info['vals'][_m] or 0)
                            gas_l[_m] += (_info['vals_ars'][_m] or 0)
                        else:
                            ing_u[_m] += (_info['vals'][_m] or 0)
                            ing_l[_m] += (_info['vals_ars'][_m] or 0)

        pdb=read_ppto_from_db(ccode,year) or {}
        ing_p=pdb.get('ingresos',[0.0]*12); gas_p=pdb.get('gastos',[0.0]*12); areas_p=pdb.get('areas',[0.0]*6)
        if not any(ing_p) and any(ing_u): ing_p=ing_u[:]
        if not any(gas_p) and any(gas_u): gas_p=gas_u[:]

        data[key]={
            'label':label,'flag':_FLAG[ccode],'color':color,
            'ingresos':{'real_ars':ing_l,'real':ing_u,'ppto':ing_p},
            'gastos':  {'real_ars':gas_l,'real':gas_u,'ppto':gas_p},
            'resultado':{'real':[round(i-g) for i,g in zip(ing_u,gas_u)],'ppto':[round(i-g) for i,g in zip(ing_p,gas_p)]},
            'details':details,
            'areas':{'labels':['Implementación','I&D','Administración','Comercialización','Financieros','Impuestos'],'ppto':areas_p,'real':[0.0]*6},
            'totals':{'ing_real':sum(ing_u),'gas_real':sum(gas_u),'res_real':sum(ing_u)-sum(gas_u),'ing_ppto':sum(ing_p),'gas_ppto':sum(gas_p),'res_ppto':sum(ing_p)-sum(gas_p)},
        }

    # ppto_2026 account-level
    ppto2026={}
    for r in con.execute("SELECT b.account_code,b.month,COALESCE(b.amount_usd,0) AS amt FROM pl_budget b JOIN countries c ON c.id=b.country_id WHERE c.code='AR' AND b.year=2026").fetchall():
        code=r['account_code']
        if code.startswith('_'): continue
        if code not in ppto2026: ppto2026[code]=[0.0]*12
        mi=int(r['month'])-1
        if 0<=mi<12: ppto2026[code][mi]=float(r['amt'])

    # IPC
    ipc={}
    for yr in ['2022','2023','2024','2025','2026','2027']:
        arr=list(_IPC_C.get(yr,[0.0]*12))
        for r in con.execute('SELECT month,rate_pct FROM ipc_monthly WHERE year=? ORDER BY month',(int(yr),)).fetchall():
            arr[int(r['month'])-1]=float(r['rate_pct'])
        ipc[yr]=arr

    # Risk premiums
    def _rp(country):
        res={}
        for yr in ['2022','2023','2024','2025','2026']:
            arr=list(_RP_C.get(country,{}).get(yr,[0.0]*12))
            for r in con.execute("SELECT month,rate FROM exchange_rates WHERE currency_from='EMBI' AND currency_to=? AND year=? ORDER BY month",(country,int(yr))).fetchall():
                arr[int(r['month'])-1]=float(r['rate'])
            res[yr]=arr
        return res

    r26=_ar26_rates()

    # Build TC rates dict reading from DB for all years (with constants as fallback)
    def _ar_rates_from_db(year, fallback):
        arr = list(fallback)
        for r in con.execute(
            "SELECT month,rate FROM exchange_rates WHERE currency_from='ARS' AND currency_to='USD' AND year=? ORDER BY month",
            (year,)
        ).fetchall():
            arr[int(r['month'])-1] = float(r['rate'])
        return arr

    rates_dict = {}
    for _y, _fb in [(2022, RATES_2022), (2023, RATES_2023), (2024, RATES_2024), (2025, RATES_2025),
                    (2026, [RATE_2026_FALLBACK]*12), (2027, [0.0]*12)]:
        rates_dict[str(_y)] = _ar_rates_from_db(_y, _fb)
    # 2026 uses _ar26_rates() which merges RATES_2026_ACTUAL with DB values
    rates_dict['2026'] = r26

    rp_ar=_rp('AR')
    rp_mx=_rp('MX')
    con.close()
    return clean_json({
        'ppto_2026':ppto2026,
        'rates':    rates_dict,
        'rates_mxn':{'2025':RATES_MXN_USD_2025,'2026':RATES_MXN_USD_2026},
        'ipc':ipc,'rp_ar':rp_ar,'rp_mx':rp_mx,'insights':[], **data,
    })

PUBLIC_PATHS = {'/login', '/auth/start', '/auth/callback', '/auth/status', '/logout',
                '/mfa/setup', '/mfa/verify', '/mfa/setup/qr', '/api/dev/test-session',
                '/merlin-eerr/impersonate/go'}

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
            self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
            self.send_header('Pragma', 'no-cache')
            self.send_header('Expires', '0')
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
                if MFA_REQUIRED:
                    # Issue pre-auth token — MFA must be completed before full session
                    preauth_token = auth.create_preauth(user)
                    preauth_cookie = (f'{auth.PREAUTH_COOKIE}={preauth_token}; '
                                      f'Path=/; HttpOnly; SameSite=Lax; Max-Age=600')
                    mfa_page = '/mfa/verify' if (user.get('mfa_enabled') and user.get('mfa_secret')) else '/mfa/setup'
                    dest = (mfa_page + '?next=' + next_dest) if next_dest else mfa_page
                    self.send_response(302)
                    self.send_header('Location', dest)
                    self.send_header('Set-Cookie', preauth_cookie)
                    self.end_headers()
                else:
                    # MFA disabled — skip 2FA, create full session directly
                    con2 = db.connect()
                    token, _ = auth.create_session(con2, user)
                    con2.close()
                    # Backup DB to GCS after every login (keeps Cloud Run restores current)
                    if gcs.enabled():
                        def _bg_backup():
                            try:
                                gcs.upload_file(str(db.DB_PATH), 'backups/merlin-latest.db')
                                print('[Merlin] DB backup → GCS ok')
                            except Exception as _be:
                                print(f'[Merlin] DB backup error: {_be}')
                        threading.Thread(target=_bg_backup, daemon=True).start()
                    dest = next_dest or '/merlin-eerr'
                    self.send_response(302)
                    self.send_header('Location', dest)
                    self.send_header('Set-Cookie',
                        f'{auth.COOKIE_NAME}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={auth.SESSION_HOURS*3600}')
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

        if p == '/merlin-eerr/impersonate/go':
            token = parse_qs(urlparse(self.path).query).get('t', [''])[0]
            now = _dt.datetime.now()
            with _imp_lock:
                entry = _imp_tokens.get(token)
                if entry and entry['expires'] > now.isoformat():
                    target_user = entry['user']
                    del _imp_tokens[token]
                else:
                    target_user = None
            if not target_user:
                self._redirect('/login?error=imp_expired'); return True
            con2 = db.connect()
            sess_token, _ = auth.create_session(con2, target_user)
            con2.close()
            self.send_response(302)
            self.send_header('Location', '/merlin-eerr')
            self.send_header('Set-Cookie',
                f'{auth.COOKIE_NAME}={sess_token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={auth.SESSION_HOURS*3600}')
            self.end_headers()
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

        if p in ('/api/users/me', '/api/me'):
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

        if p == '/api/salaries/salary-accounts':
            if not self._require_auth('user'): return True
            con = db.connect()
            rows = con.execute(
                '''SELECT a.code, a.name_es
                   FROM accounts a
                   JOIN countries c ON c.id = a.country_id
                   WHERE c.code = 'AR'
                     AND a.code LIKE '4.2.1/%/01'
                   ORDER BY a.code'''
            ).fetchall()
            con.close()
            self._json({'accounts': [dict(r) for r in rows]})
            return True

        if p.startswith('/api/salaries/monthly'):
            sess = self._require_auth('user')
            if not sess: return True
            qs         = parse_qs(urlparse(self.path).query)
            year       = int(qs.get('year',       [2026])[0])
            month_from = int(qs.get('month_from', qs.get('month', [1]))[0])
            month_to   = int(qs.get('month_to',   qs.get('month', [12]))[0])
            con = db.connect()
            # Aggregated rows for area summary (headcount = distinct employees)
            rows = con.execute(
                '''SELECT sd.employee_name,
                          COALESCE(NULLIF(sd.area,''), NULLIF(se.area,''), 'SIN_AREA') AS area,
                          sd.country_code,
                          SUM(sd.amount_bruto)                          AS amount_bruto,
                          SUM(sd.amount_no_rem)                         AS amount_no_rem,
                          SUM(sd.amount_sac)                            AS amount_sac,
                          SUM(sd.amount_vac)                            AS amount_vac,
                          SUM(sd.amount_total)                          AS amount_total,
                          SUM(COALESCE(sd.amount_complemento,0))        AS amount_complemento
                   FROM salary_details sd
                   LEFT JOIN salary_employees se
                          ON se.employee_name = sd.employee_name
                         AND se.country_code  = sd.country_code
                   WHERE sd.year=? AND sd.month>=? AND sd.month<=? AND sd.country_code='AR'
                     AND COALESCE(se.is_active, 1) = 1
                   GROUP BY sd.employee_name,
                            COALESCE(NULLIF(sd.area,''), se.area, 'SIN_AREA'),
                            sd.country_code
                   ORDER BY area, amount_total DESC''',
                (year, month_from, month_to),
            ).fetchall()
            # Per-month rows for employee grid (includes month + concepts_json for tooltip)
            emp_rows = con.execute(
                '''SELECT sd.employee_name,
                          COALESCE(NULLIF(sd.area,''), NULLIF(se.area,''), 'SIN_AREA') AS area,
                          sd.month,
                          sd.year,
                          COALESCE(se.account_code, sd.account_code) AS account_code,
                          sd.amount_bruto,
                          sd.amount_no_rem,
                          sd.amount_sac,
                          sd.amount_vac,
                          sd.amount_total,
                          COALESCE(sd.amount_complemento,0)             AS amount_complemento,
                          sd.concepts_json
                   FROM salary_details sd
                   LEFT JOIN salary_employees se
                          ON se.employee_name = sd.employee_name
                         AND se.country_code  = sd.country_code
                   WHERE sd.year=? AND sd.month>=? AND sd.month<=? AND sd.country_code='AR'
                     AND COALESCE(se.is_active, 1) = 1
                   ORDER BY sd.month,
                            COALESCE(NULLIF(sd.area,''), NULLIF(se.area,''), 'SIN_AREA'),
                            sd.amount_total DESC''',
                (year, month_from, month_to),
            ).fetchall()
            employees = [dict(r) for r in emp_rows]
            # Load area names from DB (authoritative, overrides hardcoded AREA_NAMES)
            _area_names_db = dict(con.execute(
                "SELECT code, name FROM salary_areas WHERE country_code='AR'"
            ).fetchall())
            # Build area summary from aggregated rows (correct headcount across multi-month views)
            area_map = {}
            for r in rows:
                e = dict(r)
                a = e['area']
                if a not in area_map:
                    area_map[a] = {'area': a, 'area_name': a,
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
            con.close()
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
                'SELECT code, name, color, division_code, sort_order, manager_emp, is_ceo_direct FROM salary_areas'
                ' WHERE country_code=? AND (is_direction IS NULL OR is_direction=0)'
                '   AND code NOT IN (\'DIR\')'
                ' ORDER BY sort_order, code',
                (country,)
            ).fetchall()
            counts = dict(con.execute(
                "SELECT area, COUNT(DISTINCT employee_name) FROM salary_details"
                " WHERE country_code=? GROUP BY area", (country,)
            ).fetchall())
            con.close()
            areas = [{'code': r['code'], 'name': r['name'], 'color': r['color'],
                      'division_code': r['division_code'],
                      'sort_order': r['sort_order'],
                      'manager_emp': r['manager_emp'],
                      'is_ceo_direct': bool(r['is_ceo_direct']),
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

            # Check which directors are active
            director_active = {}
            for d in div_rows:
                if d['director_emp']:
                    row = con.execute(
                        "SELECT COALESCE(is_active,1) FROM salary_employees"
                        " WHERE employee_name=? AND country_code=?",
                        (d['director_emp'], country)).fetchone()
                    director_active[d['director_emp']] = bool(row[0]) if row else True

            # Collect all director names to exclude them from area employee lists
            directors = {d['director_emp'] for d in div_rows if d['director_emp']}

            # Look up each director's actual role code from salary_employees + org_roles
            director_role = {}
            if directors:
                placeholders = ','.join('?' * len(directors))
                role_rows = con.execute(
                    f"SELECT se.employee_name, se.role_code, r.name AS role_name"
                    f" FROM salary_employees se"
                    f" LEFT JOIN org_roles r ON r.code = se.role_code"
                    f" WHERE se.employee_name IN ({placeholders}) AND se.country_code=?",
                    list(directors) + [country]
                ).fetchall()
                for rr in role_rows:
                    if rr['role_code']:
                        director_role[rr['employee_name']] = rr['role_code']

            # Active employees for the period — one row per employee, canonical area from salary_employees
            emp_rows = con.execute(
                "SELECT sd.employee_name,"
                " COALESCE(NULLIF(se.area,''), MAX(sd.area)) AS area,"
                " COALESCE(se.is_active, 1) AS is_active,"
                " se.role_code AS role_code"
                " FROM salary_details sd"
                " LEFT JOIN salary_employees se"
                "   ON se.employee_name=sd.employee_name AND se.country_code=sd.country_code"
                " WHERE sd.country_code=? AND sd.year=? AND sd.month=?"
                "   AND COALESCE(se.is_active, 1) = 1"
                " GROUP BY sd.employee_name"
                " ORDER BY COALESCE(NULLIF(se.area,''), MAX(sd.area)), sd.employee_name",
                (country, yr, mo)
            ).fetchall()

            role_name_map = dict(con.execute("SELECT code, name FROM org_roles").fetchall())

            # Areas with their division_code (including is_ceo_direct flag)
            area_rows = con.execute(
                "SELECT code, name, color, division_code, sort_order, manager_emp, COALESCE(is_ceo_direct,0) AS is_ceo_direct"
                " FROM salary_areas WHERE country_code=? ORDER BY sort_order, code", (country,)
            ).fetchall()
            area_map = {r['code']: dict(r) for r in area_rows}

            # CEO = first employee in DIR area that is not a division director
            ceo = None
            for e in emp_rows:
                if e['area'] == 'DIR' and e['employee_name'] not in directors:
                    ceo = {'name': e['employee_name'], 'is_active': bool(e['is_active'])}
                    break

            # Build area → [employees] — exclude CEO and all directors
            excluded = directors | ({ceo['name']} if ceo else set())
            div_emp_by_area = {}

            for e in emp_rows:
                if e['employee_name'] in excluded: continue
                if e['area'] == 'DIR': continue
                acode = e['area']
                role  = role_name_map.get(e['role_code'], '') or (e['role_code'] or '')
                emp   = {'name': e['employee_name'], 'is_active': bool(e['is_active']), 'role': role}
                div_emp_by_area.setdefault(acode, []).append(emp)

            divisions = []
            for d in div_rows:
                dc = d['code']

                # Areas belonging directly to this division
                div_areas = []
                for acode, emps in div_emp_by_area.items():
                    a = area_map.get(acode)
                    if a is None: continue
                    if (a.get('division_code') or '') != dc: continue
                    div_areas.append({
                        'code':        acode,
                        'name':        a.get('name', acode),
                        'color':       a.get('color', '#64748b'),
                        'manager_emp': a.get('manager_emp'),
                        'employees':   emps,
                    })

                div_emp = d['director_emp']
                if div_emp and not director_active.get(div_emp, True):
                    div_emp = None
                dyn_title = director_role.get(div_emp or '', '') or (d['director_title'] or '') if div_emp else ''
                divisions.append({
                    'code':           dc,
                    'name':           d['name'],
                    'subtitle':       d['subtitle'],
                    'color_class':    d['color_class'],
                    'director_emp':   div_emp,
                    'director_title': dyn_title,
                    'groups':         [],
                    'areas':          div_areas,
                })

            # CEO-direct staff areas (is_ceo_direct=1) with their employees
            ceo_staff = []
            for acode, a in area_map.items():
                if not a.get('is_ceo_direct'): continue
                emps = [e for e in (div_emp_by_area.get(acode) or [])]
                ceo_staff.append({
                    'code':      acode,
                    'name':      a.get('name', acode),
                    'color':     a.get('color', '#64748b'),
                    'employees': emps,
                })
            ceo_staff.sort(key=lambda x: x['code'])

            con.close()
            self._json({
                'period':    {'year': yr, 'month': mo},
                'ceo':       ceo,
                'divisions': divisions,
                'ceo_staff': ceo_staff,
            })
            return True

        if p == '/api/employees/list':
            if not self._require_auth('user'): return True
            con = db.connect()
            rows = con.execute(
                '''SELECT se.employee_name,
                          COALESCE(NULLIF(se.area,''), MAX(sd.area)) AS area,
                          COUNT(DISTINCT sd.year*100+sd.month) AS months_count,
                          MIN(sd.year*100+sd.month) AS first_ym,
                          MAX(sd.year*100+sd.month) AS last_ym,
                          COALESCE(se.is_active, 1) AS is_active,
                          se.proveedor_complemento,
                          se.role_code,
                          se.legajo,
                          se.division_code,
                          se.fecha_baja,
                          se.fecha_ingreso,
                          se.account_code
                   FROM salary_employees se
                   LEFT JOIN salary_details sd
                     ON sd.employee_name=se.employee_name AND sd.country_code=se.country_code
                   WHERE se.country_code='AR'
                   GROUP BY se.employee_name
                   ORDER BY COALESCE(NULLIF(se.area,''), MAX(sd.area)), se.employee_name'''
            ).fetchall()
            con.close()
            self._json({'employees': [dict(r) for r in rows]})
            return True

        if p.startswith('/api/employees/liq-data'):
            if not self._require_auth('user'): return True
            qs   = parse_qs(urlparse(self.path).query)
            name = qs.get('name', [''])[0]
            if not name:
                self._json({'error': 'Falta nombre'}, 400); return True
            con  = db.connect()
            # Best normal+habitual salary in the last 12 months (highest amount_bruto month)
            best = con.execute(
                '''SELECT year, month, amount_bruto, amount_no_rem, amount_sac, amount_total
                   FROM salary_details
                   WHERE employee_name=? AND country_code='AR'
                   ORDER BY year DESC, month DESC LIMIT 12''',
                (name,)
            ).fetchall()
            # Monthly history for selector (last 24)
            hist = con.execute(
                '''SELECT year, month, amount_bruto, amount_no_rem, amount_sac, amount_total
                   FROM salary_details
                   WHERE employee_name=? AND country_code='AR'
                   ORDER BY year DESC, month DESC LIMIT 24''',
                (name,)
            ).fetchall()
            emp = con.execute(
                "SELECT fecha_ingreso, legajo, first_ym FROM ("
                "  SELECT se.fecha_ingreso, se.legajo, MIN(sd.year*100+sd.month) AS first_ym"
                "  FROM salary_employees se"
                "  LEFT JOIN salary_details sd ON sd.employee_name=se.employee_name AND sd.country_code=se.country_code"
                "  WHERE se.employee_name=? AND se.country_code='AR'"
                "  GROUP BY se.employee_name"
                ")", (name,)
            ).fetchone()
            con.close()
            best_month = max(best, key=lambda r: r['amount_bruto'], default=None) if best else None
            self._json({
                'name': name,
                'legajo': emp['legajo'] if emp else None,
                'fecha_ingreso': emp['fecha_ingreso'] if emp else None,
                'first_ym': emp['first_ym'] if emp else None,
                'best_bruto': best_month['amount_bruto'] if best_month else 0,
                'best_ym': (best_month['year'] * 100 + best_month['month']) if best_month else 0,
                'history': [dict(r) for r in hist],
            })
            return True

        if p.startswith('/api/cct/tope'):
            if not self._require_auth('user'): return True
            qs          = parse_qs(urlparse(self.path).query)
            cct         = qs.get('cct', [''])[0]
            cached_only = qs.get('cached_only', ['0'])[0] == '1'

            # Check DB cache
            _con = db.connect()
            _row = _con.execute(
                'SELECT tope, fuente, url, saved_at, saved_by FROM cct_topes WHERE cct_code=?',
                (cct,)
            ).fetchone()
            _con.close()
            _cached = dict(_row) if _row else None

            if cached_only:
                if _cached:
                    self._json({
                        'tope':   _cached['tope'],
                        'fuente': _cached['fuente'] or 'Guardado localmente',
                        'url':    _cached['url'] or '',
                        'fecha':  (_cached['saved_at'] or '')[:16].replace('T', ' '),
                        'cached': True,
                        'saved_by': _cached['saved_by'] or 'auto',
                    })
                else:
                    self._json({'cached': False})
                return True

            result = _fetch_cct_tope(cct)
            if result.get('tope'):
                # Auto-save to cache
                _sc = db.connect()
                _sc.execute(
                    'INSERT INTO cct_topes(cct_code,tope,fuente,url,saved_at,saved_by) VALUES(?,?,?,?,datetime("now"),"auto")'
                    ' ON CONFLICT(cct_code) DO UPDATE SET tope=excluded.tope,fuente=excluded.fuente,'
                    'url=excluded.url,saved_at=excluded.saved_at,saved_by=excluded.saved_by',
                    (cct, result['tope'], result.get('fuente',''), result.get('url',''))
                )
                _sc.commit(); _sc.close()
                result['cached'] = False
            elif _cached:
                result = {
                    'tope':     _cached['tope'],
                    'fuente':   _cached['fuente'] or 'Guardado localmente',
                    'url':      _cached['url'] or '',
                    'fecha':    (_cached['saved_at'] or '')[:16].replace('T', ' '),
                    'cached':   True,
                    'saved_by': _cached['saved_by'] or 'auto',
                    'message':  'Scraping no disponible — usando último tope guardado.',
                }
            self._json(result)
            return True

        if p == '/api/divisions':
            if not self._require_auth('user'): return True
            qs      = parse_qs(urlparse(self.path).query)
            country = qs.get('country', ['AR'])[0]
            con     = db.connect()
            rows    = con.execute(
                "SELECT code, name, subtitle, color_class, director_emp, director_title,"
                " sort_order, is_active FROM org_divisions WHERE country_code=? ORDER BY sort_order",
                (country,)
            ).fetchall()
            # Resolve each director's role dynamically
            div_list = [dict(r) for r in rows]
            emp_names = [d['director_emp'] for d in div_list if d.get('director_emp')]
            role_map = {}
            if emp_names:
                ph = ','.join('?' * len(emp_names))
                for rr in con.execute(
                    f"SELECT se.employee_name, se.role_code FROM salary_employees se"
                    f" WHERE se.employee_name IN ({ph}) AND se.country_code=?",
                    emp_names + [country]
                ).fetchall():
                    if rr['role_code']:
                        role_map[rr['employee_name']] = rr['role_code']
            for d in div_list:
                de = d.get('director_emp') or ''
                d['director_role_code'] = role_map.get(de, '') or d.get('director_title', '')
            con.close()
            self._json({'divisions': div_list})
            return True

        if p == '/api/roles':
            if not self._require_auth('user'): return True
            con  = db.connect()
            rows = con.execute(
                "SELECT id, code, name, description, is_active, created_at"
                " FROM org_roles ORDER BY name"
            ).fetchall()
            con.close()
            self._json({'roles': [dict(r) for r in rows]})
            return True

        if p == '/api/celulas':
            if not self._require_auth('user'): return True
            qs      = parse_qs(urlparse(self.path).query)
            country = qs.get('country', ['AR'])[0]
            con     = db.connect()
            rows    = con.execute(
                "SELECT id, code, name, description, purpose, created_date, end_date, is_active, created_at"
                " FROM org_celulas WHERE country_code=? ORDER BY is_active DESC, created_date DESC",
                (country,)
            ).fetchall()
            celulas = [dict(r) for r in rows]
            for c in celulas:
                members = con.execute(
                    "SELECT m.employee_name, m.role_in_celula, m.joined_date,"
                    " se.area, COALESCE(se.is_active,1) AS emp_active"
                    " FROM org_celula_members m"
                    " LEFT JOIN salary_employees se"
                    "   ON se.employee_name=m.employee_name AND se.country_code=?"
                    " WHERE m.celula_id=? ORDER BY m.employee_name",
                    (country, c['id'])
                ).fetchall()
                c['members'] = [dict(m) for m in members]
            con.close()
            self._json({'celulas': celulas})
            return True

        if p == '/api/us/sales':
            sess = self._require_auth('user')
            if not sess: return True
            qs   = parse_qs(urlparse(self.path).query)
            year = int(qs.get('year', [2026])[0])
            con  = db.connect()
            rows = con.execute(
                'SELECT id, year, month, client, description, amount_usd, invoice_number, created_at, updated_at'
                ' FROM us_license_sales WHERE year=? ORDER BY month, id',
                (year,)
            ).fetchall()
            totals_rows = con.execute(
                'SELECT month, SUM(amount_usd) AS total, COUNT(*) AS count'
                ' FROM us_license_sales WHERE year=? GROUP BY month',
                (year,)
            ).fetchall()
            con.close()
            monthly = {r['month']: {'total': r['total'] or 0, 'count': r['count']} for r in totals_rows}
            self._json({
                'entries': [dict(r) for r in rows],
                'monthly': monthly,
                'year_total': sum(m['total'] for m in monthly.values()),
                'months_with_data': len(monthly),
            })
            return True

        if p == '/api/mx/sales':
            sess = self._require_auth('user')
            if not sess: return True
            qs   = parse_qs(urlparse(self.path).query)
            year = int(qs.get('year', [2026])[0])
            con  = db.connect()
            rows = con.execute(
                'SELECT id, year, month, invoice_date, client, rfc_receptor, description,'
                ' amount_mxn, tc_mxn_usd, amount_usd, invoice_number, folio_fiscal, created_at'
                ' FROM mx_license_sales WHERE year=? ORDER BY month, id', (year,)
            ).fetchall()
            totals_rows = con.execute(
                'SELECT month, SUM(amount_mxn) AS tot_mxn, SUM(amount_usd) AS tot_usd, COUNT(*) AS count'
                ' FROM mx_license_sales WHERE year=? GROUP BY month', (year,)
            ).fetchall()
            con.close()
            monthly = {r['month']: {'tot_mxn': r['tot_mxn'] or 0, 'tot_usd': r['tot_usd'] or 0, 'count': r['count']} for r in totals_rows}
            self._json({
                'entries': [dict(r) for r in rows],
                'monthly': monthly,
                'year_total_mxn': sum(m['tot_mxn'] for m in monthly.values()),
                'year_total_usd': sum(m['tot_usd'] for m in monthly.values()),
                'months_with_data': len(monthly),
            })
            return True

        # ── Merlin Sales Analytics ────────────────────────────────────────────
        if p == '/api/merlin/analytics':
            sess = self._require_auth('user')
            if not sess: return True
            qs     = parse_qs(urlparse(self.path).query)
            year   = int(qs.get('year', [2026])[0])
            entity = qs.get('entity', [None])[0] or None
            self._json(_merlin_analytics(year, entity))
            return True

        if p == '/api/merlin/industries':
            sess = self._require_auth('user')
            if not sess: return True
            con  = db.connect()
            rows = con.execute('SELECT * FROM merlin_industries ORDER BY name_es').fetchall()
            con.close()
            self._json({'industries': [dict(r) for r in rows]})
            return True

        if p == '/api/merlin/clients/sales-count':
            sess = self._require_auth('user')
            if not sess: return True
            qs  = parse_qs(urlparse(self.path).query)
            cid = qs.get('id', [None])[0]
            if not cid: self._json({'error': 'id requerido'}, 400); return True
            con = db.connect()
            ns = con.execute('SELECT COUNT(*) FROM merlin_sales   WHERE client_id=?', (cid,)).fetchone()[0]
            nd = con.execute('SELECT COUNT(*) FROM merlin_devengo WHERE client_id=?', (cid,)).fetchone()[0]
            con.close()
            self._json({'sales': ns, 'devengo': nd}); return True

        if p == '/api/merlin/clients':
            sess = self._require_auth('user')
            if not sess: return True
            from datetime import date as _date
            today = _date.today()
            con  = db.connect()
            rows = con.execute('''
                SELECT c.*,
                       COALESCE(SUM(s.amount_usd),0) AS total_usd,
                       COUNT(DISTINCT s.id)           AS sales_count
                FROM merlin_clients c
                LEFT JOIN merlin_sales s ON s.client_id = c.id
                GROUP BY c.id
                ORDER BY c.name
            ''').fetchall()
            con.close()
            result = []
            for r in rows:
                d = dict(r)
                fa = d.get('fecha_alta')
                if fa:
                    try:
                        years = round((_date.today() - _date.fromisoformat(fa)).days / 365.25)
                    except Exception:
                        years = None
                else:
                    years = None
                d['years'] = years
                result.append(d)
            self._json({'clients': result})
            return True

        if p.startswith('/api/merlin/arr-ranking'):
            sess = self._require_auth('user')
            if not sess: return True
            YEARS = [2022, 2023, 2024, 2025, 2026]
            YTD_MONTH = 9  # September 2026 — months available in current year
            qs   = parse_qs(urlparse(self.path).query)
            mode = qs.get('mode', ['reales'])[0]  # 'reales' | 'devengo'

            IND_LABEL = {
                'banking':'Banca','insurance':'Seguros','retail':'Retail',
                'health':'Salud','telecom':'Telecom','fintech':'Fintech',
                'logistics':'Logística','other':'Otro','':'—',
            }

            con = db.connect()
            # Monthly totals per client per year
            if mode == 'devengo':
                rows = con.execute('''
                    SELECT d.year, d.month, d.client_id,
                           COALESCE(c.name, d.client_name_raw) AS client_name,
                           c.industry   AS industry,
                           c.segment    AS segment,
                           c.fecha_alta AS fecha_alta,
                           SUM(d.amount_usd) AS usd
                    FROM merlin_devengo d
                    LEFT JOIN merlin_clients c ON c.id = d.client_id
                    WHERE d.client_id IS NOT NULL
                      AND d.year BETWEEN 2022 AND 2026
                    GROUP BY d.year, d.month, d.client_id
                    ORDER BY d.year, d.month, d.client_id
                ''').fetchall()
            else:
                rows = con.execute('''
                    SELECT s.year, s.month, s.client_id,
                           c.name       AS client_name,
                           c.industry   AS industry,
                           c.segment    AS segment,
                           c.fecha_alta AS fecha_alta,
                           SUM(s.amount_usd) AS usd
                    FROM merlin_sales s
                    LEFT JOIN merlin_clients c ON c.id = s.client_id
                    WHERE s.entity = 'AR'
                      AND s.client_id IS NOT NULL
                      AND s.year BETWEEN 2022 AND 2026
                    GROUP BY s.year, s.month, s.client_id
                    ORDER BY s.year, s.month, s.client_id
                ''').fetchall()
            con.close()

            # Build per-client data: {client_id: {info, by_year:{yr: usd}, monthly:{yr:{mo:usd}}}}
            clients_map = {}
            for r in rows:
                cid = r['client_id']
                if cid not in clients_map:
                    clients_map[cid] = {
                        'client_id':   cid,
                        'client_name': r['client_name'] or f'Cliente {cid}',
                        'industry':    IND_LABEL.get(r['industry'] or '', r['industry'] or '—'),
                        'segment':     r['segment'] or '—',
                        'fecha_alta':  r['fecha_alta'] or '',
                        'by_year':     {y: 0.0 for y in YEARS},
                        'monthly':     {y: {} for y in YEARS},
                    }
                y, mo = r['year'], r['month']
                clients_map[cid]['by_year'][y] = round(
                    clients_map[cid]['by_year'].get(y, 0) + (r['usd'] or 0), 2)
                clients_map[cid]['monthly'][y][mo] = round(r['usd'] or 0, 2)

            # Year totals
            year_totals = {y: sum(c['by_year'].get(y, 0) for c in clients_map.values()) for y in YEARS}

            # Build client list with derived metrics
            result_clients = []
            for c in clients_map.values():
                # % per year
                pct_by_year = {
                    y: round(c['by_year'][y] / year_totals[y] * 100, 1) if year_totals.get(y, 0) > 0 else 0
                    for y in YEARS
                }
                # ARR: annualize from most recent active year
                arr = 0.0
                if c['by_year'].get(2026, 0) > 0:
                    arr = round(c['by_year'][2026] / YTD_MONTH * 12, 0)
                elif c['by_year'].get(2025, 0) > 0:
                    arr = round(c['by_year'][2025], 0)

                # MoM trend: last 3 months avg in 2026 vs same 3 months in 2025
                m26 = c['monthly'].get(2026, {})
                m25 = c['monthly'].get(2025, {})
                recent_26 = sum(m26.get(mo, 0) for mo in [7, 8, 9]) / 3
                recent_25 = sum(m25.get(mo, 0) for mo in [7, 8, 9]) / 3
                yoy_pct = round((recent_26 - recent_25) / recent_25 * 100, 1) if recent_25 > 0 else None

                # Active years count
                active_years = sum(1 for y in YEARS if c['by_year'].get(y, 0) > 0)
                grand_total  = round(sum(c['by_year'].get(y, 0) for y in YEARS), 2)

                result_clients.append({
                    'client_id':   c['client_id'],
                    'client_name': c['client_name'],
                    'industry':    c['industry'],
                    'segment':     c['segment'],
                    'fecha_alta':  c['fecha_alta'],
                    'by_year':     {str(y): round(c['by_year'].get(y, 0), 2) for y in YEARS},
                    'pct_by_year': {str(y): pct_by_year.get(y, 0) for y in YEARS},
                    'arr':         arr,
                    'yoy_pct':     yoy_pct,
                    'active_years':active_years,
                    'grand_total': grand_total,
                })

            # Sort by grand total desc
            result_clients.sort(key=lambda x: -x['grand_total'])

            self._json({
                'mode':        mode,
                'years':       YEARS,
                'year_totals': {str(y): round(year_totals.get(y, 0), 2) for y in YEARS},
                'arr_total':   round(sum(
                    c['arr'] for c in result_clients if c['arr'] > 0), 2),
                'clients':     result_clients,
            })
            return True

        if p == '/api/merlin/clients-per-year':
            sess = self._require_auth('user')
            if not sess: return True
            con  = db.connect()
            # All sales grouped by year+client with totals
            sales_rows = con.execute('''
                SELECT s.year, s.client_id, c.name AS client_name,
                       COUNT(*) AS sales_count,
                       SUM(s.amount_usd)   AS total_usd,
                       SUM(s.amount_local) AS total_ars
                FROM merlin_sales s
                LEFT JOIN merlin_clients c ON c.id = s.client_id
                WHERE s.entity='AR' AND s.client_id IS NOT NULL
                GROUP BY s.year, s.client_id
                ORDER BY s.year, total_usd DESC
            ''').fetchall()
            con.close()

            # Build per-year maps: {year: {client_id: {name, usd, ars, cnt}}}
            year_clients = {}
            for r in sales_rows:
                y = r['year']
                if y not in year_clients:
                    year_clients[y] = {}
                year_clients[y][r['client_id']] = {
                    'client_id':   r['client_id'],
                    'client_name': r['client_name'] or '(sin nombre)',
                    'sales_count': r['sales_count'],
                    'total_usd':   round(r['total_usd'] or 0, 2),
                    'total_ars':   round(r['total_ars'] or 0, 2),
                }

            years = sorted(year_clients.keys())
            result = []
            prev_ids = set()
            # First-year set: client_id → min year
            first_year_map = {}
            for y in years:
                for cid in year_clients[y]:
                    if cid not in first_year_map:
                        first_year_map[cid] = y

            for y in years:
                cur_ids  = set(year_clients[y].keys())
                new_ids  = {cid for cid in cur_ids if first_year_map.get(cid) == y}
                lost_ids = prev_ids - cur_ids if prev_ids else set()

                total_usd_year = sum(v['total_usd'] for v in year_clients[y].values())

                def client_list(ids):
                    out = []
                    for cid in ids:
                        # Look up in the year that has data for this client
                        info = year_clients[y].get(cid)
                        if not info:
                            # lost client: get from previous year
                            for py in reversed(range(years[0], y)):
                                if py in year_clients and cid in year_clients[py]:
                                    info = year_clients[py][cid]
                                    break
                        if info:
                            out.append({**info, 'pct': round(info['total_usd']/total_usd_year*100,1) if total_usd_year else 0})
                    return sorted(out, key=lambda x: -x['total_usd'])

                result.append({
                    'year':         y,
                    'client_count': len(cur_ids),
                    'new_clients':  len(new_ids),
                    'lost_clients': len(lost_ids),
                    'new_list':     client_list(new_ids),
                    'lost_list':    client_list(lost_ids),
                })
                prev_ids = cur_ids

            self._json({'by_year': result})
            return True

        if p == '/api/gcs/list':
            if not self._require_auth('admin'): return True
            qs = parse_qs(urlparse(self.path).query)
            prefix = (qs.get('prefix', [''])[0] or '').lstrip('/')
            files = gcs.list_files(prefix)
            self._json({'ok': True, 'enabled': gcs.enabled(), 'files': files, 'prefix': prefix})
            return True

        if p == '/api/gcs/status':
            if not self._require_auth('user'): return True
            self._json({'ok': True, 'enabled': gcs.enabled(), 'bucket': gcs.BUCKET})
            return True

        if p == '/api/merlin/sales':
            sess = self._require_auth('user')
            if not sess: return True
            qs   = parse_qs(urlparse(self.path).query)
            year = int(qs.get('year', [2026])[0])
            con  = db.connect()
            rows = con.execute('''
                SELECT s.id, s.year, s.month, s.invoice_date, s.entity, s.client_id,
                       s.product_type, s.description, s.currency,
                       s.amount_local, s.invoice_number, s.is_recurring,
                       s.created_at, s.updated_at, s.tc,
                       c.name AS client_name, c.industry, c.country_code AS client_country,
                       CASE
                           WHEN s.currency='ARS' AND e.rate IS NOT NULL AND e.rate > 0
                           THEN ROUND(s.amount_local / e.rate)
                           ELSE s.amount_usd
                       END AS amount_usd
                FROM merlin_sales s
                JOIN merlin_clients c ON c.id=s.client_id
                LEFT JOIN exchange_rates e ON e.currency_from='ARS' AND e.currency_to='USD'
                    AND e.year=s.year AND e.month=s.month
                WHERE s.year=? ORDER BY s.month, s.id
            ''', (year,)).fetchall()
            con.close()
            self._json({'sales': [dict(r) for r in rows]})
            return True

        if p.startswith('/api/merlin/sales/abm'):
            sess = self._require_auth('user')
            if not sess: return True
            qs = parse_qs(urlparse(self.path).query)
            year_filter = qs.get('year', [None])[0]
            con = db.connect()
            sql = '''
                SELECT ms.id, ms.invoice_number, ms.invoice_date, ms.entity, ms.client_id,
                       ms.product_type, ms.description, ms.currency,
                       ms.amount_local, ms.amount_usd, ms.tc,
                       ms.year, ms.month, ms.is_recurring,
                       mc.fecha_alta,
                       COALESCE(NULLIF(ms.client_name,''), mc.name, md.client_name_raw, '') AS client_name,
                       COALESCE(NULLIF(ms.period_from,''), md.period_from,
                           CASE WHEN ms.year IS NOT NULL AND ms.month IS NOT NULL
                                THEN printf('%04d-%02d-01', ms.year, ms.month) ELSE '' END
                       ) AS period_from,
                       COALESCE(NULLIF(ms.period_to,''), md.period_to,
                           CASE WHEN ms.year IS NOT NULL AND ms.month IS NOT NULL
                                THEN date(printf('%04d-%02d-01', ms.year, ms.month), '+1 month', '-1 day') ELSE '' END
                       ) AS period_to,
                       COALESCE(md.period_months, 1) AS period_months
                FROM merlin_sales ms
                LEFT JOIN merlin_clients mc ON mc.id = ms.client_id
                LEFT JOIN (
                    SELECT invoice_number, client_name_raw, period_from, period_to, period_months
                    FROM merlin_devengo
                    GROUP BY invoice_number
                ) md ON md.invoice_number = ms.invoice_number
            '''
            params = []
            if year_filter:
                sql += ' WHERE ms.year = ?'
                params.append(int(year_filter))
            sql += ' ORDER BY ms.invoice_date DESC, ms.invoice_number'
            rows = con.execute(sql, params).fetchall()
            con.close()
            self._json([dict(r) for r in rows])
            return True

        if p.startswith('/api/merlin/sales/sync-pdf'):
            sess = self._require_auth('user')
            if not sess: return True
            qs      = parse_qs(urlparse(self.path).query)
            inv_dir = qs.get('dir', [str(AR_DIR / 'Ventas')])[0]
            result  = sync_sales_from_invoices(inv_dir)
            self._json(result)
            return True

        if p.startswith('/api/merlin/sales/pdf'):
            sess = self._require_auth('user')
            if not sess: return True
            qs  = parse_qs(urlparse(self.path).query)
            inv = (qs.get('invoice', [''])[0]).strip().upper().replace('/', '-')
            if not inv:
                self.send_response(400); self.end_headers(); return True
            # Search local first, then GCS
            pdf_bytes = None
            pdf_name  = inv + '.pdf'
            ventas_root = AR_DIR / 'Ventas'
            if ventas_root.exists():
                for lp in ventas_root.rglob('*.pdf'):
                    if lp.stem.upper() == inv:
                        with open(lp, 'rb') as f: pdf_bytes = f.read()
                        pdf_name = lp.name; break
            if pdf_bytes is None and gcs.enabled():
                for blob in gcs.list_files('AR/Ventas/'):
                    if Path(blob['name']).stem.upper() == inv:
                        tmp = gcs.download_to_temp(blob['name'])
                        if tmp:
                            with open(tmp, 'rb') as f: pdf_bytes = f.read()
                            try: os.unlink(tmp)
                            except: pass
                        break
            if pdf_bytes is None:
                self.send_response(404); self.end_headers(); return True
            self.send_response(200)
            self.send_header('Content-Type', 'application/pdf')
            self.send_header('Content-Disposition', f'inline; filename="{pdf_name}"')
            self.send_header('Content-Length', str(len(pdf_bytes)))
            self.end_headers()
            self.wfile.write(pdf_bytes)
            return True

        if p.startswith('/api/merlin/sales/sync'):
            sess = self._require_auth('user')
            if not sess: return True
            qs   = parse_qs(urlparse(self.path).query)
            year = int(qs.get('year', [2026])[0])
            result = sync_sales_from_mayores(year)
            self._json(result)
            return True

        if p.startswith('/api/merlin/devengo/sync'):
            sess = self._require_auth('user')
            if not sess: return True
            qs  = parse_qs(urlparse(self.path).query)
            inv_dir = qs.get('dir', [str(AR_DIR / 'Ventas')])[0]
            result  = sync_devengo_from_invoices(inv_dir)
            self._json(result)
            return True

        if p.startswith('/api/merlin/devengo'):
            sess = self._require_auth('user')
            if not sess: return True
            qs   = parse_qs(urlparse(self.path).query)
            year = int(qs.get('year', [2026])[0])
            self._json(_merlin_devengo_data(year))
            return True

        if p.startswith('/api/salaries/history'):
            sess = self._require_auth('user')
            if not sess: return True
            con = db.connect()
            rows = con.execute(
                '''SELECT sd.year, sd.month,
                          COALESCE(NULLIF(sd.area,''), NULLIF(se.area,''), 'SIN_AREA') AS area,
                          SUM(sd.amount_bruto)  AS bruto,
                          SUM(sd.amount_no_rem) AS no_rem,
                          SUM(sd.amount_sac)    AS sac,
                          SUM(sd.amount_total)  AS total,
                          COUNT(*)              AS headcount
                   FROM salary_details sd
                   LEFT JOIN salary_employees se
                          ON se.employee_name = sd.employee_name
                         AND se.country_code  = sd.country_code
                   WHERE sd.country_code='AR'
                     AND COALESCE(se.is_active, 1) = 1
                   GROUP BY sd.year, sd.month,
                            COALESCE(NULLIF(sd.area,''), NULLIF(se.area,''), 'SIN_AREA')
                   ORDER BY sd.year, sd.month, area''',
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
            con.commit()
            auth.invalidate_user_sessions(uid, con)
            con.close()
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
            con.commit()
            if not active:
                auth.invalidate_user_sessions(uid, con)
            con.close()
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

        if p == '/api/users/delete':
            sess = self._require_auth('superadmin')
            if not sess: return True
            uid = body.get('id')
            if not uid:
                self._json({'error': 'id requerido'}, 400); return True
            con = db.connect()
            try:
                row = con.execute('SELECT email, role FROM users WHERE id=?', (uid,)).fetchone()
                if not row:
                    self._json({'error': 'Usuario no encontrado'}, 404); return True
                if row['role'] == 'superadmin':
                    self._json({'error': 'No se puede eliminar un superadmin'}); return True
                if row['email'] == sess['email']:
                    self._json({'error': 'No podés eliminarte a vos mismo'}); return True
                auth.invalidate_user_sessions(uid, con)
                con.execute('DELETE FROM users WHERE id=?', (uid,))
                db.log_audit(con, sess['email'], sess['role'], 'Eliminar usuario',
                             table_name='users', record_key=row['email'])
                con.commit()
                self._json({'ok': True})
            except Exception as e:
                self._json({'error': str(e)}, 400)
            finally:
                con.close()
            return True

        if p == '/api/users/impersonate':
            sess = self._require_auth('superadmin')
            if not sess: return True
            uid = body.get('id')
            if not uid:
                self._json({'error': 'id requerido'}, 400); return True
            con = db.connect()
            try:
                row = con.execute('SELECT * FROM users WHERE id=? AND is_active=1', (uid,)).fetchone()
                if not row:
                    self._json({'error': 'Usuario no encontrado o inactivo'}, 404); return True
                if row['role'] == 'superadmin':
                    self._json({'error': 'No se puede impersonar un superadmin'}); return True
                target_user = dict(row)
                import secrets as _sec
                imp_token = _sec.token_urlsafe(32)
                expires = (_dt.datetime.now() + _dt.timedelta(minutes=5)).isoformat()
                with _imp_lock:
                    _imp_tokens[imp_token] = {'user': target_user, 'expires': expires}
                db.log_audit(con, sess['email'], sess['role'], f'Impersonar usuario: {target_user["email"]}',
                             table_name='users', record_key=target_user['email'])
                con.commit()
                self._json({'ok': True, 'url': f'/merlin-eerr/impersonate/go?t={imp_token}'})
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
        # ── Health check (Cloud Run probe — sin auth, sin DB) ─────────────────
        if self.path in ('/healthz', '/_ah/health', '/health'):
            self.send_response(200)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'ok')
            return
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
                d = build_data_from_db()
                with open(DATA_JSON, 'w', encoding='utf-8') as f: json.dump(d, f, ensure_ascii=False, indent=2)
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
                etl_rules = [r for r in _load_transform_rules() if r.get('active', True)]
                def _txns_from_db(account_code, year_str, month_1idx):
                    """Query transactions table; returns list of {date,ref,desc,amount}."""
                    try:
                        con_t = db.connect()
                        rows = con_t.execute(
                            """SELECT t.txn_date, t.ref, t.description, t.amount_local
                               FROM transactions t
                               JOIN countries c ON c.id = t.country_id
                               WHERE c.code='AR'
                                 AND t.account_code=?
                                 AND t.year=?
                                 AND t.month=?
                               ORDER BY t.txn_date""",
                            (account_code, int(year_str), month_1idx)
                        ).fetchall()
                        return [{'date': r[0] or '', 'ref': r[1] or '', 'desc': r[2] or '', 'amount': r[3] or 0.0}
                                for r in rows]
                    except Exception as e:
                        print(f'[txns_db] {account_code} {year_str}/{month_1idx}: {e}')
                        return []

                result = {}
                for mi in range(from_m, to_m + 1):
                    mm = str(mi + 1).zfill(2)
                    may_path = str(AR_DIR / f'{mm}-{year}-Mayores.pdf')
                    if is_salary:
                        entries = parse_sueldos_detail(account, year, mi)
                        if not entries:
                            # Try DB transactions first, then fall back to Mayores PDF
                            entries = _txns_from_db(account, year, mi + 1)
                            if not entries:
                                entries = list(parse_mayores_transactions(may_path, account))
                    else:
                        # Try DB transactions first (available in Cloud Run); fall back to PDF
                        entries = _txns_from_db(account, year, mi + 1)
                        if not entries:
                            entries = list(parse_mayores_transactions(may_path, account))
                        # Apply ETL transform rules to keep detail in sync with P&L totals
                        for rule in etl_rules:
                            if rule.get('country', 'AR') != 'AR': continue
                            ry = rule.get('years', 'all')
                            if ry != 'all':
                                allowed = [str(y) for y in (ry if isinstance(ry, list) else [ry])]
                                if str(year) not in allowed: continue
                            rule_type = rule.get('rule_type', 'reclassify')
                            fc    = rule.get('from_account', '')
                            kw    = (rule.get('provider_keyword', '') or '').upper().strip()
                            dests = _etl_destinations(rule)
                            if rule_type == 'negate_sign':
                                if account == fc:
                                    entries = [{**e, 'amount': -e['amount']} for e in entries]
                                continue
                            if account == fc:
                                # FROM account: exclude reclassified transactions
                                entries = [e for e in entries
                                           if not (kw in e['desc'].upper() if kw else True)]
                            else:
                                for dest in dests:
                                    if account != dest.get('account', ''): continue
                                    pct   = float(dest.get('pct', 100)) / 100.0
                                    src   = _txns_from_db(fc, year, mi + 1) or list(parse_mayores_transactions(may_path, fc))
                                    moved = [e for e in src if kw in e['desc'].upper()] if kw else src
                                    # Scale by split % so detail matches P&L; tag split entries
                                    label = f' [{int(pct*100)}%]' if pct < 1.0 else ''
                                    scaled = [{**e, 'amount': round(e['amount'] * pct, 2),
                                               'desc': e['desc'] + label} for e in moved]
                                    entries = entries + scaled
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
        elif self.path == '/api/pl-order':
            cfg = _load_config()
            self._json({'pl_order': cfg.get('pl_order', {})})
        elif self.path == '/api/transform-rules':
            self._json({'rules': _load_transform_rules()})
            return True
        elif self.path == '/api/modules':
            sess = self._require_auth('user')
            if not sess: return True
            u_role = sess['role']
            u_id   = sess.get('user_id')
            self._json({'modules': _load_modules_config(user_role=u_role, user_id=u_id)})
            return True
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
        elif self.path == '/api/admin/backup':
            if not self._require_auth('superadmin'): return True
            try:
                path = backup.run('manual')
                self._json({'ok': True, 'file': path.name,
                            'backups': backup.list_backups()})
            except Exception as e:
                self._json({'ok': False, 'error': str(e)})
            return True
        elif self.path == '/api/admin/backups':
            if not self._require_auth('superadmin'): return True
            self._json({'backups': backup.list_backups()})
            return True
        elif self.path == '/api/audit/summary':
            if not self._require_auth('user'): return True
            try:
                import audit_agent
                self._json({'ok': True, **audit_agent.get_summary()})
            except Exception as e:
                self._json({'ok': False, 'error': str(e)}, 500)
            return True
        elif self.path.startswith('/api/audit/runs/'):
            if not self._require_auth('user'): return True
            try:
                import audit_agent
                run_id = int(urlparse(self.path).path.rsplit('/', 1)[-1])
                det = audit_agent.get_run_detail(run_id)
                if not det:
                    self._json({'ok': False, 'error': 'Corrida no encontrada'}, 404)
                else:
                    self._json({'ok': True, 'run': det})
            except Exception as e:
                self._json({'ok': False, 'error': str(e)}, 400)
            return True
        elif self.path.startswith('/api/audit/runs'):
            if not self._require_auth('user'): return True
            try:
                import audit_agent
                p = parse_qs(urlparse(self.path).query)
                runs = audit_agent.get_runs(
                    country=p.get('country', [None])[0] or None,
                    year=int(p['year'][0]) if p.get('year', [''])[0].isdigit() else None,
                    status=p.get('status', [None])[0] or None,
                    trigger=p.get('trigger', [None])[0] or None,
                    limit=int(p['limit'][0]) if p.get('limit', [''])[0].isdigit() else 50,
                )
                self._json({'ok': True, 'runs': runs})
            except Exception as e:
                self._json({'ok': False, 'error': str(e)}, 500)
            return True
        elif self.path == '/api/admin/tables':
            if not self._require_auth('superadmin'): return True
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
            if not self._require_auth('superadmin'): return True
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
            if not self._require_auth('superadmin'): return True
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
            sess = self._session()
            if not sess: self._redirect('/login'); return True
            if not _module_allowed('presupuesto', sess['role'], sess.get('user_id')):
                self._redirect('/merlin-eerr/eerr'); return True
            self._html('presupuesto.html')
        elif self.path == '/merlin-eerr/admin':
            self._html('users.html')
        elif self.path == '/merlin-eerr/salarios':
            sess = self._session()
            if not sess: self._redirect('/login'); return True
            if not _module_allowed('salarios', sess['role'], sess.get('user_id')):
                self._redirect('/merlin-eerr/eerr'); return True
            self._html('salary.html')
        elif self.path == '/merlin-eerr/us-ventas':
            self._html('us_ventas.html')
        elif self.path == '/merlin-eerr/ventas-eeuu':
            sess = self._session()
            if not sess: self._redirect('/login'); return True
            if not _module_allowed('ventas', sess['role'], sess.get('user_id')):
                self._redirect('/merlin-eerr/eerr'); return True
            self._html('ventas_eeuu.html')
        elif self.path == '/merlin-eerr/ventas-mx':
            sess = self._session()
            if not sess: self._redirect('/login'); return True
            if not _module_allowed('ventas', sess['role'], sess.get('user_id')):
                self._redirect('/merlin-eerr/eerr'); return True
            self._html('ventas_mx.html')
        elif self.path == '/merlin-eerr/ventas-holding':
            sess = self._session()
            if not sess: self._redirect('/login'); return True
            if not _module_allowed('ventas', sess['role'], sess.get('user_id')):
                self._redirect('/merlin-eerr/eerr'); return True
            self._html('ventas_holding.html')
        elif self.path == '/merlin-eerr/ventas-merlin':
            sess = self._session()
            if not sess: self._redirect('/login'); return True
            if not _module_allowed('ventas', sess['role'], sess.get('user_id')):
                self._redirect('/merlin-eerr/eerr'); return True
            self._html('ventas_merlin.html')
        elif self.path == '/merlin-eerr/devengo':
            self._html('devengo_merlin.html')
        elif self.path == '/merlin-eerr/files':
            sess = self._session()
            if not sess: self._redirect('/login'); return True
            if sess.get('role') not in ('admin', 'superadmin'):
                self._redirect('/merlin-eerr/eerr'); return True
            self._html('files_manager.html')
        elif self.path == '/merlin-eerr/latam-market':
            sess = self._session()
            if not sess: self._redirect('/login'); return True
            if not _module_allowed('latam', sess['role'], sess.get('user_id')):
                self._redirect('/merlin-eerr/eerr'); return True
            self._html('latam_market.html')
        elif self.path == '/merlin-eerr/valuation':
            sess = self._session()
            if not sess: self._redirect('/login'); return True
            if not _module_allowed('valuation', sess['role'], sess.get('user_id')):
                self._redirect('/merlin-eerr/eerr'); return True
            self._html('valuation.html')
        elif self.path in ('/merlin-eerr/teaser', '/merlin-eerr/investment-teaser'):
            sess = self._session()
            if not sess: self._redirect('/login'); return True
            if not _module_allowed('teaser', sess['role'], sess.get('user_id')):
                self._redirect('/merlin-eerr/eerr'); return True
            self._html('teaser_general.html' if self.path == '/merlin-eerr/investment-teaser' else 'teaser.html')
        elif self.path == '/merlin-eerr/data-room-verto':
            sess = self._session()
            if not sess: self._redirect('/login'); return True
            if not _module_allowed('dataroom', sess['role'], sess.get('user_id')):
                self._redirect('/merlin-eerr/eerr'); return True
            self._html('teaser_verto.html')
        elif self.path == '/merlin-eerr/modules':
            self._html('modules.html')
        elif self.path == '/merlin-eerr/audit-eerr':
            self._html('audit_eerr.html')
        elif self.path == '/merlin-eerr/audit-budget':
            self._html('audit_budget.html')
        elif self.path == '/merlin-eerr/audit-ventas-2026':
            self._html('audit_ventas_2026.html')
        elif self.path == '/merlin-eerr/audit-ventas-historico':
            self._html('audit_ventas_historico.html')
        elif self.path == '/docs/Merlin_Verto_Information_Package_2026.pdf':
            pdf_path = BASE.parent / 'docs' / 'Merlin_Verto_Information_Package_2026.pdf'
            try:
                body = pdf_path.read_bytes()
                self.send_response(200)
                self.send_header('Content-Type', 'application/pdf')
                self.send_header('Content-Disposition', 'attachment; filename="Merlin_Verto_Information_Package_2026.pdf"')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            except FileNotFoundError:
                self.send_response(404); self.end_headers()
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
                    SELECT s.id, s.section_code, s.name_es, s.acct_type, s.sort_order,
                           COALESCE(s.division_code, '') AS division_code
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
                # Budget version info for Resumen header and prior-version comparison
                cid_row = con.execute('SELECT id FROM countries WHERE code=?', (country,)).fetchone()
                cid = cid_row['id'] if cid_row else None
                current_version = None
                prev_version    = None
                if cid:
                    vers = con.execute(
                        'SELECT id, version_num, label FROM budget_versions '
                        'WHERE country_id=? AND year=? ORDER BY version_num DESC LIMIT 2',
                        (cid, budget_year)
                    ).fetchall()
                    if vers:
                        current_version = {'id': vers[0]['id'], 'num': vers[0]['version_num'], 'label': vers[0]['label']}
                    if len(vers) > 1:
                        pv = vers[1]
                        # Section-level totals from history for prior version
                        prev_sec = con.execute('''
                            SELECT s.section_code, s.acct_type,
                                   COALESCE(SUM(h.amount_usd), 0) AS total
                            FROM pl_budget_history h
                            JOIN accounts a ON a.code = h.account_code AND a.country_id = ?
                            JOIN account_sections s ON s.id = a.section_id
                            WHERE h.version_id = ?
                            GROUP BY s.section_code, s.acct_type
                        ''', (cid, pv['id'])).fetchall()
                        prev_version = {
                            'id': pv['id'], 'num': pv['version_num'], 'label': pv['label'],
                            'sections': {r['section_code']: r['total'] for r in prev_sec}
                        }
                # org_divisions for direction panel (fetch before close)
                divisions_rows = con.execute(
                    'SELECT code, name, color_class, sort_order FROM org_divisions WHERE country_code=? AND is_active=1 ORDER BY sort_order, code',
                    (country,)
                ).fetchall() if country != 'CON' else []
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
                                     'type': sec['acct_type'], 'division_code': sec['division_code'],
                                     'accounts': accts})
                divisions = [{'code': r['code'], 'name': r['name'], 'color_class': r['color_class']} for r in divisions_rows]
                self._json({'country': country, 'budget_year': budget_year, 'real_year': real_year,
                            'sections': sections, 'rates_real': rates_real, 'rates_budget': rates_budget,
                            'ipc_real': ipc_real, 'ipc_budget': ipc_budget,
                            'current_version': current_version, 'prev_version': prev_version,
                            'divisions': divisions})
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

        elif self.path.startswith('/api/budget/assumptions'):
            sess = self._require_auth('user')
            if not sess: return
            p = parse_qs(urlparse(self.path).query)
            year    = int(p.get('year',[2027])[0])
            country = (p.get('country',['AR'])[0]).upper()
            con = db.connect()
            rows = con.execute(
                'SELECT month, inflation_pct, tc_ars_usd, notes FROM macro_assumptions WHERE year=? AND country_code=? ORDER BY month',
                (year, country)
            ).fetchall()
            con.close()
            self._json({'year': year, 'country': country, 'assumptions': [dict(r) for r in rows]})
            return

        elif self.path.startswith('/api/budget/versions'):
            p = parse_qs(urlparse(self.path).query)
            country = (p.get('country',['AR'])[0]).upper()
            year    = int(p.get('year',[2026])[0])
            con = db.connect()
            cid_row = con.execute('SELECT id FROM countries WHERE code=?', (country,)).fetchone()
            if not cid_row:
                con.close(); self._json([]); return
            cid = cid_row[0]
            versions = con.execute('''
                SELECT v.id, v.version_num, v.label, v.month_from, v.month_to,
                       v.effective_date, v.owner, v.notes, v.status,
                       v.reviewed_at, v.reviewed_by,
                       v.approved_at,  v.approved_by,
                       v.published_at, v.published_by,
                       v.created_at,   v.created_by,
                       COUNT(h.id) AS row_count
                FROM budget_versions v
                LEFT JOIN pl_budget_history h ON h.version_id = v.id
                WHERE v.country_id=? AND v.year=?
                GROUP BY v.id ORDER BY v.version_num DESC
            ''', (cid, year)).fetchall()
            result = []
            for v in versions:
                vid = v['id']
                totals = con.execute('''
                    SELECT
                        COALESCE(SUM(CASE WHEN s.acct_type='income'  THEN h.amount_usd ELSE 0 END),0) AS total_ing,
                        COALESCE(SUM(CASE WHEN s.acct_type='expense' THEN h.amount_usd ELSE 0 END),0) AS total_gas
                    FROM pl_budget_history h
                    LEFT JOIN accounts a ON a.code=h.account_code AND a.country_id=?
                    LEFT JOIN account_sections s ON s.id=a.section_id
                    WHERE h.version_id=?
                ''', (cid, vid)).fetchone()
                result.append({**dict(v),
                    'total_ing': totals['total_ing'] if totals else 0,
                    'total_gas': totals['total_gas'] if totals else 0})
            con.close()
            self._json(result)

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

        elif self.path.startswith('/api/macro/fetch-online'):
            qs   = parse_qs(urlparse(self.path).query)
            year = int(qs.get('year', ['2026'])[0])
            try:
                data = _fetch_macro_data_online(year)
                self._json(data)
            except Exception as e:
                self._json({'error': str(e), 'tc': [0]*12, 'ipc': [0]*12, 'mxn': [0]*12}, 500)

        # ── Sumas y Saldos ───────────────────────────────────────────────────────
        elif p.startswith('/api/sys/ar/'):
            sess = self._require_auth('user')
            if sess is None: return
            yr_str = p.split('/')[-1]
            if yr_str not in ('2022','2023','2024','2025'):
                self._json({'error': 'Año no disponible (2022-2025)'}, 400)
                return
            result = parse_sys_xls(int(yr_str))
            self._json(result)

        # ── LATAM Market Intelligence ─────────────────────────────────────────
        elif p == '/api/latam/summary':
            sess = self._require_auth('user')
            if not sess: return True
            con = db.connect()
            # market_intelligence aggregates
            mi_rows = con.execute(
                'SELECT country, industry_vertical, company_count_in_vertical, '
                'estimated_data_density_score, market_cagr_next_5_years, data_sources_json, '
                'avg_ticket_usd, COALESCE(sam_pct, 30) as sam_pct '
                'FROM market_intelligence ORDER BY country, industry_vertical'
            ).fetchall()
            ci_count = con.execute('SELECT country, COUNT(*) as cnt FROM competitor_intelligence GROUP BY country').fetchall()
            ps_count = con.execute('SELECT country, COUNT(*) as cnt FROM partner_scouting GROUP BY country').fetchall()
            con.close()
            # TAM = company_count × avg_ticket_usd (DB value, fallback to country dict)
            countries_map = {}
            for r in mi_rows:
                co = r['country']
                ticket = r['avg_ticket_usd'] or AVG_TICKET_USD.get(co, 40000)
                if co not in countries_map:
                    countries_map[co] = {
                        'country': co, 'verticals': [], 'tam': 0, 'sam': 0, 'som': 0,
                        'companies': 0, 'cagr': r['market_cagr_next_5_years'],
                        'competitors': 0, 'partners': 0,
                        'avg_ticket_usd': ticket,
                    }
                sam_pct_v = r['sam_pct'] or 30
                tam_v = r['company_count_in_vertical'] * ticket
                sam_v = round(tam_v * (sam_pct_v / 100))
                countries_map[co]['tam']       += tam_v
                countries_map[co]['sam']       += sam_v
                countries_map[co]['som']       += round(sam_v * 0.05)
                countries_map[co]['companies'] += r['company_count_in_vertical']
                countries_map[co]['verticals'].append({
                    'vertical':       r['industry_vertical'],
                    'companies':      r['company_count_in_vertical'],
                    'density':        r['estimated_data_density_score'],
                    'tam':            tam_v,
                    'sam':            sam_v,
                    'sam_pct':        sam_pct_v,
                    'avg_ticket_usd': ticket,
                })
            for r in ci_count:
                if r['country'] in countries_map:
                    countries_map[r['country']]['competitors'] = r['cnt']
            for r in ps_count:
                if r['country'] in countries_map:
                    countries_map[r['country']]['partners'] = r['cnt']
            summaries = list(countries_map.values())
            total_tam = sum(s['tam'] for s in summaries)
            total_sam = sum(s['sam'] for s in summaries)
            total_companies = sum(s['companies'] for s in summaries)
            avg_cagr = round(sum(s['cagr'] for s in summaries) / len(summaries), 2) if summaries else 0
            avg_sam_pct = round(total_sam / total_tam * 100, 1) if total_tam else 30
            self._json({
                'countries': summaries,
                'totals': {
                    'tam': total_tam, 'sam': total_sam,
                    'avg_sam_pct': avg_sam_pct,
                    'som_y1': round(total_sam * 0.05),
                    'companies': total_companies,
                    'avg_cagr': avg_cagr,
                    'countries_count': len(summaries),
                    'projected_tam_2031': round(total_tam * (1 + avg_cagr/100) ** 5),
                }
            })
            return True

        elif p == '/api/latam/merlin-share':
            sess = self._require_auth('user')
            if not sess: return True
            COUNTRY_MAP = {'AR':'Argentina','MX':'Mexico','PE':'Peru','CO':'Colombia','CL':'Chile','UY':'Uruguay','PY':'Paraguay','EC':'Ecuador','BR':'Brazil'}
            INDUSTRY_MAP = {'banking':'Banking','fintech':'Fintech','health':'Health','insurance':'Insurance','insurtech':'Insurtech','logistics':'Logistics','retail':'Retail','telecom':'Telecom','servicios':'Servicios','industria':'Industria','gobierno':'Gobierno','it':'IT'}
            con = db.connect()
            rows = con.execute('''
                SELECT mc.country_code, mc.industry,
                       COUNT(DISTINCT ms.client_id) AS clients,
                       COALESCE(SUM(ms.amount_usd),0) AS arr_usd
                FROM merlin_sales ms
                JOIN merlin_clients mc ON mc.id = ms.client_id
                WHERE ms.invoice_date >= date("now","-12 months")
                GROUP BY mc.country_code, mc.industry
            ''').fetchall()
            con.close()
            data = []
            for r in rows:
                country  = COUNTRY_MAP.get(r['country_code'], '')
                vertical = INDUSTRY_MAP.get(r['industry'], '')
                if not country or not vertical: continue
                data.append({'country': country, 'industry_vertical': vertical,
                             'arr_usd': round(r['arr_usd'], 2), 'clients': r['clients']})
            self._json({'data': data})
            return True

        elif p == '/api/latam/market-intelligence':
            sess = self._require_auth('user')
            if not sess: return True
            qs      = parse_qs(urlparse(self.path).query)
            country = qs.get('country', [None])[0]
            con     = db.connect()
            if country and country != 'all':
                rows = con.execute(
                    'SELECT * FROM market_intelligence WHERE country=? ORDER BY country, industry_vertical',
                    (country,)
                ).fetchall()
            else:
                rows = con.execute(
                    'SELECT * FROM market_intelligence ORDER BY country, industry_vertical'
                ).fetchall()
            con.close()
            self._json([dict(r) for r in rows])
            return True

        elif p == '/api/latam/competitors':
            sess = self._require_auth('user')
            if not sess: return True
            qs      = parse_qs(urlparse(self.path).query)
            country = qs.get('country', [None])[0]
            con     = db.connect()
            if country and country != 'all':
                rows = con.execute(
                    'SELECT * FROM competitor_intelligence WHERE country=? ORDER BY competitor_name',
                    (country,)
                ).fetchall()
            else:
                rows = con.execute(
                    'SELECT * FROM competitor_intelligence ORDER BY country, competitor_name'
                ).fetchall()
            con.close()
            result = []
            for r in rows:
                row = dict(r)
                row['avg_ticket_usd'] = AVG_TICKET_USD.get(row.get('country',''), 40000)
                result.append(row)
            self._json(result)
            return True

        elif p == '/api/latam/projection-params':
            sess = self._require_auth('user')
            if not sess: return True
            con = db.connect()
            cfg_rows = con.execute(
                'SELECT * FROM latam_projection_config ORDER BY param_group, sort_order'
            ).fetchall()
            mdl_rows = con.execute(
                'SELECT * FROM latam_projection_model ORDER BY year'
            ).fetchall()
            # Client summary from live tables
            clients_active = con.execute(
                'SELECT COUNT(*) FROM merlin_clients WHERE is_active=1'
            ).fetchone()[0]
            clients_billed = con.execute(
                'SELECT COUNT(DISTINCT client_id) FROM merlin_sales WHERE year=2025'
            ).fetchone()[0]
            clients_by_industry = con.execute(
                'SELECT industry, COUNT(*) as cnt FROM merlin_clients WHERE is_active=1 GROUP BY industry ORDER BY cnt DESC'
            ).fetchall()
            clients_by_country = con.execute(
                'SELECT country_code, COUNT(*) as cnt FROM merlin_clients WHERE is_active=1 GROUP BY country_code ORDER BY cnt DESC'
            ).fetchall()
            con.close()
            self._json({
                'config': [dict(r) for r in cfg_rows],
                'model':  [dict(r) for r in mdl_rows],
                'clients_live': {
                    'active_total': clients_active,
                    'billed_2025': clients_billed,
                    'by_industry': [dict(r) for r in clients_by_industry],
                    'by_country': [dict(r) for r in clients_by_country],
                }
            })
            return True

        elif p == '/api/latam/partners':
            sess = self._require_auth('user')
            if not sess: return True
            qs      = parse_qs(urlparse(self.path).query)
            country = qs.get('country', [None])[0]
            con     = db.connect()
            if country and country != 'all':
                rows = con.execute(
                    'SELECT * FROM partner_scouting WHERE country=? ORDER BY partner_name',
                    (country,)
                ).fetchall()
            else:
                rows = con.execute(
                    'SELECT * FROM partner_scouting ORDER BY country, partner_name'
                ).fetchall()
            con.close()
            self._json([dict(r) for r in rows])
            return True

        elif p == '/api/latam/target-companies':
            sess = self._require_auth('user')
            if not sess: return True
            qs       = parse_qs(urlparse(self.path).query)
            country  = qs.get('country', [None])[0]
            vertical = qs.get('vertical', [None])[0]
            con      = db.connect()
            sql   = 'SELECT * FROM target_companies WHERE 1=1'
            args  = []
            if country  and country  != 'all': sql += ' AND country=?';  args.append(country)
            if vertical and vertical != 'all': sql += ' AND vertical=?'; args.append(vertical)
            sql += ' ORDER BY country, vertical, company_name'
            rows = con.execute(sql, args).fetchall()
            con.close()
            self._json([dict(r) for r in rows])
            return True

        elif p == '/api/latam/buyer-personas':
            sess = self._require_auth('user')
            if not sess: return True
            con  = db.connect()
            rows = con.execute('SELECT * FROM buyer_personas ORDER BY seniority, role_title').fetchall()
            con.close()
            self._json([dict(r) for r in rows])
            return True

        elif p == '/api/latam/icp-roles':
            sess = self._require_auth('user')
            if not sess: return True
            con  = db.connect()
            rows = con.execute('SELECT * FROM icp_roles ORDER BY priority, role_title').fetchall()
            con.close()
            self._json([dict(r) for r in rows])
            return True

        # ── Historical P&L 2022-2026 (anchors the valuation model) ─────────────
        elif p == '/api/eerr/historical-pl':
            sess = self._require_auth('user')
            if not sess: return True
            qs = parse_qs(urlparse(self.path).query)
            country_code = (qs.get('country', ['ar'])[0] or 'ar').upper()
            con = db.connect()
            YEARS = [2022, 2023, 2024, 2025, 2026]
            # Section-level totals by year (USD + ARS)
            sec_rows = con.execute('''
                SELECT p.year, s.section_code, s.name_es, s.acct_type, s.sort_order,
                       COALESCE(SUM(p.amount_usd), 0) AS total_usd,
                       COALESCE(SUM(p.amount_local), 0) AS total_ars
                FROM pl_monthly p
                JOIN accounts a ON a.id = p.account_id
                JOIN account_sections s ON s.id = a.section_id
                JOIN countries c ON c.id = a.country_id
                WHERE c.code = ? AND p.year BETWEEN 2022 AND 2026
                GROUP BY p.year, s.section_code
                ORDER BY s.sort_order, p.year
            ''', (country_code,)).fetchall()
            # Account-level detail by year (USD + ARS)
            acct_rows = con.execute('''
                SELECT p.year, a.code, a.name_es, s.section_code, s.acct_type,
                       COALESCE(SUM(p.amount_usd), 0) AS total_usd,
                       COALESCE(SUM(p.amount_local), 0) AS total_ars
                FROM pl_monthly p
                JOIN accounts a ON a.id = p.account_id
                JOIN account_sections s ON s.id = a.section_id
                JOIN countries c ON c.id = a.country_id
                WHERE c.code = ? AND p.year BETWEEN 2022 AND 2026
                GROUP BY p.year, a.code
                ORDER BY s.sort_order, a.code, p.year
            ''', (country_code,)).fetchall()
            con.close()

            # Build section map with both currencies
            sec_map = {}
            for r in sec_rows:
                sc = r['section_code']
                if sc not in sec_map:
                    sec_map[sc] = {'name_es': r['name_es'], 'acct_type': r['acct_type'],
                                   'sort_order': r['sort_order'], 'by_year': {}, 'by_year_ars': {}}
                sec_map[sc]['by_year'][r['year']]     = r['total_usd']
                sec_map[sc]['by_year_ars'][r['year']] = r['total_ars']

            # Build account map with both currencies
            acct_map = {}
            for r in acct_rows:
                code = r['code']
                if code not in acct_map:
                    acct_map[code] = {'name_es': r['name_es'], 'section_code': r['section_code'],
                                      'acct_type': r['acct_type'], 'by_year': {}, 'by_year_ars': {}}
                acct_map[code]['by_year'][r['year']]     = r['total_usd']
                acct_map[code]['by_year_ars'][r['year']] = r['total_ars']

            # Build output: ordered sections with per-year totals for both currencies
            sections = []
            for sc, sm in sorted(sec_map.items(), key=lambda x: x[1]['sort_order']):
                sections.append({
                    'code': sc,
                    'name': sm['name_es'],
                    'type': sm['acct_type'],
                    'totals':     {str(yr): round(sm['by_year'].get(yr, 0))     for yr in YEARS},
                    'totals_ars': {str(yr): round(sm['by_year_ars'].get(yr, 0)) for yr in YEARS},
                    'accounts': [
                        {'code': code, 'name': am['name_es'],
                         'totals':     {str(yr): round(am['by_year'].get(yr, 0))     for yr in YEARS},
                         'totals_ars': {str(yr): round(am['by_year_ars'].get(yr, 0)) for yr in YEARS}}
                        for code, am in acct_map.items() if am['section_code'] == sc
                    ]
                })

            # Aggregate totals for both currencies
            def year_total(acct_type, yr, ars=False):
                key = 'by_year_ars' if ars else 'by_year'
                return sum(sm[key].get(yr, 0) for sm in sec_map.values() if sm['acct_type'] == acct_type)

            summary = {}
            for yr in YEARS:
                for cur, is_ars in (('usd', False), ('ars', True)):
                    ing  = year_total('income',  yr, is_ars)
                    gast = year_total('expense', yr, is_ars)
                    fin_yr = sec_map.get('05', {}).get('by_year_ars' if is_ars else 'by_year', {}).get(yr, 0)
                    tax_yr = sec_map.get('07', {}).get('by_year_ars' if is_ars else 'by_year', {}).get(yr, 0)
                    opex   = gast - fin_yr - tax_yr
                    ebit   = ing - opex
                    net    = ing - gast
                    k = str(yr) if cur == 'usd' else f'{yr}_ars'
                    summary[k] = {
                        'ingresos':       round(ing),
                        'gastos':         round(gast),
                        'ebitda':         round(ebit),
                        'margin':         round(ebit / ing * 100, 1) if ing else 0,
                        'resultado_neto': round(net),
                        'margen_neto':    round(net / ing * 100, 1) if ing else 0,
                    }

            self._json({'years': YEARS, 'sections': sections, 'summary': summary})
            return True

        # ── TC / IPC history ──────────────────────────────────────────────────
        elif p == '/api/rates/history':
            sess = self._require_auth('user')
            if not sess: return True
            _IPC_DEFAULTS = {'2022': IPC_2022, '2023': IPC_2023, '2024': IPC_2024, '2025': IPC_2025, '2026': IPC_2026}
            _TC_DEFAULTS  = {2022: RATES_2022, 2023: RATES_2023, 2024: RATES_2024, 2025: RATES_2025}
            con = db.connect()
            rates_out = {}
            ipc_out   = {}
            for _yr in range(2022, 2028):
                # TC: start from constant fallback then overlay DB values
                _fb = list(_TC_DEFAULTS.get(_yr, [RATE_2026_FALLBACK] * 12))
                for _r in con.execute(
                    "SELECT month,rate FROM exchange_rates WHERE currency_from='ARS' AND currency_to='USD' AND year=? ORDER BY month",
                    (_yr,)
                ).fetchall():
                    _mi = int(_r['month']) - 1
                    if 0 <= _mi < 12:
                        _fb[_mi] = float(_r['rate'])
                rates_out[str(_yr)] = _fb
                # IPC: start from constant fallback then overlay DB values
                _ipc_fb = list(_IPC_DEFAULTS.get(str(_yr), [0.0] * 12))
                for _r in con.execute(
                    'SELECT month,rate_pct FROM ipc_monthly WHERE year=? ORDER BY month',
                    (_yr,)
                ).fetchall():
                    _mi = int(_r['month']) - 1
                    if 0 <= _mi < 12:
                        _ipc_fb[_mi] = float(_r['rate_pct'])
                ipc_out[str(_yr)] = _ipc_fb
            con.close()
            self._json({'rates': rates_out, 'ipc': ipc_out})
            return True

        # ── EBITDA & Valuation model ──────────────────────────────────────────
        elif p == '/api/latam/ebitda-valuation':
            sess = self._require_auth('user')
            if not sess: return True
            con = db.connect()

            # ── Load base params from projection_config table ─────────────────
            # Priority: DB params (user-editable) override computed P&L values
            cfg_rows = con.execute(
                'SELECT param_key, param_value FROM latam_projection_config'
            ).fetchall()
            cfg = {r['param_key']: r['param_value'] for r in cfg_rows}

            # Consolidated 2025 actuals (from params — corrected by management)
            revenue_2025  = cfg.get('revenue_2025_usd', 3574217.0)
            ebitda_2025   = cfg.get('ebitda_2025_usd',   952649.0)  # EBITDA excl. Financieros+Impuestos
            ebitda_margin = cfg.get('ebitda_margin_2025',    26.7)
            sm_pct_2025   = cfg.get('sm_pct_2025',           11.0)
            sm_2025       = round(revenue_2025 * sm_pct_2025 / 100)
            rd_2025       = 0  # no longer computed separately

            clients_active = int(cfg.get('clients_active_2025', 74))
            clients_billed = int(cfg.get('clients_billed_2025', 53))
            ar_growth_pct  = cfg.get('ar_client_growth_pct', 12.0)

            # Avg tickets from params (fallback to module-level dict)
            avg_tickets_from_cfg = {
                k.replace('avg_ticket_','').title(): int(v)
                for k, v in cfg.items() if k.startswith('avg_ticket_')
            }
            # Normalize country keys
            _name_fix = {'Argentina':'Argentina','Brazil':'Brazil','Mexico':'Mexico',
                         'Colombia':'Colombia','Chile':'Chile','Peru':'Peru',
                         'Ecuador':'Ecuador','Uruguay':'Uruguay','Paraguay':'Paraguay'}
            TICKETS = {_name_fix.get(k,k): v for k,v in avg_tickets_from_cfg.items()}

            # Capture rates from params
            CAPTURE_RATES_FROM_CFG = []
            for yr in range(2026, 2032):
                cr = cfg.get(f'capture_rate_{yr}', 1.5) / 100  # stored as pct
                CAPTURE_RATES_FROM_CFG.append(cr)

            # ── Projection model from DB ──────────────────────────────────────
            mdl_rows = con.execute(
                'SELECT * FROM latam_projection_model ORDER BY year'
            ).fetchall()
            con.close()

            years, revs, ebitdas, margins, sm_pcts, multiples, evs, phases = [], [], [], [], [], [], [], []
            for m in mdl_rows:
                rev   = round(revenue_2025 * m['rev_mult'])
                ebit  = round(rev * m['ebitda_margin'] / 100)
                ev    = ebit * m['ev_multiple']
                years.append(m['year']); revs.append(rev); ebitdas.append(ebit)
                margins.append(m['ebitda_margin']); sm_pcts.append(m['sm_pct'])
                multiples.append(m['ev_multiple']); evs.append(ev); phases.append(m['phase'])

            # ── Comparable companies ─────────────────────────────────────────
            # ── Public market comparables (referencia de valuación sectorial) ──
            COMPS = [
                {'company':'Dun & Bradstreet','ticker':'DNB','market':'Global DQ / Credit',
                 'revenue_m':2200,'ebitda_margin_pct':35,'ev_ebitda':18,
                 'notes':'NYSE. DQ + Credit global. Múltiplo de mercado público — no aplicable directo a Merlin por escala y liquidez'},
                {'company':'TransUnion','ticker':'TRU','market':'Credit / Identity',
                 'revenue_m':4100,'ebitda_margin_pct':28,'ev_ebitda':17,
                 'notes':'NYSE. Identity verification + analytics. Prima de liquidez ~30% sobre M&A privado'},
                {'company':'Equifax','ticker':'EFX','market':'Credit / Analytics',
                 'revenue_m':5500,'ebitda_margin_pct':26,'ev_ebitda':20,
                 'notes':'NYSE. Mayor exposición LATAM entre los tres bureaus globales. Referencia de múltiplo sector'},
                {'company':'Verisk Analytics','ticker':'VRSK','market':'Data Analytics',
                 'revenue_m':3000,'ebitda_margin_pct':45,'ev_ebitda':27,
                 'notes':'NASDAQ. Prima de margen excepcional (45%). No comparable directo — Verisk opera en seguros/energía con datos propietarios únicos'},
                {'company':'Informatica','ticker':'INFA','market':'DQ Software / SaaS',
                 'revenue_m':1620,'ebitda_margin_pct':22,'ev_ebitda':24,
                 'notes':'NYSE. DQ enterprise SaaS. Comparable en producto pero scale y mercado muy distinto. Prima de US market'},
                {'company':'Neoway (TOTVS)','ticker':'TOTVS3','market':'LATAM DQ / Analytics',
                 'revenue_m':None,'ebitda_margin_pct':20,'ev_ebitda':15,
                 'notes':'B3 Brasil. Adquirida por TOTVS en 2021 por BRL 1.1B (~USD 200M). El comparable LATAM más relevante para Merlin'},
                {'company':'Merlin DQ 2031 (target)','ticker':'—','market':'LATAM DQ / KYC',
                 'revenue_m':round(revs[-1]/1e6,1),'ebitda_margin_pct':32,'ev_ebitda':16,
                 'notes':'Escenario base de exit. Múltiplo ajustado por: (1) mercado LATAM vs. EV/US, (2) tamaño mid-market, (3) tipo de comprador estratégico'},
            ]

            # ── M&A transaction comparables (operaciones cerradas) ────────────
            MA_COMPS = [
                {
                    'deal':'TOTVS adquiere Neoway',
                    'year':2021, 'ev_usd_m':200, 'ev_ebitda_implied':15,
                    'buyer':'TOTVS (B3: TOTVS3)', 'seller':'Neoway',
                    'geography':'Brasil', 'segment':'Data analytics / scoring',
                    'rationale':'El deal más comparable a Merlin. Neoway era líder en DQ e inteligencia de mercado en Brasil. TOTVS pagó BRL 1.1B (aprox USD 200M). Implied EV/EBITDA ~15x sobre margen ~20%. Referencia directa para escenario conservador.',
                    'source':'TOTVS IR — Fato Relevante Nov 2021',
                },
                {
                    'deal':'Blackstone adquiere Dun & Bradstreet',
                    'year':2019, 'ev_usd_m':6900, 'ev_ebitda_implied':12,
                    'buyer':'Blackstone / CC Capital / Cannae', 'seller':'D&B (público)',
                    'geography':'USA', 'segment':'Data quality / credit / business identity',
                    'rationale':'PE buyout de un ícono del sector DQ. EV/EBITDA de salida ~12x — comprador financiero puro. Establece el floor de múltiplo para empresas DQ maduras sin prima estratégica. Referencia para escenario conservador de Merlin.',
                    'source':'Bloomberg, WSJ — Feb 2019. D&B proxy statement.',
                },
                {
                    'deal':'TransUnion adquiere Callcredit',
                    'year':2018, 'ev_usd_m':1065, 'ev_ebitda_implied':13,
                    'buyer':'TransUnion (NYSE: TRU)', 'seller':'Callcredit (UK)',
                    'geography':'Reino Unido', 'segment':'Credit bureau / identity',
                    'rationale':'Compra estratégica de un bureau de crédito regional por parte de un player global buscando expansión geográfica — exactamente el tipo de operación que podría ocurrir con Merlin en LATAM. EV/EBITDA ~13x. Referencia para escenario base.',
                    'source':'TransUnion 8-K filing, Mar 2018. FT, Reuters.',
                },
                {
                    'deal':'Experian adquiere Compuscan',
                    'year':2019, 'ev_usd_m':340, 'ev_ebitda_implied':14,
                    'buyer':'Experian (LSE: EXPN)', 'seller':'Compuscan (Sudáfrica)',
                    'geography':'Sudáfrica / África Sub-sahariana', 'segment':'Credit bureau / DQ',
                    'rationale':'Experian expandiéndose a mercados emergentes comprando un bureau regional líder. Geografía emergente similar a LATAM. EV/EBITDA ~14x con prima por posición de liderazgo regional. Referencia directa para escenario base de Merlin.',
                    'source':'Experian PLC Annual Report 2019. Regulatory announcement LSE.',
                },
                {
                    'deal':'LexisNexis adquiere ThreatMetrix',
                    'year':2018, 'ev_usd_m':820, 'ev_ebitda_implied':18,
                    'buyer':'RELX / LexisNexis Risk', 'seller':'ThreatMetrix',
                    'geography':'USA', 'segment':'Identity / KYC / fraud prevention',
                    'rationale':'Adquisición de plataforma de identidad digital y KYC por parte de un player global de datos. Prima alta por liderazgo en producto de alta demanda regulatoria (similar al posicionamiento KYC de Merlin). Referencia para escenario optimista.',
                    'source':'RELX Group press release, Jan 2018. Financial Times.',
                },
                {
                    'deal':'GS / Vista adquieren Idwall',
                    'year':2022, 'ev_usd_m':None, 'ev_ebitda_implied':16,
                    'buyer':'Goldman Sachs / Vista Equity (PE)', 'seller':'Idwall (Brasil)',
                    'geography':'Brasil', 'segment':'KYC / identity verification LATAM',
                    'rationale':'Inversión de PE en empresa brasileña de KYC e identidad digital. Implied multiple estimado ~16x EBITDA sobre base de valuación de ronda. El comparable LATAM más reciente en el segmento KYC — exactamente el mercado de Merlin. Referencia para escenario base/optimista.',
                    'source':'Reuters, Bloomberg — Sep 2022. Fuente: pitch deck público Idwall.',
                },
            ]

            # ── Exit scenarios — calibrados con Valio Ventures Tech M&A 2025 ──
            # Ancla: Software EV/EBITDA público 2025 = 18.2–19.0x (Tracxn vía Valio Ventures)
            # Descuento público→privado: –30% EV/EBITDA (Pitchbook vía Valio Ventures, p.17)
            # → Implied PE (financial buyer) floor: 19x × 0.70 = 13.3x
            # Prima estratégica (strategic buyer con sinergias): +20–30% sobre PE floor → 16–17x
            # Proceso competitivo (≥2 oferentes): +20–25% sobre bilateral → 19–21x (techo real)
            ebitda_2031 = ebitdas[-1]
            SCENARIOS = [
                {
                    'label':'Conservador', 'multiple':12, 'ev':ebitda_2031*12, 'color':'#64748b',
                    'buyer_type':'Comprador financiero (PE Fund)',
                    'desc':'Private Equity sin sinergias operativas. Por debajo del floor teórico (13.3×) incorporando descuento adicional por: (1) tamaño mid-market EBITDA <$15M, (2) concentración geográfica LATAM, (3) menor liquidez vs deal bilateral.',
                    'justification': [
                        'Valio Ventures 2025: software EV/EBITDA público = 18.2–19.0× · descuento privado –30% → floor PE = 13.3×',
                        'Merlin ajuste adicional: EBITDA <$15M → descuento mid-market –2/–3 puntos vs large-cap → 10–11×',
                        'Con moderada prima por DQ/KYC vs software genérico: +1–2 puntos → 12× conservador',
                        'D&B PE buyout (Blackstone, 2019): 12× EBITDA — referencia floor para DQ maduro',
                        'LAVCA PE exits LATAM software rentable 2020–2024: rango 8–14× EBITDA',
                    ],
                },
                {
                    'label':'Base', 'multiple':16, 'ev':ebitda_2031*16, 'color':'#1d4ed8',
                    'buyer_type':'Comprador estratégico (Experian / TOTVS / Equifax LATAM)',
                    'desc':'Adquisición por player global buscando posición en DQ/KYC LATAM. Prima por sinergias de cross-sell, aceleración geográfica y acceso a base de clientes recurrentes con alto NPS. Múltiplo consistente con el rango Valio para adquisiciones estratégicas de software vertical.',
                    'justification': [
                        'Valio Ventures 2025: EV/EBITDA vertical software público = 18.2× · descuento –30% = 12.7× PE → prima estratégica +25% = 15.9× ≈ 16×',
                        'TOTVS ← Neoway (2021): ~15× EBITDA — deal LATAM DQ más comparable, mismo segmento',
                        'Experian ← Compuscan (2019): 14× EBITDA — expansión a mercado emergente líder, precedente directo',
                        'TransUnion ← CallCredit (2018): 13× EBITDA — compra de bureau regional por player global',
                        'Valio 2025 LATAM: AI/Data & IT Services ganaron relevancia en Q4 2025, sector en expansión activa',
                    ],
                },
                {
                    'label':'Optimista', 'multiple':20, 'ev':ebitda_2031*20, 'color':'#059669',
                    'buyer_type':'Proceso competitivo — ≥2 oferentes estratégicos',
                    'desc':'Subasta con múltiples oferentes (ej. Experian vs Equifax LATAM). Merlin como activo escaso: plataforma KYC certificada y activa en 9 países. El múltiplo alcanza el equivalente del benchmark público de software sin descuento — solo viable con fuerte competencia entre compradores.',
                    'justification': [
                        'Valio Ventures 2025: EV/EBITDA horizontal software público = 19.01× — ceiling teórico sin descuento de liquidez',
                        'Valio 2026 outlook: "upside limitado a premium assets" y "multiple expansion contained" — 20× es el techo realista, no el piso',
                        'Valio 2025: Fintech & Insurtech + SaaS = +50% del LatAm tech M&A en Q4 2025 → alta demanda por activos del sector',
                        'Prima proceso competitivo: +20–25% sobre deal bilateral (16× base) → 19.2–20× en subasta con 2+ oferentes',
                        'LexisNexis ← ThreatMetrix (2018): 18–20× EBITDA — KYC/identity con posición dominante, referencia para techo',
                        'Condición: Merlin debe demostrar liderazgo indiscutido en ≥3 países LATAM y margen EBITDA ≥30% en 2031',
                    ],
                },
            ]

            # ── Valio Ventures key data points (para display en UI) ───────────
            VALIO_DATA = {
                'source': 'Valio Ventures – Tech M&A Full Year Report 2025',
                'software_ev_ebitda_horizontal': 19.01,
                'software_ev_ebitda_vertical':   18.20,
                'private_public_discount_pct':   30,
                'implied_pe_floor_horizontal':   round(19.01 * 0.70, 1),
                'implied_pe_floor_vertical':     round(18.20 * 0.70, 1),
                'latam_tech_ma_growth_2025':     24,
                'latam_fintech_saas_share_pct':  50,
                'latam_total_transactions_2025': 3061,
                'latam_total_value_usdm_2025':   119793,
                'outlook_2026': 'Valuations stabilize with upside limited to premium assets. Multiple expansion expected to remain contained.',
                'merlin_multiple_range_implied':  '12–20× (PE floor: 13.3× → strategic: 16× → competitive: 20×)',
            }

            # ── Per-country revenue breakdown (uses DB params) ────────────────
            LATAM_YEARS = list(range(2026, 2032))
            # Use capture rates loaded from DB params
            CR = CAPTURE_RATES_FROM_CFG  # already loaded above

            con3 = db.connect()
            ce_rows = con3.execute(
                'SELECT country, SUM(company_count_in_vertical) as total FROM market_intelligence GROUP BY country'
            ).fetchall()
            con3.close()

            country_breakdown = []
            for ce in ce_rows:
                co     = ce['country']
                ticket = TICKETS.get(co) or AVG_TICKET_USD.get(co, 40000)
                total  = ce['total']
                tam    = total * ticket
                sam    = round(tam * 0.30)
                annual_rev     = [round(sam * cr) for cr in CR]
                annual_clients = [round(sam / ticket * cr) for cr in CR] if ticket else [0]*6
                country_breakdown.append({
                    'country':        co,
                    'avg_ticket_usd': ticket,
                    'entity_count':   total,
                    'tam_usd':        tam,
                    'sam_usd':        sam,
                    'som_y1_clients': annual_clients[0] if annual_clients else 0,
                    'latam_years':    LATAM_YEARS,
                    'annual_revenue': annual_rev,
                    'annual_clients': annual_clients,
                    'total_rev_2031': sum(annual_rev),
                })
            country_breakdown.sort(key=lambda x: x['tam_usd'], reverse=True)

            # ── Client growth projection (bottom-up) ──────────────────────────
            # AR organic: clients_billed × (1 + ar_growth)^yr  × ar_ticket
            ar_ticket = TICKETS.get('Argentina', 40000)
            client_growth = []
            cumulative_latam = 0
            for i, yr in enumerate(LATAM_YEARS):
                yrs_from_base = yr - 2025
                ar_cli = round(clients_billed * ((1 + ar_growth_pct/100) ** yrs_from_base))
                new_latam_cli = sum(
                    c['annual_clients'][i] for c in country_breakdown if c['country'] != 'Argentina'
                )
                cumulative_latam += new_latam_cli
                total_cli = ar_cli + cumulative_latam
                blended_ticket = (ar_cli * ar_ticket + cumulative_latam * 48000) / total_cli if total_cli else ar_ticket
                client_growth.append({
                    'year': yr, 'ar_clients': ar_cli,
                    'new_latam_clients': new_latam_cli,
                    'cumulative_latam': cumulative_latam,
                    'total_clients': total_cli,
                    'blended_ticket_usd': round(blended_ticket),
                    'client_based_revenue': round(total_cli * blended_ticket),
                })

            self._json({
                'base_2025': {
                    'revenue_usd':       round(revenue_2025),
                    'ebitda_usd':        round(ebitda_2025),
                    'ebitda_margin_pct': ebitda_margin,
                    'sm_spend_usd':      round(sm_2025),
                    'sm_pct':            sm_pct_2025,
                    'clients_active':    clients_active,
                    'clients_billed':    clients_billed,
                    'ar_growth_pct':     ar_growth_pct,
                },
                'projection': {
                    'years': years, 'revenue': revs, 'ebitda': ebitdas,
                    'ebitda_margin': margins, 'sm_pct': sm_pcts,
                    'ev_multiple': multiples, 'ev': evs, 'phase': phases,
                },
                'comparable_companies': COMPS,
                'ma_transactions': MA_COMPS,
                'exit_scenarios': SCENARIOS,
                'country_breakdown': country_breakdown,
                'avg_tickets': TICKETS,
                'client_growth': client_growth,
                'valio_validation': VALIO_DATA,
            })
            return True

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

            # ── Upload salary PDF ─────────────────────────────────────────
            if self.path == '/api/upload/salary-pdf':
                sess = self._require_auth('user')
                if not sess: return
                import base64, datetime as _dt2

                pdf_b64  = (body.get('pdf_base64', '') or '').strip()
                filename = (body.get('filename', '')    or '').strip()
                if not pdf_b64:
                    self._json({'error': 'pdf_base64 requerido'}, 400); return

                # Decode PDF bytes
                try:
                    pdf_bytes = base64.b64decode(pdf_b64)
                except Exception:
                    self._json({'error': 'Base64 inválido'}, 400); return

                # Determine year/month from filename: Sueldos MM-YY Ases.pdf
                ym_m = re.search(r'Sueldos\s+(\d{2})-(\d{2})', filename, re.I)
                if not ym_m:
                    # Try to get from body params
                    body_yr = body.get('year')
                    body_mo = body.get('month')
                    if body_yr and body_mo:
                        pdf_year  = int(body_yr)
                        pdf_month = int(body_mo)
                    else:
                        self._json({'error': 'No se pudo determinar año/mes del nombre de archivo. '
                                             'Use formato: Sueldos MM-AA Ases.pdf'}, 400)
                        return
                else:
                    pdf_month = int(ym_m.group(1))
                    pdf_year  = 2000 + int(ym_m.group(2))

                # Save PDF to Gestión del Talento folder
                gt_dir  = AR_DIR / 'Gestion del Talento'
                gt_dir.mkdir(parents=True, exist_ok=True)
                save_name = filename if filename.lower().endswith('.pdf') else f'Sueldos {str(pdf_month).zfill(2)}-{str(pdf_year)[-2:]} Ases.pdf'
                save_path = gt_dir / save_name
                with open(save_path, 'wb') as _f:
                    _f.write(pdf_bytes)
                gcs.upload_file(str(save_path), f'AR/Gestion del Talento/{save_name}')

                # Parse PDF
                emps = parse_sueldos_pdf(str(save_path))
                if not emps:
                    self._json({'error': 'No se encontraron empleados en el PDF. Verificá el formato.'}); return

                # Load into salary_details (salary_employees is read-only from here)
                con    = db.connect()
                loaded = 0
                errors = []

                for emp in emps:
                    legajo = emp['legajo']
                    name   = emp['name']

                    # Find or resolve employee name via legajo
                    se_row = con.execute(
                        "SELECT employee_name, area FROM salary_employees WHERE legajo=? AND country_code='AR'",
                        (legajo,)
                    ).fetchone()
                    pdf_area = emp.get('area', '')   # area derived from PDF sector field
                    if se_row:
                        emp_name = se_row['employee_name']
                        area     = se_row['area'] or pdf_area
                    else:
                        emp_name = name
                        se_row2 = con.execute(
                            "SELECT employee_name, area FROM salary_employees WHERE employee_name LIKE ? AND country_code='AR'",
                            (f'%{name[:10]}%',)
                        ).fetchone()
                        if se_row2:
                            emp_name = se_row2['employee_name']
                            area     = se_row2['area'] or pdf_area
                        else:
                            area = pdf_area

                    # account_code: salary_employees > previous salary_details > PDF sector mapping
                    se_ac = con.execute(
                        "SELECT account_code FROM salary_employees"
                        " WHERE employee_name=? AND country_code='AR'",
                        (emp_name,)
                    ).fetchone()
                    if se_ac and se_ac['account_code']:
                        account_code = se_ac['account_code']
                    else:
                        ac_row = con.execute(
                            "SELECT account_code FROM salary_details WHERE employee_name=? AND country_code='AR'"
                            " ORDER BY year DESC, month DESC LIMIT 1",
                            (emp_name,)
                        ).fetchone()
                        account_code = (ac_row['account_code'] if ac_row and ac_row['account_code']
                                        else _AREA_ACCOUNT.get(area, '4.2.1/02/01'))

                    try:
                        con.execute(
                            "INSERT INTO salary_details"
                            "(account_code,year,month,employee_name,area,amount_bruto,amount_no_rem,"
                            "amount_sac,amount_vac,amount_total,concepts_json,country_code)"
                            " VALUES(?,?,?,?,?,?,?,?,?,?,?,'AR')"
                            " ON CONFLICT(account_code,year,month,employee_name)"
                            " DO UPDATE SET area=excluded.area,amount_bruto=excluded.amount_bruto,"
                            "amount_no_rem=excluded.amount_no_rem,amount_sac=excluded.amount_sac,"
                            "amount_vac=excluded.amount_vac,amount_total=excluded.amount_total,"
                            "concepts_json=excluded.concepts_json",
                            (account_code, pdf_year, pdf_month, emp_name, area,
                             emp['bruto'], emp['no_rem'], emp['sac'], emp['vac'], emp['neto'],
                             json.dumps(emp.get('concepts', {})))
                        )
                        loaded += 1
                    except Exception as _e:
                        errors.append(f'{emp_name}: {_e}')

                    # Register employee if brand new — never overwrite manually maintained data
                    con.execute(
                        "INSERT OR IGNORE INTO salary_employees(employee_name,country_code) VALUES(?,?)",
                        (emp_name, 'AR')
                    )

                con.commit(); con.close()

                # Rebuild dashboard data
                try:
                    build_data()
                except Exception:
                    pass

                # ── Agente Auditor Contable ────────────────────────────────
                _audit_res = None
                try:
                    import audit_agent
                    _audit_res = audit_agent.audit_salary_upload(
                        country='AR',
                        year=pdf_year,
                        month=pdf_month,
                        filepath=str(save_path),
                        file_bytes=pdf_bytes,
                        parsed_emps=emps,
                        triggered_by=sess.get('email', 'user') if isinstance(sess, dict) else 'user',
                    )
                    print(f"[AuditAgent] Salary AR {pdf_year}/{pdf_month:02d} → {_audit_res['overall_status']} ({_audit_res['ok_count']}/{_audit_res['total_checks']} OK)")
                except Exception as _ae:
                    print(f"[AuditAgent] WARN error auditando sueldos: {_ae}")

                self._json({
                    'ok': True,
                    'loaded': loaded,
                    'year': pdf_year,
                    'month': pdf_month,
                    'filename': save_name,
                    'total_parsed': len(emps),
                    'errors': errors[:5],
                    'audit': _audit_res,
                }); return

            # ── CCT save-tope ─────────────────────────────────────────────
            if self.path == '/api/cct/save-tope':
                sess = self._require_auth('user')
                if not sess: return
                cct  = (body.get('cct',  '') or '').strip()
                tope = float(body.get('tope', 0) or 0)
                nota = (body.get('nota', '') or '').strip()
                if not cct or not tope:
                    self._json({'error': 'cct y tope requeridos'}, 400); return
                email = sess.get('email', 'manual') if isinstance(sess, dict) else 'manual'
                _cs   = db.connect()
                _cs.execute(
                    'INSERT INTO cct_topes(cct_code,tope,fuente,url,nota,saved_at,saved_by)'
                    ' VALUES(?,?,"Manual","",?,datetime("now"),?)'
                    ' ON CONFLICT(cct_code) DO UPDATE SET tope=excluded.tope,fuente=excluded.fuente,'
                    'nota=excluded.nota,saved_at=excluded.saved_at,saved_by=excluded.saved_by',
                    (cct, tope, nota, email)
                )
                _cs.commit(); _cs.close()
                self._json({'ok': True}); return

            # ── Transform Rules ETL ───────────────────────────────────────
            if self.path == '/api/modules/save':
                if not self._require_auth('admin'): return
                config_map = {}
                for m in _ALL_MODULES:
                    mid = m['id']
                    mc = body.get(mid, {})
                    if isinstance(mc, dict):
                        roles = [r for r in mc.get('roles', _ALL_ROLES) if r in _ALL_ROLES]
                        users = [int(u) for u in mc.get('users', []) if str(u).isdigit()]
                    else:
                        # backward compat: old bool format
                        roles = _ALL_ROLES if mc else []
                        users = []
                    config_map[mid] = {'roles': roles, 'users': users}
                _save_modules_config(config_map)
                self._json({'ok': True})
                return

            if self.path == '/api/transform-rules/save':
                if not self._require_auth('admin'): return
                import uuid as _uuid, datetime as _dt
                rule = {k: body.get(k) for k in ('id','name','country','provider_keyword',
                                                   'from_account','to_account','from_name','to_name',
                                                   'years','active','destinations','rule_type')}
                rules = _load_transform_rules()
                if rule.get('id'):
                    rules = [r for r in rules if r.get('id') != rule['id']]
                else:
                    rule['id'] = 'rule-' + _uuid.uuid4().hex[:8]
                    rule['created_at'] = _dt.datetime.utcnow().strftime('%Y-%m-%d')
                rule['active'] = bool(rule.get('active', True))
                rule.setdefault('years', 'all')
                rules.append(rule)
                _save_transform_rules(rules)
                self._json({'ok': True, 'id': rule['id']})
                return

            if self.path == '/api/transform-rules/delete':
                if not self._require_auth('admin'): return
                rule_id = (body.get('id') or '').strip()
                if not rule_id:
                    self._json({'error': 'id requerido'}, 400); return
                rules = [r for r in _load_transform_rules() if r.get('id') != rule_id]
                _save_transform_rules(rules)
                self._json({'ok': True})
                return

            # ── Users management (superadmin only) ────────────────────────
            if self.path in ('/api/users/role', '/api/users/toggle', '/api/users/add',
                             '/api/users/update', '/api/users/delete', '/api/permissions/save',
                             '/api/users/impersonate'):
                self._handle_users_post(body); return

            # ── US License Sales ABM ──────────────────────────────────────
            if self.path == '/api/us/sales/save':
                if not self._require_auth('admin'): return
                row_id  = body.get('id')
                year    = int(body.get('year', 2026))
                month   = int(body.get('month', 1))
                client  = (body.get('client') or '').strip()
                desc    = (body.get('description') or '').strip()
                amt     = float(body.get('amount_usd') or 0)
                inv_num = (body.get('invoice_number') or '').strip()
                con = db.connect()
                now = __import__('datetime').datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S')
                if row_id:
                    con.execute(
                        'UPDATE us_license_sales SET year=?,month=?,client=?,description=?,amount_usd=?,invoice_number=?,updated_at=? WHERE id=?',
                        (year, month, client, desc, amt, inv_num, now, row_id)
                    )
                else:
                    con.execute(
                        'INSERT INTO us_license_sales(year,month,client,description,amount_usd,invoice_number,updated_at) VALUES(?,?,?,?,?,?,?)',
                        (year, month, client, desc, amt, inv_num, now)
                    )
                con.commit(); con.close()
                self._json({'ok': True})
                return

            if self.path == '/api/us/sales/delete':
                if not self._require_auth('admin'): return
                row_id = body.get('id')
                if not row_id:
                    self._json({'error': 'id requerido'}, 400); return
                con = db.connect()
                con.execute('DELETE FROM us_license_sales WHERE id=?', (row_id,))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            if self.path == '/api/mx/sales/save':
                if not self._require_auth('admin'): return
                row_id  = body.get('id')
                year    = int(body.get('year', 2026))
                month   = int(body.get('month', 1))
                client  = (body.get('client') or '').strip()
                rfc     = (body.get('rfc_receptor') or '').strip()
                desc    = (body.get('description') or '').strip()
                amt_mxn = float(body.get('amount_mxn') or 0)
                tc      = float(body.get('tc_mxn_usd') or 0)
                amt_usd = round(amt_mxn / tc, 2) if tc else float(body.get('amount_usd') or 0)
                inv_num = (body.get('invoice_number') or '').strip()
                folio   = (body.get('folio_fiscal') or '').strip()
                inv_date= (body.get('invoice_date') or f'{year}-{month:02d}-01').strip()
                con = db.connect()
                now = __import__('datetime').datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S')
                if row_id:
                    con.execute(
                        'UPDATE mx_license_sales SET year=?,month=?,invoice_date=?,client=?,rfc_receptor=?,'
                        'description=?,amount_mxn=?,tc_mxn_usd=?,amount_usd=?,invoice_number=?,folio_fiscal=?,updated_at=? WHERE id=?',
                        (year, month, inv_date, client, rfc, desc, amt_mxn, tc, amt_usd, inv_num, folio, now, row_id)
                    )
                else:
                    con.execute(
                        'INSERT INTO mx_license_sales(year,month,invoice_date,client,rfc_receptor,description,'
                        'amount_mxn,tc_mxn_usd,amount_usd,invoice_number,folio_fiscal,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                        (year, month, inv_date, client, rfc, desc, amt_mxn, tc, amt_usd, inv_num, folio, now)
                    )
                con.commit(); con.close()
                self._json({'ok': True})
                return

            if self.path == '/api/mx/sales/delete':
                if not self._require_auth('admin'): return
                row_id = body.get('id')
                if not row_id:
                    self._json({'error': 'id requerido'}, 400); return
                con = db.connect()
                con.execute('DELETE FROM mx_license_sales WHERE id=?', (row_id,))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            if self.path == '/api/us/sales/upload-pdf':
                if not self._require_auth('admin'): return
                import base64 as _b64
                files_list = body.get('files', [])
                if not files_list:
                    self._json({'ok': False, 'error': 'No files received'}); return
                inserted = 0; errors = []
                con = db.connect()
                now = __import__('datetime').datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S')
                import tempfile as _tempfile
                for f in files_list:
                    fname = f.get('filename', 'invoice.pdf')
                    try:
                        pdf_bytes = _b64.b64decode(f['pdf_base64'])
                        with _tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
                            tmp.write(pdf_bytes); tmp_path = tmp.name
                        if gcs.enabled():
                            gcs.upload_bytes(pdf_bytes, f'EEUU/Ventas/{fname}')
                        inv = _parse_invoice_us(tmp_path)
                        try: os.unlink(tmp_path)
                        except: pass
                        if not inv:
                            errors.append(f'{fname}: no se pudo parsear'); continue
                        exists = con.execute('SELECT id FROM us_license_sales WHERE invoice_number=?',
                                            (inv['invoice_number'],)).fetchone()
                        if exists:
                            errors.append(f'{fname}: duplicado'); continue
                        con.execute(
                            'INSERT INTO us_license_sales(year,month,client,description,amount_usd,invoice_number,updated_at) VALUES(?,?,?,?,?,?,?)',
                            (inv['year'], inv['month'], inv['client'], inv['description'], inv['amount_usd'], inv['invoice_number'], now)
                        )
                        inserted += 1
                    except Exception as e:
                        errors.append(f'{fname}: {e}')
                con.commit(); con.close()
                self._json({'ok': True, 'inserted': inserted, 'errors': errors})
                return

            if self.path == '/api/mx/sales/upload-cfdi':
                if not self._require_auth('admin'): return
                import base64 as _b64
                import tempfile as _tempfile
                files_list = body.get('files', [])
                if not files_list:
                    self._json({'ok': False, 'error': 'No files received'}); return
                inserted = 0; errors = []
                con = db.connect()
                now = __import__('datetime').datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S')
                for f in files_list:
                    fname = f.get('filename', 'cfdi.pdf')
                    try:
                        pdf_bytes = _b64.b64decode(f['pdf_base64'])
                        with _tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
                            tmp.write(pdf_bytes); tmp_path = tmp.name
                        if gcs.enabled():
                            gcs.upload_bytes(pdf_bytes, f'MX/Ventas/{fname}')
                        inv = _parse_cfdi_mx(tmp_path)
                        try: os.unlink(tmp_path)
                        except: pass
                        if not inv:
                            errors.append(f'{fname}: no se pudo parsear'); continue
                        yr, mo = inv['year'], inv['month']
                        if inv.get('folio_fiscal'):
                            exists = con.execute('SELECT id FROM mx_license_sales WHERE folio_fiscal=?',
                                               (inv['folio_fiscal'],)).fetchone()
                            if exists:
                                errors.append(f'{fname}: duplicado (folio ya cargado)'); continue
                        con.execute(
                            'INSERT INTO mx_license_sales(year,month,invoice_date,client,rfc_receptor,'
                            'description,amount_mxn,tc_mxn_usd,amount_usd,invoice_number,folio_fiscal,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
                            (yr, mo, inv['invoice_date'], inv['client'], inv['rfc_receptor'],
                             inv['description'], inv['amount_mxn'], inv['tc_mxn_usd'], inv['amount_usd'],
                             inv['invoice_number'], inv['folio_fiscal'], now)
                        )
                        inserted += 1
                    except Exception as e:
                        errors.append(f'{fname}: {e}')
                con.commit(); con.close()
                self._json({'ok': True, 'inserted': inserted, 'errors': errors})
                return

            # ── Merlin Sales ABM ──────────────────────────────────────────
            if self.path == '/api/merlin/industries/save':
                if not self._require_auth('admin'): return
                rid     = body.get('id')
                code    = (body.get('code') or '').strip().lower()
                name_es = (body.get('name_es') or '').strip()
                name_en = (body.get('name_en') or '').strip()
                color   = (body.get('color') or '#94a3b8').strip()
                active  = int(body.get('is_active', 1))
                if not code or not name_es:
                    self._json({'error':'code y nombre requeridos'}, 400); return
                con = db.connect()
                if rid:
                    con.execute('UPDATE merlin_industries SET code=?,name_es=?,name_en=?,color=?,is_active=? WHERE id=?',
                                (code, name_es, name_en, color, active, rid))
                else:
                    cur = con.execute('INSERT INTO merlin_industries(code,name_es,name_en,color,is_active) VALUES(?,?,?,?,?)',
                                      (code, name_es, name_en, color, active))
                    rid = cur.lastrowid
                con.commit(); con.close()
                self._json({'ok': True, 'id': rid}); return

            if self.path == '/api/merlin/industries/delete':
                if not self._require_auth('admin'): return
                rid = body.get('id')
                if not rid: self._json({'error':'id requerido'}, 400); return
                con = db.connect()
                in_use = con.execute('SELECT COUNT(*) FROM merlin_clients WHERE industry=(SELECT code FROM merlin_industries WHERE id=?)', (rid,)).fetchone()[0]
                if in_use:
                    con.close()
                    self._json({'error': f'No se puede eliminar: {in_use} cliente(s) usan esta industria'}, 409); return
                con.execute('DELETE FROM merlin_industries WHERE id=?', (rid,))
                con.commit(); con.close()
                self._json({'ok': True}); return

            if self.path == '/api/merlin/clients/save':
                if not self._require_auth('admin'): return
                rid        = body.get('id')
                name       = (body.get('name') or '').strip()
                if not name: self._json({'error':'Nombre requerido'},400); return
                ind        = (body.get('industry') or 'other').strip()
                seg        = (body.get('segment') or '').strip()
                cc         = (body.get('country_code') or '').strip().upper()
                notes      = (body.get('notes') or '').strip()
                active     = int(body.get('is_active', 1))
                fecha_alta = (body.get('fecha_alta') or '').strip() or None
                con = db.connect()
                if rid:
                    con.execute(
                        'UPDATE merlin_clients SET name=?,country_code=?,industry=?,segment=?,is_active=?,notes=?,fecha_alta=? WHERE id=?',
                        (name, cc, ind, seg, active, notes, fecha_alta, rid))
                else:
                    cur = con.execute(
                        'INSERT INTO merlin_clients(name,country_code,industry,segment,is_active,notes,fecha_alta) VALUES(?,?,?,?,?,?,?)',
                        (name, cc, ind, seg, active, notes, fecha_alta))
                    rid = cur.lastrowid
                con.commit(); con.close()
                self._json({'ok': True, 'id': rid}); return

            if self.path == '/api/merlin/clients/delete':
                if not self._require_auth('admin'): return
                rid = body.get('id')
                if not rid: self._json({'error':'id requerido'},400); return
                delete_sales = body.get('delete_sales', False)
                con = db.connect()
                if delete_sales:
                    con.execute('DELETE FROM merlin_devengo WHERE client_id=?', (rid,))
                    con.execute('DELETE FROM merlin_sales   WHERE client_id=?', (rid,))
                con.execute('DELETE FROM merlin_clients WHERE id=?', (rid,))
                con.commit(); con.close()
                self._json({'ok': True}); return

            if self.path == '/api/merlin/sales/save':
                if not self._require_auth('admin'): return
                rid      = body.get('id')
                year     = int(body.get('year', 2026))
                month    = int(body.get('month', 1))
                client_id= int(body.get('client_id', 0))
                if not client_id: self._json({'error':'cliente requerido'},400); return
                entity   = (body.get('entity') or 'US').strip()
                pt       = (body.get('product_type') or 'license_payg').strip()
                desc     = (body.get('description') or '').strip()
                currency = (body.get('currency') or 'USD').strip()
                amt_l    = float(body.get('amount_local') or 0)
                amt_usd  = float(body.get('amount_usd') or 0)
                tc_val   = body.get('tc'); tc_val = float(tc_val) if tc_val else None
                inv_num  = (body.get('invoice_number') or '').strip()
                inv_date = (body.get('invoice_date') or '').strip()
                is_rec   = int(body.get('is_recurring', 1))
                now = __import__('datetime').datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S')
                con = db.connect()
                if rid:
                    con.execute('''UPDATE merlin_sales SET year=?,month=?,invoice_date=?,entity=?,
                        client_id=?,product_type=?,description=?,currency=?,amount_local=?,
                        amount_usd=?,tc=?,invoice_number=?,is_recurring=?,updated_at=? WHERE id=?''',
                        (year,month,inv_date,entity,client_id,pt,desc,currency,amt_l,amt_usd,tc_val,inv_num,is_rec,now,rid))
                else:
                    con.execute('''INSERT INTO merlin_sales(year,month,invoice_date,entity,client_id,
                        product_type,description,currency,amount_local,amount_usd,tc,invoice_number,is_recurring,updated_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                        (year,month,inv_date,entity,client_id,pt,desc,currency,amt_l,amt_usd,tc_val,inv_num,is_rec,now))
                con.commit(); con.close()
                self._json({'ok': True}); return

            if self.path == '/api/merlin/sales/delete':
                if not self._require_auth('admin'): return
                rid = body.get('id')
                if not rid: self._json({'error':'id requerido'},400); return
                con = db.connect()
                con.execute('DELETE FROM merlin_sales WHERE id=?', (rid,))
                con.commit(); con.close()
                self._json({'ok': True}); return

            if self.path == '/api/merlin/sales/backfill-tc':
                if not self._require_auth('admin'): return
                con = db.connect()
                # Build invoice_number → pdf_path index: local first, then GCS
                pdf_index: dict = {}  # stem.upper() → local_path or 'gcs:KEY'
                ventas_root = AR_DIR / 'Ventas'
                if ventas_root.exists():
                    for lp in ventas_root.rglob('*.pdf'):
                        pdf_index[lp.stem.upper()] = str(lp)
                # Also index from GCS (fills in anything not found locally)
                if gcs.enabled():
                    for blob in gcs.list_files('AR/Ventas/'):
                        if blob['name'].lower().endswith('.pdf'):
                            stem = Path(blob['name']).stem.upper()
                            if stem not in pdf_index:
                                pdf_index[stem] = 'gcs:' + blob['name']
                rows = con.execute(
                    "SELECT id, invoice_number, currency, amount_usd, amount_local, tc, invoice_date, year, month "
                    "FROM merlin_sales WHERE entity='AR' ORDER BY invoice_date"
                ).fetchall()
                updated = 0; skipped = 0; from_pdf = 0; from_bna = 0; errors = []
                _temps = []
                for r in rows:
                    try:
                        cur = r['currency'] or 'USD'
                        fecha = (r['invoice_date'] or '').strip()[:10]
                        if not fecha:
                            yr = r['year'] or 2026; mo = r['month'] or 1
                            fecha = f'{yr}-{mo:02d}-15'
                        tc_pdf = None
                        inv_key = (r['invoice_number'] or '').upper().replace('/', '-')
                        entry = pdf_index.get(inv_key)
                        if entry:
                            if entry.startswith('gcs:'):
                                tmp = gcs.download_to_temp(entry[4:])
                                if tmp:
                                    _temps.append(tmp)
                                    entry = tmp
                                else:
                                    entry = None
                            if entry:
                                try:
                                    parsed = parse_invoice_pdf(entry)
                                    if parsed and parsed.get('tc_pdf'):
                                        tc_pdf = parsed['tc_pdf']
                                except Exception:
                                    pass
                        if tc_pdf:
                            tc = tc_pdf; from_pdf += 1
                        else:
                            tc = get_bna_rate_for_date(con, fecha); from_bna += 1
                        if cur == 'USD':
                            amt_usd = r['amount_usd'] or 0
                            amt_local = round(amt_usd * tc, 2)
                        else:
                            amt_local = r['amount_local'] or 0
                            amt_usd = round(amt_local / tc, 2) if tc else 0
                        con.execute(
                            'UPDATE merlin_sales SET tc=?, amount_usd=?, amount_local=? WHERE id=?',
                            (tc, amt_usd, amt_local, r['id'])
                        )
                        updated += 1
                    except Exception as e:
                        errors.append(f"id={r['id']}: {e}"); skipped += 1
                con.commit(); con.close()
                # Cleanup temp files from GCS downloads
                for t in _temps:
                    try: __import__('os').unlink(t)
                    except Exception: pass
                self._json({'ok': True, 'updated': updated, 'from_pdf': from_pdf,
                            'from_bna': from_bna, 'skipped': skipped, 'errors': errors[:10]}); return

            # ── Areas: save (create / update) ────────────────────────────
            if self.path == '/api/areas/save':
                if not self._require_auth('admin'): return
                code         = (body.get('code', '') or '').strip().upper()
                name         = (body.get('name', '') or '').strip()
                color        = (body.get('color', '#64748b') or '#64748b').strip()
                old_code     = (body.get('old_code', '') or '').strip().upper()
                division_code= (body.get('division_code', '') or '').strip().upper() or None
                manager_emp   = (body.get('manager_emp', '') or '').strip() or None
                is_ceo_direct = 1 if body.get('is_ceo_direct') else 0
                sort_order    = int(body.get('sort_order', 0) or 0)
                country       = (body.get('country_code', 'AR') or 'AR').strip()
                if not code or not name:
                    self._json({'ok': False, 'error': 'Código y nombre son requeridos'}); return
                if len(code) > 8:
                    self._json({'ok': False, 'error': 'Código máximo 8 caracteres'}); return
                con = db.connect()
                if old_code and old_code != code:
                    con.execute("UPDATE salary_details SET area=? WHERE area=? AND country_code=?",
                                (code, old_code, country))
                    con.execute("DELETE FROM salary_areas WHERE code=? AND country_code=?",
                                (old_code, country))
                con.execute(
                    "INSERT INTO salary_areas (code, name, color, division_code, sort_order, country_code, manager_emp, is_ceo_direct)"
                    " VALUES (?,?,?,?,?,?,?,?)"
                    " ON CONFLICT(code, country_code) DO UPDATE SET"
                    "   name=excluded.name, color=excluded.color,"
                    "   division_code=excluded.division_code,"
                    "   sort_order=excluded.sort_order,"
                    "   manager_emp=excluded.manager_emp,"
                    "   is_ceo_direct=excluded.is_ceo_direct",
                    (code, name, color, division_code, sort_order, country, manager_emp, is_ceo_direct))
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

            # ── Divisions: save (create / update) ────────────────────────
            if self.path == '/api/divisions/save':
                if not self._require_auth('admin'): return
                code      = (body.get('code', '') or '').strip().upper()
                name      = (body.get('name', '') or '').strip()
                subtitle  = (body.get('subtitle', '') or '').strip()
                color_cls = (body.get('color_class', 'op') or 'op').strip()
                dir_emp   = (body.get('director_emp', '') or '').strip().upper() or None
                dir_title = (body.get('director_title', '') or '').strip() or None
                sort_ord  = int(body.get('sort_order', 0) or 0)
                old_code  = (body.get('old_code', '') or '').strip().upper()
                country   = (body.get('country_code', 'AR') or 'AR').strip()
                if not code or not name:
                    self._json({'ok': False, 'error': 'Código y nombre son requeridos'}); return
                con = db.connect()
                if old_code and old_code != code:
                    con.execute("UPDATE salary_areas SET division_code=? WHERE division_code=? AND country_code=?",
                                (code, old_code, country))
                    con.execute("DELETE FROM org_divisions WHERE code=? AND country_code=?", (old_code, country))
                con.execute(
                    "INSERT INTO org_divisions (code, country_code, name, subtitle, color_class,"
                    " director_emp, director_title, sort_order)"
                    " VALUES (?,?,?,?,?,?,?,?)"
                    " ON CONFLICT(code, country_code) DO UPDATE SET"
                    "   name=excluded.name, subtitle=excluded.subtitle,"
                    "   color_class=excluded.color_class, director_emp=excluded.director_emp,"
                    "   director_title=excluded.director_title, sort_order=excluded.sort_order",
                    (code, country, name, subtitle, color_cls, dir_emp, dir_title, sort_ord))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Divisions: delete ─────────────────────────────────────────
            if self.path == '/api/divisions/delete':
                if not self._require_auth('admin'): return
                code    = (body.get('code', '') or '').strip().upper()
                country = (body.get('country_code', 'AR') or 'AR').strip()
                if not code: self._json({'ok': False, 'error': 'Falta código'}); return
                con = db.connect()
                # Count only real visible areas (exclude orphaned is_direction rows)
                n = con.execute(
                    "SELECT COUNT(*) FROM salary_areas"
                    " WHERE division_code=? AND country_code=?"
                    "   AND (is_direction IS NULL OR is_direction=0)"
                    "   AND code NOT IN ('DIR')",
                    (code, country)).fetchone()[0]
                if n > 0:
                    con.close()
                    self._json({'ok': False, 'error': f'La división tiene {n} área(s) asignada(s). Reasignálas o eliminá las áreas primero.'}); return
                # Purge orphaned is_direction rows that belonged to this division
                con.execute(
                    "DELETE FROM salary_areas WHERE division_code=? AND country_code=? AND is_direction=1",
                    (code, country))
                con.execute("DELETE FROM org_divisions WHERE code=? AND country_code=?", (code, country))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Roles: save (create / update) ─────────────────────────────
            if self.path == '/api/roles/save':
                if not self._require_auth('admin'): return
                code    = (body.get('code', '') or '').strip().upper()
                name    = (body.get('name', '') or '').strip()
                desc    = (body.get('description', '') or '').strip() or None
                active  = int(bool(body.get('is_active', True)))
                old_id  = body.get('id')
                if not code or not name:
                    self._json({'ok': False, 'error': 'Código y nombre son requeridos'}); return
                con = db.connect()
                if old_id:
                    con.execute(
                        "UPDATE org_roles SET code=?, name=?, description=?, is_active=? WHERE id=?",
                        (code, name, desc, active, old_id))
                else:
                    con.execute(
                        "INSERT INTO org_roles (code, name, description, is_active) VALUES (?,?,?,?)",
                        (code, name, desc, active))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Roles: delete ──────────────────────────────────────────────
            if self.path == '/api/roles/delete':
                if not self._require_auth('admin'): return
                role_id = body.get('id')
                if not role_id: self._json({'ok': False, 'error': 'Falta id'}); return
                con = db.connect()
                con.execute("DELETE FROM org_roles WHERE id=?", (role_id,))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Células: save (create / update) ──────────────────────────
            if self.path == '/api/celulas/save':
                if not self._require_auth('admin'): return
                cel_id       = body.get('id')
                code         = (body.get('code', '') or '').strip().upper()
                name         = (body.get('name', '') or '').strip()
                description  = (body.get('description', '') or '').strip() or None
                purpose      = (body.get('purpose', '') or '').strip() or None
                created_date = (body.get('created_date', '') or '').strip() or None
                end_date     = (body.get('end_date', '') or '').strip() or None
                is_active    = int(bool(body.get('is_active', True)))
                country      = (body.get('country_code', 'AR') or 'AR').strip()
                if not code or not name:
                    self._json({'ok': False, 'error': 'Código y nombre son requeridos'}); return
                con = db.connect()
                if cel_id:
                    con.execute(
                        "UPDATE org_celulas SET code=?, name=?, description=?, purpose=?,"
                        " created_date=?, end_date=?, is_active=? WHERE id=?",
                        (code, name, description, purpose, created_date, end_date, is_active, cel_id))
                else:
                    con.execute(
                        "INSERT INTO org_celulas (code, country_code, name, description, purpose, created_date, end_date, is_active)"
                        " VALUES (?,?,?,?,?,?,?,?)",
                        (code, country, name, description, purpose, created_date, end_date, is_active))
                    cel_id = con.execute("SELECT last_insert_rowid()").fetchone()[0]
                con.commit(); con.close()
                self._json({'ok': True, 'id': cel_id})
                return

            # ── Células: delete ───────────────────────────────────────────
            if self.path == '/api/celulas/delete':
                if not self._require_auth('admin'): return
                cel_id = body.get('id')
                if not cel_id: self._json({'ok': False, 'error': 'Falta id'}); return
                con = db.connect()
                con.execute("DELETE FROM org_celulas WHERE id=?", (cel_id,))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Células: add member ───────────────────────────────────────
            if self.path == '/api/celulas/members/add':
                if not self._require_auth('admin'): return
                cel_id        = body.get('celula_id')
                employee_name = (body.get('employee_name', '') or '').strip()
                role_in_cel   = (body.get('role_in_celula', '') or '').strip() or None
                joined_date   = (body.get('joined_date', '') or '').strip() or None
                if not cel_id or not employee_name:
                    self._json({'ok': False, 'error': 'Faltan datos'}); return
                con = db.connect()
                con.execute(
                    "INSERT OR REPLACE INTO org_celula_members (celula_id, employee_name, role_in_celula, joined_date)"
                    " VALUES (?,?,?,?)",
                    (cel_id, employee_name, role_in_cel, joined_date))
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Células: remove member ────────────────────────────────────
            if self.path == '/api/celulas/members/remove':
                if not self._require_auth('admin'): return
                cel_id        = body.get('celula_id')
                employee_name = (body.get('employee_name', '') or '').strip()
                if not cel_id or not employee_name:
                    self._json({'ok': False, 'error': 'Faltan datos'}); return
                con = db.connect()
                con.execute("DELETE FROM org_celula_members WHERE celula_id=? AND employee_name=?",
                            (cel_id, employee_name))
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
                proveedor = (body.get('proveedor_complemento', '') or '').strip().upper() or None
                if not emp or not area:
                    self._json({'ok': False, 'error': 'Nombre y área son requeridos'}); return
                con = db.connect()
                try:
                    existing = con.execute(
                        "SELECT COUNT(*) FROM salary_details"
                        " WHERE employee_name=? AND year=? AND month=? AND country_code=?",
                        (emp, year, month, country)).fetchone()[0]
                    if existing:
                        self._json({'ok': False, 'error': 'Ya existe un registro para ese colaborador en ese período'}); return
                    con.execute(
                        "INSERT INTO salary_details"
                        " (account_code, employee_name, area, year, month,"
                        "  amount_bruto, amount_no_rem, amount_sac, amount_vac, amount_total, amount_complemento, country_code)"
                        " VALUES ('',?,?,?,?,0,0,0,0,0,0,?)",
                        (emp, area, year, month, country))
                    con.execute(
                        "INSERT INTO salary_employees (employee_name, country_code, is_active, proveedor_complemento, area)"
                        " VALUES (?,?,1,?,?)"
                        " ON CONFLICT(employee_name, country_code) DO UPDATE SET"
                        "   proveedor_complemento=COALESCE(excluded.proveedor_complemento, proveedor_complemento),"
                        "   area=excluded.area",
                        (emp, country, proveedor, area))
                    con.commit()
                    self._json({'ok': True})
                finally:
                    con.close()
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
                try:
                    con.execute(
                        "INSERT INTO salary_employees (employee_name, country_code, is_active)"
                        " VALUES (?,?,?)"
                        " ON CONFLICT(employee_name, country_code) DO UPDATE SET is_active=excluded.is_active",
                        (emp, country, is_active))
                    con.commit()
                    self._json({'ok': True})
                finally:
                    con.close()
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
                try:
                    con.execute(
                        "INSERT INTO salary_employees (employee_name, country_code, is_active, proveedor_complemento)"
                        " VALUES (?,?,1,?)"
                        " ON CONFLICT(employee_name, country_code) DO UPDATE SET"
                        "   proveedor_complemento=excluded.proveedor_complemento",
                        (emp, country, proveedor))
                    con.commit()
                    # Auto-sync this employee's complement from transactions
                    synced = 0
                    if proveedor:
                        country_row = con.execute("SELECT id FROM countries WHERE code=?", (country,)).fetchone()
                        if country_row:
                            cid = country_row[0]
                            sd_rows = con.execute(
                                "SELECT id, year, month FROM salary_details"
                                " WHERE employee_name=? AND country_code=?",
                                (emp, country)
                            ).fetchall()
                            # Multi-word LIKE: each word matched independently (handles reversed name order)
                            prov_words = [w for w in proveedor.upper().split() if len(w) >= 4] or [proveedor.upper()]
                            like_sql = ' AND '.join(['UPPER(description) LIKE ?' for _ in prov_words])
                            like_vals = [f'%{w}%' for w in prov_words]
                            for sd in sd_rows:
                                total = con.execute(
                                    f"SELECT COALESCE(SUM(amount_local),0) FROM transactions"
                                    f" WHERE country_id=? AND year=? AND month=?"
                                    f"   AND {like_sql}",
                                    (cid, sd['year'], sd['month'], *like_vals)
                                ).fetchone()[0]
                                if total > 0:
                                    con.execute(
                                        "UPDATE salary_details SET amount_complemento=? WHERE id=?",
                                        (total, sd['id'])
                                    )
                                    synced += 1
                            if synced:
                                con.commit()
                    self._json({'ok': True, 'synced': synced})
                finally:
                    con.close()
                return

            # ── Employees: full edit (name + status + provider + area) ──────
            if self.path == '/api/employees/full-update':
                if not self._require_auth('admin'): return
                old_name  = (body.get('old_name', '') or '').strip()
                new_name  = (body.get('new_name', '') or '').strip().upper()
                new_area  = (body.get('new_area', '') or '').strip().upper()
                old_area  = (body.get('old_area', '') or '').strip().upper()
                is_active = int(bool(body.get('is_active', True)))
                proveedor     = (body.get('proveedor_complemento', '') or '').strip().upper() or None
                role_code     = (body.get('role_code', '') or '').strip().upper() or None
                legajo        = (body.get('legajo', '') or '').strip() or None
                division_code = (body.get('division_code', '') or '').strip().upper() or None
                fecha_baja    = (body.get('fecha_baja', '') or '').strip() or None
                fecha_ingreso = (body.get('fecha_ingreso', '') or '').strip() or None
                from_ym       = int(body.get('from_ym', 0) or 0)
                if not old_name:
                    self._json({'ok': False, 'error': 'Falta nombre original'}); return
                effective_name = new_name if new_name else old_name
                con = db.connect()
                affected = 0
                try:
                    # 1. Rename in salary_details if name changed
                    if new_name and new_name != old_name:
                        cur = con.execute(
                            "UPDATE salary_details SET employee_name=? WHERE employee_name=? AND country_code='AR'",
                            (new_name, old_name))
                        affected += cur.rowcount
                        # Rename in salary_employees (PK rename: delete + insert)
                        existing = con.execute(
                            "SELECT is_active, proveedor_complemento FROM salary_employees"
                            " WHERE employee_name=? AND country_code='AR'", (old_name,)).fetchone()
                        if existing:
                            con.execute("DELETE FROM salary_employees WHERE employee_name=? AND country_code='AR'", (old_name,))
                            con.execute(
                                "INSERT INTO salary_employees (employee_name, country_code, is_active, proveedor_complemento)"
                                " VALUES (?,?,?,?)", (new_name, 'AR', existing[0], existing[1]))
                    # 2. Update area in salary_details
                    # is_clearing: switching to direction mode (division_code set, new_area empty)
                    is_clearing_area = bool(division_code) and not new_area
                    if is_clearing_area:
                        # Director mode: set area='DIR' placeholder so it shows correctly
                        if from_ym:
                            yr, mo = divmod(from_ym, 100)
                            cur = con.execute(
                                "UPDATE salary_details SET area='DIR' WHERE employee_name=? AND country_code='AR'"
                                " AND (year>? OR (year=? AND month>=?))",
                                (effective_name, yr, yr, mo))
                        else:
                            cur = con.execute(
                                "UPDATE salary_details SET area='DIR' WHERE employee_name=? AND country_code='AR'",
                                (effective_name,))
                        affected += cur.rowcount
                    elif new_area and new_area != old_area:
                        if from_ym and old_area:
                            yr, mo = divmod(from_ym, 100)
                            cur = con.execute(
                                "UPDATE salary_details SET area=? WHERE employee_name=? AND area=? AND country_code='AR'"
                                " AND (year>? OR (year=? AND month>=?))",
                                (new_area, effective_name, old_area, yr, yr, mo))
                        elif old_area:
                            cur = con.execute(
                                "UPDATE salary_details SET area=? WHERE employee_name=? AND area=? AND country_code='AR'",
                                (new_area, effective_name, old_area))
                        else:
                            cur = con.execute(
                                "UPDATE salary_details SET area=? WHERE employee_name=? AND country_code='AR'",
                                (new_area, effective_name))
                        affected += cur.rowcount
                    # 3. Update status, provider, role, legajo, division, and area in salary_employees
                    canonical_area = 'DIR' if is_clearing_area else (new_area if new_area else old_area)
                    con.execute(
                        "INSERT INTO salary_employees (employee_name, country_code, is_active, proveedor_complemento, area, role_code, legajo, division_code, fecha_baja, fecha_ingreso)"
                        " VALUES (?,?,?,?,?,?,?,?,?,?)"
                        " ON CONFLICT(employee_name, country_code) DO UPDATE SET"
                        "   is_active=excluded.is_active,"
                        "   proveedor_complemento=excluded.proveedor_complemento,"
                        "   area=excluded.area,"
                        "   role_code=excluded.role_code,"
                        "   legajo=excluded.legajo,"
                        "   division_code=excluded.division_code,"
                        "   fecha_baja=excluded.fecha_baja,"
                        "   fecha_ingreso=excluded.fecha_ingreso",
                        (effective_name, 'AR', is_active, proveedor, canonical_area, role_code, legajo, division_code, fecha_baja, fecha_ingreso))
                    con.commit()
                    # Auto-sync complemento if proveedor is set
                    synced = 0
                    if proveedor:
                        country_row = con.execute("SELECT id FROM countries WHERE code='AR'").fetchone()
                        if country_row:
                            cid = country_row[0]
                            sd_rows = con.execute(
                                "SELECT id, year, month FROM salary_details"
                                " WHERE employee_name=? AND country_code='AR'",
                                (effective_name,)
                            ).fetchall()
                            # Multi-word LIKE: each word matched independently (handles reversed name order)
                            prov_words = [w for w in proveedor.upper().split() if len(w) >= 4] or [proveedor.upper()]
                            like_sql = ' AND '.join(['UPPER(description) LIKE ?' for _ in prov_words])
                            like_vals = [f'%{w}%' for w in prov_words]
                            for sd in sd_rows:
                                total = con.execute(
                                    f"SELECT COALESCE(SUM(amount_local),0) FROM transactions"
                                    f" WHERE country_id=? AND year=? AND month=?"
                                    f"   AND {like_sql}",
                                    (cid, sd['year'], sd['month'], *like_vals)
                                ).fetchone()[0]
                                if total > 0:
                                    con.execute(
                                        "UPDATE salary_details SET amount_complemento=? WHERE id=?",
                                        (total, sd['id'])
                                    )
                                    synced += 1
                            if synced:
                                con.commit()
                    self._json({'ok': True, 'affected': affected, 'new_name': effective_name, 'synced': synced})
                finally:
                    con.close()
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
                    # Multi-word LIKE: each word matched independently (handles reversed name order)
                    kw_words = [w for w in keyword.upper().split() if len(w) >= 4] or [keyword.upper()]
                    kw_like_sql = ' AND '.join(['UPPER(description) LIKE ?' for _ in kw_words])
                    kw_like_vals = [f'%{w}%' for w in kw_words]
                    # Find all salary_details rows for this employee
                    sd_rows = con.execute(
                        "SELECT id, area, year, month FROM salary_details"
                        " WHERE employee_name=? AND country_code=?",
                        (emp_name, country)
                    ).fetchall()
                    for sd in sd_rows:
                        # Sum matching transactions for same month
                        total = con.execute(
                            f"SELECT COALESCE(SUM(amount_local),0) FROM transactions"
                            f" WHERE country_id=? AND year=? AND month=?"
                            f"   AND {kw_like_sql}",
                            (cid, sd['year'], sd['month'], *kw_like_vals)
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

            # ── Salaries: reassign accounting account for an employee ─────
            if self.path == '/api/salaries/set-account':
                if not self._require_auth('admin'): return
                emp         = (body.get('employee_name', '') or '').strip()
                new_account = (body.get('account_code', '') or '').strip()
                country     = (body.get('country_code', 'AR') or 'AR').strip()
                if not emp or not new_account:
                    self._json({'ok': False, 'error': 'Faltan campos'}); return
                con = db.connect()
                # Ensure the employee row exists before updating
                con.execute(
                    "INSERT OR IGNORE INTO salary_employees(employee_name, country_code) VALUES(?,?)",
                    (emp, country))
                con.execute(
                    "UPDATE salary_employees SET account_code=?"
                    " WHERE employee_name=? AND country_code=?",
                    (new_account, emp, country))
                rows_updated = con.execute("SELECT changes()").fetchone()[0]
                con.commit(); con.close()
                self._json({'ok': True, 'rows_updated': rows_updated})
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

            # ── Macro assumptions: guardar inflación y TC ─────────────────
            if self.path == '/api/budget/assumptions':
                sess = self._require_auth('admin')
                if not sess: return
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                year    = int(body.get('year', 2027))
                country = body.get('country', 'AR').upper()
                rows    = body.get('assumptions', [])  # [{month,inflation_pct,tc_ars_usd}]
                now_ts  = datetime.now().isoformat()
                con = db.connect()
                tc_2026 = 1500  # base year TC for factor calculation
                for r in rows:
                    m   = int(r['month'])
                    inf = float(r['inflation_pct'])
                    tc  = float(r['tc_ars_usd'])
                    con.execute('''INSERT OR REPLACE INTO macro_assumptions
                        (year, month, country_code, inflation_pct, tc_ars_usd, notes, updated_by, updated_at)
                        VALUES (?,?,?,?,?,?,?,?)
                    ''', (year, m, country, inf, tc, r.get('notes',''), sess.get('name',''), now_ts))
                # Recalculate cost budgets with new factors
                assumptions = {r['month']: r for r in rows}
                if len(assumptions) == 12:
                    cumulative = 1.0
                    factors = {}
                    for m in range(1, 13):
                        a = assumptions.get(m, {})
                        cumulative *= (1 + float(a.get('inflation_pct', 0)) / 100)
                        tc_m = float(a.get('tc_ars_usd', tc_2026))
                        factors[m] = cumulative * (tc_2026 / tc_m)
                    # Get all cost accounts (leaf level only)
                    parent_codes = ('4.2.0/00/00','4.2.1/01/00','4.2.1/02/00','4.2.1/03/00',
                                    '4.2.1/04/00','4.2.1/05/00','4.2.1/07/00')
                    # Get 2026 monthly values as base
                    base_rows = con.execute('''
                        SELECT account_code, month, amount_usd FROM pl_budget
                        WHERE country_id=(SELECT id FROM countries WHERE code=?)
                        AND year=? AND account_code LIKE '4.2%'
                        AND account_code NOT IN ({})
                    '''.format(','.join('?'*len(parent_codes))),
                    (country, year-1) + parent_codes).fetchall()
                    rows_updated = 0
                    for br in base_rows:
                        m = br['month']
                        new_amt = (br['amount_usd'] or 0) * factors[m]
                        con.execute('''UPDATE pl_budget SET amount_usd=?, updated_by=?, updated_at=?
                            WHERE country_id=(SELECT id FROM countries WHERE code=?) AND year=?
                            AND account_code=? AND month=?
                        ''', (new_amt, sess.get('name',''), now_ts, country, year, br['account_code'], m))
                        rows_updated += 1
                con.commit(); con.close()
                self._json({'ok': True, 'recalculated': len(assumptions) == 12})
                return

            # ── Presupuesto: guardar celdas en batch ──────────────────────
            if self.path == '/api/budget/batch':
                sess = self._require_auth('admin')
                if not sess: return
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

            # ── Presupuesto: guardar versión (snapshot) ───────────────────
            if self.path == '/api/budget/version/save':
                sess = self._require_auth('admin')
                if not sess: return
                country        = body.get('country','AR').upper()
                year           = int(body.get('year', 2026))
                label          = body.get('label', 'Nueva versión')[:120]
                month_from     = max(1, min(12, int(body.get('month_from', 1))))
                month_to       = max(1, min(12, int(body.get('month_to', 12))))
                effective_date = body.get('effective_date', '')[:20]
                owner          = body.get('owner', '')[:120]
                notes          = body.get('notes', '')[:500]
                con            = db.connect()
                cid            = con.execute('SELECT id FROM countries WHERE code=?', (country,)).fetchone()[0]
                max_num        = con.execute('SELECT MAX(version_num) FROM budget_versions WHERE country_id=? AND year=?', (cid, year)).fetchone()[0] or 0
                next_num       = max_num + 1
                user_email     = sess['email'] if sess else 'sistema'
                cur = con.execute(
                    '''INSERT INTO budget_versions
                       (country_id,year,version_num,label,month_from,month_to,effective_date,owner,notes,created_by)
                       VALUES(?,?,?,?,?,?,?,?,?,?)''',
                    (cid, year, next_num, label, month_from, month_to,
                     effective_date or None, owner, notes, user_email)
                )
                vid  = cur.lastrowid
                rows = con.execute(
                    'SELECT account_code, month, amount_usd FROM pl_budget WHERE country_id=? AND year=? AND month BETWEEN ? AND ?',
                    (cid, year, month_from, month_to)
                ).fetchall()
                con.executemany(
                    'INSERT OR IGNORE INTO pl_budget_history(version_id,country_id,account_code,year,month,amount_usd) VALUES(?,?,?,?,?,?)',
                    [(vid, cid, r['account_code'], year, r['month'], r['amount_usd']) for r in rows]
                )
                db.log_audit(con, user_email, sess['role'] if sess else '',
                             'Guardar versión presupuesto', table_name='budget_versions',
                             record_key=f'{country}/{year}/v{next_num}', new_val=label,
                             details=f'owner={owner} period={month_from}-{month_to} rows={len(rows)}')
                con.commit(); con.close()
                self._json({'ok': True, 'version_id': vid, 'version_num': next_num, 'rows_saved': len(rows)})
                return

            # ── Presupuesto: transición de estado ─────────────────────────
            if self.path == '/api/budget/version/transition':
                VALID_TRANSITIONS = {
                    'cargado':  ['revisado'],
                    'revisado': ['aprobado', 'cargado'],
                    'aprobado': ['publicado', 'revisado'],
                    'publicado': [],
                }
                TS_FIELDS = {
                    'revisado':  ('reviewed_at',  'reviewed_by'),
                    'aprobado':  ('approved_at',  'approved_by'),
                    'publicado': ('published_at', 'published_by'),
                }
                sess = self._require_auth('admin')
                if not sess: return
                vid        = int(body.get('version_id'))
                new_status = body.get('new_status', '').strip()
                transition_notes = body.get('notes', '')[:500]
                con        = db.connect()
                ver        = con.execute('SELECT * FROM budget_versions WHERE id=?', (vid,)).fetchone()
                if not ver:
                    con.close(); self._json({'error': 'Version not found'}, 404); return
                cur_status = ver['status']
                if new_status not in VALID_TRANSITIONS.get(cur_status, []):
                    con.close()
                    self._json({'error': f'Transición inválida: {cur_status} → {new_status}',
                                'allowed': VALID_TRANSITIONS.get(cur_status, [])}, 400)
                    return
                user_email = sess['email'] if sess else 'sistema'
                now_ts     = "strftime('%Y-%m-%dT%H:%M:%S','now')"
                # Update status and timestamp fields
                updates = [f"status='{new_status}'"]
                if new_status in TS_FIELDS:
                    at_col, by_col = TS_FIELDS[new_status]
                    updates.append(f"{at_col}={now_ts}")
                    updates.append(f"{by_col}='{user_email}'")
                con.execute(f"UPDATE budget_versions SET {', '.join(updates)} WHERE id=?", (vid,))
                db.log_audit(con, user_email, sess['role'] if sess else '',
                             f'Presupuesto: {cur_status} → {new_status}',
                             table_name='budget_versions',
                             record_key=str(vid),
                             old_val=cur_status, new_val=new_status,
                             details=transition_notes or None)
                con.commit(); con.close()
                self._json({'ok': True, 'version_id': vid, 'old_status': cur_status, 'new_status': new_status})
                return

            # ── Presupuesto: restaurar versión ────────────────────────────
            if self.path == '/api/budget/version/restore':
                sess = self._require_auth('admin')
                if not sess: return
                vid     = int(body.get('version_id'))
                con     = db.connect()
                ver     = con.execute(
                    'SELECT v.*, c.code AS country_code FROM budget_versions v JOIN countries c ON c.id=v.country_id WHERE v.id=?',
                    (vid,)
                ).fetchone()
                if not ver:
                    con.close(); self._json({'error': 'Version not found'}, 404); return
                cid     = ver['country_id']
                country = ver['country_code']
                year    = ver['year']
                mfrom   = ver['month_from']
                mto     = ver['month_to']
                con.execute('DELETE FROM pl_budget WHERE country_id=? AND year=? AND month BETWEEN ? AND ?',
                            (cid, year, mfrom, mto))
                rows = con.execute(
                    'SELECT account_code, month, amount_usd FROM pl_budget_history WHERE version_id=?', (vid,)
                ).fetchall()
                for row in rows:
                    db.upsert_budget(con, country, row['account_code'], year, row['month'], row['amount_usd'],
                                     updated_by=sess['email'] if sess else 'sistema')
                db.log_audit(con, sess['email'] if sess else 'sistema', sess['role'] if sess else '',
                             'Restaurar versión presupuesto', table_name='pl_budget',
                             record_key=f'{country}/{year}/v{ver["version_num"]}',
                             new_val=f'Restaurado desde "{ver["label"]}"')
                con.commit(); con.close()
                self._json({'ok': True, 'rows_restored': len(rows)})
                return

            # ── Presupuesto: eliminar versión ────────────────────────────
            if self.path == '/api/budget/version/delete':
                sess = self._require_auth('admin')
                if not sess: return
                vid  = int(body.get('version_id'))
                con  = db.connect()
                ver  = con.execute('SELECT * FROM budget_versions WHERE id=?', (vid,)).fetchone()
                if not ver:
                    con.close(); self._json({'error': 'Not found'}, 404); return
                if ver['status'] == 'publicado':
                    con.close()
                    self._json({'error': 'No se puede eliminar una versión publicada.'}, 403)
                    return
                con.execute('DELETE FROM budget_versions WHERE id=?', (vid,))
                db.log_audit(con, sess['email'] if sess else 'sistema', sess['role'] if sess else '',
                             'Eliminar versión presupuesto', table_name='budget_versions',
                             record_key=str(vid), old_val=ver['label'])
                con.commit(); con.close()
                self._json({'ok': True})
                return

            # ── Cargar presupuesto desde Excel ───────────────────────────
            if self.path == '/api/budget/upload':
                import base64, tempfile, os
                sess = self._require_auth('admin')
                if not sess: return
                country  = body.get('country','AR').upper()
                year     = int(body.get('year', 2026))
                m_from   = int(body.get('month_from', 1))
                m_to     = int(body.get('month_to', 12))
                file_b64 = body.get('file_b64','')
                filename = body.get('filename','upload.xlsx')
                if not file_b64:
                    self._json({'error': 'No se recibió archivo.'}, 400); return
                if m_from < 1 or m_to > 12 or m_from > m_to:
                    self._json({'error': 'Rango de meses inválido.'}, 400); return
                ext = '.xlsx' if filename.lower().endswith('.xlsx') else '.xls'
                tmp_path = None
                try:
                    raw = base64.b64decode(file_b64)
                    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tf:
                        tf.write(raw); tmp_path = tf.name
                    # Upload to GCS for future access
                    _safe_name = filename.replace('/', '_').replace('\\', '_')
                    gcs.upload_bytes(raw, f'{country}/Presupuesto/{_safe_name}',
                                     content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
                    # Parse using the country-specific parser
                    if country == 'AR':
                        parsed = parse_ppto_excel(tmp_path)
                    elif country == 'MX':
                        parsed = parse_ppto_mx_excel(tmp_path)
                    else:
                        parsed = parse_ppto_eeuu_excel(tmp_path)
                    det = parsed.get('det', {})
                    if not det:
                        self._json({'error': 'El archivo no contiene datos de presupuesto reconocidos.'}, 400); return
                    con = db.connect()
                    rows_upserted = 0
                    for code, monthly_vals in det.items():
                        for m_idx in range(12):
                            month = m_idx + 1
                            if month < m_from or month > m_to:
                                continue
                            val = monthly_vals[m_idx] if m_idx < len(monthly_vals) else 0
                            db.upsert_budget(con, country, code, year, month, float(val or 0),
                                             updated_by=sess['email'] if sess else 'upload')
                            rows_upserted += 1
                    db.log_audit(con, sess['email'] if sess else 'sistema', sess['role'] if sess else '',
                                 f'Upload Excel presupuesto {country} {year} meses {m_from}-{m_to}',
                                 table_name='pl_budget', record_key=f'{country}:{year}',
                                 new_val=f'{rows_upserted} filas')
                    con.commit(); con.close()
                    self._json({'ok': True, 'rows_upserted': rows_upserted})
                except Exception as e:
                    self._json({'error': str(e)}, 500)
                finally:
                    if tmp_path and os.path.exists(tmp_path):
                        try: os.unlink(tmp_path)
                        except: pass
                return

            # ── Guardar TC / IPC ─────────────────────────────────────────
            if self.path == '/api/rates/save':
                sess = self._require_auth('admin')
                if not sess: return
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
                    elif rtype == 'rp':
                        old = con.execute(
                            "SELECT rate FROM exchange_rates WHERE currency_from='EMBI' AND currency_to=? AND year=? AND month=?",
                            (country, year, month)).fetchone()
                        con.execute('''
                            INSERT INTO exchange_rates(currency_from,currency_to,year,month,rate,source,updated_by,updated_at)
                            VALUES('EMBI',?,?,?,?,?,?,strftime('%Y-%m-%dT%H:%M:%S','now'))
                            ON CONFLICT(currency_from,currency_to,year,month)
                            DO UPDATE SET rate=excluded.rate, source=excluded.source,
                                          updated_by=excluded.updated_by, updated_at=excluded.updated_at
                        ''', (country, year, month, value, 'manual',
                              sess['email'] if sess else None))
                        db.log_audit(con, sess['email'] if sess else 'sistema',
                                     sess['role'] if sess else '', 'Editar Riesgo País',
                                     table_name='exchange_rates',
                                     record_key=f'EMBI/{country}/{year}/{month:02d}',
                                     field='rate',
                                     old_val=old['rate'] if old else None, new_val=value)
                    saved += 1
                con.commit(); con.close()
                # Rebuild data.json so historical TC/IPC tab reflects DB state
                try:
                    d2 = build_data_from_db()
                    with open(DATA_JSON, 'w', encoding='utf-8') as _f:
                        json.dump(d2, _f, ensure_ascii=False, indent=2)
                except Exception as _rbex:
                    print(f'[rates/save] data.json rebuild error: {_rbex}')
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

            # ── Guardar orden del P&L ─────────────────────────────────────
            if self.path == '/api/pl-order/save':
                cfg = _load_config()
                cfg['pl_order'] = body.get('pl_order', {})
                _save_config(cfg)
                self._json({'ok': True}); return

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

            # ── Proxycurl direct employee search ──────────────────────────
            if self.path == '/api/latam/target-companies/enrich-proxycurl':
                if not self._require_auth('admin'): return
                cid = body.get('id')
                if not cid: self._json({'error':'id requerido'}, 400); return
                if not PROXYCURL_API_KEY: self._json({'error':'PROXYCURL_API_KEY no configurada'}, 400); return
                import urllib.request as _ur2, urllib.parse as _up2
                now2 = __import__('datetime').datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
                con2 = db.connect()
                try:
                    row2 = con2.execute('SELECT * FROM target_companies WHERE id=?', (cid,)).fetchone()
                    if not row2: self._json({'error':'empresa no encontrada'}, 404); return
                    row2 = dict(row2)
                    company2   = row2.get('company_name','')
                    website2   = row2.get('website','') or ''
                    company_li = row2.get('linkedin_url','') or ''
                    # Step 1: resolve company LinkedIn if not in DB
                    def _pc_resolve(params):
                        rqs = _up2.urlencode(params)
                        rreq = _ur2.Request(
                            f'https://nubela.co/proxycurl/api/linkedin/company/resolve?{rqs}',
                            headers={'Authorization': f'Bearer {PROXYCURL_API_KEY}'}
                        )
                        with _ur2.urlopen(rreq, timeout=15) as rr:
                            return json.loads(rr.read()).get('url','')

                    country2 = row2.get('country','')
                    if not company_li:
                        # Try 1: resolve by domain + name
                        if website2:
                            domain2 = website2.replace('https://','').replace('http://','').split('/')[0].lstrip('www.')
                            try:
                                company_li = _pc_resolve({'company_domain': domain2, 'company_name': company2})
                            except Exception:
                                pass
                        # Try 2: resolve by name + country only (no domain required)
                        if not company_li:
                            try:
                                params2 = {'company_name': company2}
                                if country2:
                                    params2['company_location'] = country2
                                company_li = _pc_resolve(params2)
                            except Exception:
                                pass
                    if not company_li:
                        self._json({'error': f'Proxycurl no encontró el LinkedIn de "{company2}". Intentá agregar la URL de LinkedIn manualmente en el perfil de la empresa.'}, 400); return
                    # Save company LinkedIn if newly found
                    if not row2.get('linkedin_url') and company_li:
                        con2.execute('UPDATE target_companies SET linkedin_url=?,updated_at=? WHERE id=?', (company_li,now2,cid))
                        con2.commit()
                    # Step 2: load ICP roles
                    icp2 = con2.execute('SELECT role_title FROM icp_roles WHERE active=1 ORDER BY priority, role_title').fetchall()
                    top2 = [r['role_title'] for r in icp2[:4]] if icp2 else ['CDO','CTO','Head of Data','VP Technology']
                    role_kw2 = ' OR '.join(top2)
                    # Step 3: employee search (with 410/404 re-resolve fallback)
                    import urllib.error as _ue2
                    def _pc_emp_search(cli_url):
                        eq = _up2.urlencode({
                            'linkedin_company_url': cli_url,
                            'role_search': role_kw2,
                            'page_size': 5,
                            'use_cache': 'if-present',
                        })
                        req = _ur2.Request(
                            f'https://nubela.co/proxycurl/api/linkedin/company/employees/?{eq}',
                            headers={'Authorization': f'Bearer {PROXYCURL_API_KEY}'}
                        )
                        with _ur2.urlopen(req, timeout=30) as r:
                            return json.loads(r.read())

                    try:
                        emp_data2 = _pc_emp_search(company_li)
                    except _ue2.HTTPError as he:
                        if he.code in (410, 404):
                            # URL stale — try multiple resolve strategies
                            new_li = ''
                            # Try A: domain + name
                            if website2:
                                domain2 = website2.replace('https://','').replace('http://','').split('/')[0].lstrip('www.')
                                try:
                                    new_li = _pc_resolve({'company_domain': domain2, 'company_name': company2})
                                except Exception:
                                    pass
                            # Try B: name + country (no domain)
                            if not new_li:
                                try:
                                    p_nm = {'company_name': company2}
                                    if country2: p_nm['company_location'] = country2
                                    new_li = _pc_resolve(p_nm)
                                except Exception:
                                    pass
                            if new_li and new_li != company_li:
                                company_li = new_li
                                con2.execute('UPDATE target_companies SET linkedin_url=?,updated_at=? WHERE id=?', (company_li, now2, cid))
                                con2.commit()
                                try:
                                    emp_data2 = _pc_emp_search(company_li)
                                except Exception as re3:
                                    self._json({'error': f'Se actualizó el LinkedIn ({company_li}) pero falló la búsqueda de empleados: {re3}'}, 400); return
                            else:
                                self._json({'error': f'La URL de LinkedIn de "{company2}" está desactualizada y Proxycurl no pudo resolver una nueva. Actualizala manualmente en el perfil (ícono ✏️).'}, 400); return
                        else:
                            self._json({'error': f'Proxycurl error {he.code}: {he.reason}'}, 400); return
                    employees2 = emp_data2.get('employees') or []
                    # Step 4: fetch full profiles (up to 3)
                    dms2 = []
                    for emp2 in employees2[:3]:
                        li_url2 = emp2.get('profile_url','')
                        if not li_url2: continue
                        pqs2 = _up2.urlencode({'linkedin_profile_url': li_url2, 'use_cache': 'if-present'})
                        preq2 = _ur2.Request(
                            f'https://nubela.co/proxycurl/api/v2/linkedin?{pqs2}',
                            headers={'Authorization': f'Bearer {PROXYCURL_API_KEY}'}
                        )
                        try:
                            with _ur2.urlopen(preq2, timeout=20) as pr2:
                                prof2 = json.loads(pr2.read())
                            emails2 = prof2.get('personal_emails') or []
                            loc2 = ', '.join(p for p in [prof2.get('city'), prof2.get('country_full_name')] if p)
                            dms2.append({
                                'name':      prof2.get('full_name') or emp2.get('name',''),
                                'title':     prof2.get('headline') or prof2.get('occupation',''),
                                'linkedin':  li_url2,
                                'email':     prof2.get('work_email') or (emails2[0] if emails2 else None),
                                'instagram': None,
                                'notes':     f'Proxycurl — {loc2}'.strip(' —'),
                            })
                        except Exception:
                            dms2.append({
                                'name': emp2.get('name',''), 'title': emp2.get('title',''),
                                'linkedin': li_url2, 'email': None, 'instagram': None,
                                'notes': 'Proxycurl (perfil básico)',
                            })
                    # Save ALL decision-makers found (not just the primary), merged with prior contacts
                    if dms2:
                        p2 = dms2[0]
                        existing_row2 = con2.execute('SELECT decision_makers_json FROM target_companies WHERE id=?', (cid,)).fetchone()
                        existing_dms2 = json.loads(existing_row2['decision_makers_json']) if existing_row2 and existing_row2['decision_makers_json'] else []
                        merged_dms2 = _merge_decision_makers(existing_dms2, [{**dm, 'source': 'proxycurl'} for dm in dms2])
                        con2.execute(
                            'UPDATE target_companies SET decision_maker_name=?,decision_maker_title=?,'
                            'decision_maker_linkedin=?,decision_maker_email=?,decision_makers_json=?,enriched_at=?,updated_at=? WHERE id=?',
                            (p2.get('name'), p2.get('title'), p2.get('linkedin'), p2.get('email'),
                             json.dumps(merged_dms2, ensure_ascii=False), now2, now2, cid)
                        )
                        con2.commit()
                    self._json({
                        'ok': True, 'id': cid, 'decision_makers': dms2,
                        'company_linkedin': company_li,
                        'confidence': 'high' if dms2 else 'low',
                        'source_used': 'proxycurl',
                        'sources': [company_li],
                    })
                except Exception as e2:
                    import traceback
                    self._json({'error': str(e2), 'trace': traceback.format_exc()}, 500)
                finally:
                    con2.close()
                return

            # ── LATAM Market Intelligence ABM ─────────────────────────────
            if self.path in ('/api/latam/market-intelligence/save',
                             '/api/latam/market-intelligence/delete',
                             '/api/latam/market-intelligence/bulk-ticket',
                             '/api/latam/market-intelligence/bulk-ticket-grid',
                             '/api/latam/market-intelligence/bulk-sam',
                             '/api/latam/market-intelligence/bulk-companies',
                             '/api/latam/market-intelligence/research',
                             '/api/latam/competitors/save',
                             '/api/latam/competitors/delete',
                             '/api/latam/partners/save',
                             '/api/latam/partners/delete',
                             '/api/latam/target-companies/save',
                             '/api/latam/target-companies/remove-decision-maker',
                             '/api/latam/target-companies/enrich',
                             '/api/latam/target-companies/enrich-linkedin',
                             '/api/latam/target-companies/delete',
                             '/api/latam/buyer-personas/save',
                             '/api/latam/buyer-personas/delete',
                             '/api/latam/icp-roles/save',
                             '/api/latam/icp-roles/delete',
                             '/api/latam/projection-params/save'):
                self._handle_latam_abm_post(body); return

            # ── Migración una sola vez desde PDFs locales ─────────────────
            if self.path == '/api/eerr/migrate':
                if not self._require_auth('superadmin'): return
                try:
                    print('[Migrate] Iniciando parseo de PDFs históricos...')
                    d = build_data()
                    sys.path.insert(0, str(BASE.parent))
                    import load_db as _ldb
                    import importlib; importlib.reload(_ldb)
                    _mcon = db.connect()
                    _ldb.load_exchange_rates(_mcon)
                    _ldb.load_ipc(_mcon)
                    _ldb.load_pl_actuals(_mcon, d)
                    _ldb.load_budget(_mcon, d)
                    _mcon.commit()
                    pl_rows = _mcon.execute('SELECT COUNT(*) FROM pl_monthly').fetchone()[0]
                    _mcon.close()
                    # Rebuild data.json from DB
                    d2 = build_data_from_db()
                    with open(DATA_JSON,'w',encoding='utf-8') as f: json.dump(d2, f, ensure_ascii=False, indent=2)
                    print(f'[Migrate] OK — {pl_rows} filas en pl_monthly')
                    self._json({'ok':True,'pl_rows':pl_rows})
                except Exception as e:
                    import traceback; print(f'[Migrate] ERROR: {traceback.format_exc()}')
                    self._json({'ok':False,'error':str(e)},500)
                return

            # ── Subida de BP PDF por mes (EERR) ───────────────────────────
            if self.path == '/api/eerr/upload-bp':
                sess = self._require_auth('admin')
                if not sess: return
                _user_email = sess.get('email', 'admin') if isinstance(sess, dict) else 'admin'
                try:
                    country = body.get('country','AR').upper()
                    year    = int(body.get('year', 2026))
                    month   = int(body.get('month', 1))
                    pdf_b64 = body.get('pdf_base64','')
                    if not pdf_b64:
                        self._json({'ok':False,'error':'Sin PDF'}); return
                    import base64
                    pdf_bytes = base64.b64decode(pdf_b64)

                    # ── México: Balanza de Comprobación acumulada YTD ──────────
                    if country == 'MX':
                        mm = str(month).zfill(2)
                        dest_mx = MX_DIR / f'DQMX-{mm}-{year}.pdf'
                        dest_mx.parent.mkdir(parents=True, exist_ok=True)
                        dest_mx.write_bytes(pdf_bytes)
                        print(f'[Upload MX Balanza] guardado: {dest_mx}')
                        gcs.upload_file(str(dest_mx), f'MX/DQMX-{mm}-{year}.pdf')
                        mx_data = build_mx_year_data(year)
                        if not mx_data:
                            self._json({'ok':False,'error':'No se pudo parsear la Balanza de Comprobación MX (formato no reconocido)'}); return
                        _rates_mx = (RATES_MXN_USD_2026 if year==2026
                                     else globals().get(f'RATES_MXN_USD_{year}', [17.0]*12))
                        _ucon = db.connect()
                        # Borrar TODOS los registros MX del año antes de reimportar (balanza YTD reemplaza todo)
                        _del_mx = _ucon.execute('''
                            DELETE FROM pl_monthly
                            WHERE year=?
                              AND account_id IN (
                                SELECT a.id FROM accounts a
                                JOIN countries c ON c.id=a.country_id
                                WHERE c.code='MX'
                              )
                        ''', (year,)).rowcount
                        print(f'[Upload MX Balanza] {year} — eliminadas {_del_mx} filas previas (todas las fuentes) antes de reimportar')
                        n = 0
                        for sec, codes in mx_data['details'].items():
                            for code, info in codes.items():
                                for _mi in range(12):
                                    val_local = (info.get('vals_ars') or [0.0]*12)[_mi]
                                    if val_local == 0: continue
                                    _r = _rates_mx[_mi] if _rates_mx[_mi] > 0 else 17.0
                                    val_usd = round(val_local / _r)
                                    db.upsert_pl_monthly(_ucon, 'MX', sec, code, info.get('name', code),
                                                         year, _mi+1, val_local, val_usd,
                                                         source_file=f'balanza_{year}_{str(_mi+1).zfill(2)}')
                                    n += 1
                        _ucon.commit()
                        _ucon.close()
                        d2 = build_data_from_db()
                        with open(DATA_JSON,'w',encoding='utf-8') as f: json.dump(d2, f, ensure_ascii=False, indent=2)
                        months_loaded = sum(1 for v in mx_data['ing_mxn'] if v != 0) or sum(1 for v in mx_data['gas_mxn'] if v != 0)
                        print(f'[Upload MX Balanza] {year} M{mm} — {n} registros, {months_loaded} meses actualizados')
                        _audit_res = None
                        try:
                            import audit_agent
                            _audit_res = audit_agent.audit_bp_upload(
                                country='MX', year=year, month=month,
                                filepath=str(dest_mx), file_bytes=pdf_bytes,
                                accounts_loaded=n, mx_months_updated=months_loaded,
                                triggered_by=_user_email,
                            )
                            print(f"[AuditAgent] BP MX {year}/{mm} → {_audit_res['overall_status']} ({_audit_res['ok_count']}/{_audit_res['total_checks']} OK)")
                        except Exception as _ae:
                            print(f"[AuditAgent] WARN error auditando Balanza MX: {_ae}")
                        self._json({'ok':True,'accounts':n,'months_updated':months_loaded,'audit':_audit_res})
                        return

                    # ── AR / US: Balance Patrimonial mensual ──────────────────
                    import tempfile, os as _os
                    with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tf:
                        tf.write(pdf_bytes); tmp_path = tf.name
                    # Also persist permanently for GCS and local access
                    _bp_country_dir = AR_DIR if country == 'AR' else (PDF_DIR / country)
                    _bp_country_dir.mkdir(parents=True, exist_ok=True)
                    _bp_dest = _bp_country_dir / f'{str(month).zfill(2)}-{year}-BP.pdf'
                    _bp_dest.write_bytes(pdf_bytes)
                    gcs.upload_file(str(_bp_dest), f'{country}/{str(month).zfill(2)}-{year}-BP.pdf')
                    try:
                        result = extract_pdf(tmp_path)
                        if not result:
                            self._json({'ok':False,'error':'No se pudo parsear el PDF'}); return
                        _ucon = db.connect()
                        # Borrar filas provenientes de uploads previos para ese mes
                        # (source LIKE 'upload_%' o 'mayores_%').
                        # NO se tocan filas del bulk histórico (ej. source='arg2024') para
                        # preservar datos de gastos que no están en el BP de ingresos.
                        _del_n = _ucon.execute('''
                            DELETE FROM pl_monthly
                            WHERE year=? AND month=?
                              AND (source_file LIKE 'upload_%' OR source_file LIKE 'mayores_%')
                              AND account_id IN (
                                SELECT a.id FROM accounts a
                                JOIN countries c ON c.id=a.country_id
                                WHERE c.code=?
                              )
                        ''', (year, month, country)).rowcount
                        print(f'[Upload BP] {country} {year}/{month:02d} — eliminadas {_del_n} filas de uploads previos antes de reimportar')
                        if country=='AR' and year==2026:
                            _db26 = _ucon.execute(
                                "SELECT month,rate FROM exchange_rates WHERE currency_from='ARS' AND currency_to='USD' AND year=2026 ORDER BY month"
                            ).fetchall()
                            _db26_arr = list(RATES_2026_ACTUAL)
                            for _rr in _db26:
                                _mi2 = int(_rr['month'])-1
                                if 0<=_mi2<12 and _db26_arr[_mi2]==0: _db26_arr[_mi2]=float(_rr['rate'])
                            _rates_arr = _db26_arr
                        else:
                            _rates_arr = globals().get(f'RATES_{year}', [RATE_2026_FALLBACK]*12)
                        _rate_m = _rates_arr[month-1] if _rates_arr[month-1]>0 else RATE_2026_FALLBACK
                        n = 0
                        for sec, codes in result.get('det',{}).items():
                            for code, info in codes.items():
                                val_local = info.get('val', 0.0)
                                val_usd = round(val_local / _rate_m) if _rate_m else 0
                                db.upsert_pl_monthly(_ucon, country, sec, code, info.get('name', code),
                                                     year, month, val_local, val_usd,
                                                     source_file=f'upload_{year}_{month:02d}')
                                n += 1
                        # Aplicar reglas ETL negate_sign al mes recién cargado
                        _det = result.get('det', {})
                        for _rule in _load_transform_rules():
                            if not _rule.get('active', True): continue
                            if _rule.get('rule_type') != 'negate_sign': continue
                            if _rule.get('country', country) != country: continue
                            _ry = _rule.get('years', 'all')
                            if _ry != 'all':
                                _ok = [str(y) for y in (_ry if isinstance(_ry, list) else [_ry])]
                                if str(year) not in _ok: continue
                            _neg_code = _rule.get('from_account', '')
                            if not _neg_code: continue
                            for _sec, _codes in _det.items():
                                if _neg_code not in _codes: continue
                                _raw = _codes[_neg_code].get('val', 0.0)
                                if _raw == 0: break
                                _neg_val = -_raw
                                _neg_usd = round(_neg_val / _rate_m) if _rate_m else 0
                                db.upsert_pl_monthly(_ucon, country, _sec, _neg_code,
                                                     _codes[_neg_code].get('name', _neg_code),
                                                     year, month, _neg_val, _neg_usd,
                                                     source_file=f'upload_{year}_{month:02d}_etl')
                                print(f"  [ETL negate_sign '{_rule.get('name','')}'] {year} M{month:02d}: {_raw:,.0f} → {_neg_val:,.0f} ARS  sec={_sec}  {_neg_code}")
                                break
                        _ucon.commit()
                        _ucon.close()
                        # Rebuild data.json
                        d2 = build_data_from_db()
                        with open(DATA_JSON,'w',encoding='utf-8') as f: json.dump(d2, f, ensure_ascii=False, indent=2)
                        print(f'[Upload BP] {country} {year}/{month:02d} — {n} cuentas cargadas')
                        _audit_res = None
                        try:
                            import audit_agent
                            _audit_res = audit_agent.audit_bp_upload(
                                country=country, year=year, month=month,
                                filepath=str(_bp_dest), file_bytes=pdf_bytes,
                                parsed_pdf=result, accounts_loaded=n,
                                triggered_by=_user_email,
                            )
                            print(f"[AuditAgent] BP {country} {year}/{month:02d} → {_audit_res['overall_status']} ({_audit_res['ok_count']}/{_audit_res['total_checks']} OK)")
                        except Exception as _ae:
                            print(f"[AuditAgent] WARN error auditando BP: {_ae}")
                        if n == 0:
                            try:
                                import PyPDF2 as _p2
                                _rdr = _p2.PdfReader(tmp_path)
                                _txt = '\n'.join([pg.extract_text() or '' for pg in _rdr.pages])[:600]
                            except Exception:
                                _txt = '(no se pudo leer texto)'
                            print(f'[Upload BP] WARN 0 cuentas — primeras líneas del PDF:\n{_txt}')
                            self._json({'ok':True,'accounts':0,
                                        'warning':'El PDF no contiene cuentas reconocibles (formato inesperado o PDF escaneado)',
                                        'pdf_preview': _txt[:300],
                                        'audit': _audit_res})
                        else:
                            self._json({'ok':True,'accounts':n,'audit':_audit_res})
                    finally:
                        _os.unlink(tmp_path)
                except Exception as e:
                    import traceback; print(f'[Upload BP] ERROR: {traceback.format_exc()}')
                    self._json({'ok':False,'error':str(e)},500)
                return

            # ── Subida de Mayores PDF por mes ─────────────────────────────
            if self.path == '/api/eerr/upload-mayores':
                sess = self._require_auth('admin')
                if not sess: return
                _user_email = sess.get('email', 'admin') if isinstance(sess, dict) else 'admin'
                try:
                    country = body.get('country','AR').upper()
                    year    = int(body.get('year', 2026))
                    month   = int(body.get('month', 1))
                    pdf_b64 = body.get('pdf_base64','')
                    if not pdf_b64:
                        self._json({'ok':False,'error':'Sin PDF'}); return
                    import base64 as _b64
                    pdf_bytes = _b64.b64decode(pdf_b64)
                    mm = str(month).zfill(2)
                    if country == 'AR':
                        dest = AR_DIR / f'{mm}-{year}-Mayores.pdf'
                    elif country == 'MX':
                        dest = MX_DIR / f'{mm}-{year}-Mayores.pdf'
                    else:
                        self._json({'ok':False,'error':f'Mayores no soportado para {country}'}); return
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(pdf_bytes)
                    print(f'[Upload Mayores] guardado: {dest}')
                    gcs.upload_file(str(dest), f'{country}/{mm}-{year}-Mayores.pdf')
                    # Adjust 4.1.1/01/01 income excluding "devengar" entries
                    adj = parse_mayores_account(str(dest), '4.1.1/01/01', ['devengar'])
                    n_txns = 0
                    _ucon = db.connect()
                    try:
                        # Solo borrar la cuenta 4.1.1/01/01 para el mes/año — Mayores
                        # únicamente actualiza esa cuenta, no hay necesidad de borrar otras.
                        _del_may = _ucon.execute('''
                            DELETE FROM pl_monthly
                            WHERE year=? AND month=?
                              AND account_id IN (
                                SELECT a.id FROM accounts a
                                JOIN countries c ON c.id=a.country_id
                                WHERE c.code=? AND a.code='4.1.1/01/01'
                              )
                        ''', (year, month, country)).rowcount
                        print(f'[Upload Mayores] {country} {year}/{month:02d} — eliminada fila de 4.1.1/01/01 ({_del_may}) antes de reimportar')
                        if adj is not None:
                            rates_arr = (RATES_2026_ACTUAL if year==2026 else
                                        globals().get(f'RATES_{year}', [RATE_2026_FALLBACK]*12))
                            rate = rates_arr[month-1] if rates_arr[month-1]>0 else RATE_2026_FALLBACK
                            adj_usd = round(adj / rate) if rate else 0
                            db.upsert_pl_monthly(_ucon, country, '00_1', '4.1.1/01/01',
                                                 'Ingresos Operativos',
                                                 year, month, adj, adj_usd,
                                                 source_file=f'mayores_{year}_{mm}')
                        # Store all account transactions (always — not gated on adj)
                        cid = _ucon.execute("SELECT id FROM countries WHERE code=?", (country,)).fetchone()
                        if cid:
                            cid = cid[0]
                            # Use all known accounts for the country, not just those
                            # with existing pl_monthly rows for this month, so that
                            # complement invoices are captured even when the income
                            # header account (4.1.1/01/01) is absent from the PDF.
                            acodes = [r[0] for r in _ucon.execute(
                                '''SELECT DISTINCT a.code FROM accounts a
                                   JOIN countries c ON c.id=a.country_id
                                   WHERE c.code=?''',
                                (country,)
                            ).fetchall()]
                            for acode in acodes:
                                for t in parse_mayores_transactions(str(dest), acode):
                                    _ucon.execute(
                                        '''INSERT OR IGNORE INTO transactions
                                           (country_id,account_code,year,month,txn_date,ref,description,amount_local,source_file)
                                           VALUES(?,?,?,?,?,?,?,?,?)''',
                                        (cid, acode, year, month,
                                         t.get('date'), t.get('ref'), t.get('desc'),
                                         t.get('amount',0), dest.name)
                                    )
                                    n_txns += 1
                        _ucon.commit()
                    finally:
                        _ucon.close()
                    # Rebuild data.json
                    d2 = build_data_from_db()
                    with open(DATA_JSON,'w',encoding='utf-8') as f: json.dump(d2, f, ensure_ascii=False, indent=2)
                    print(f'[Upload Mayores] {country} {year}/{mm} — adj={adj} transactions={n_txns}')
                    _audit_res = None
                    try:
                        import audit_agent
                        _audit_res = audit_agent.audit_mayores_upload(
                            country=country, year=year, month=month,
                            filepath=str(dest), file_bytes=pdf_bytes,
                            income_adj=adj, txns_inserted=n_txns,
                            triggered_by=_user_email,
                        )
                        print(f"[AuditAgent] Mayores {country} {year}/{mm} → {_audit_res['overall_status']} ({_audit_res['ok_count']}/{_audit_res['total_checks']} OK)")
                    except Exception as _ae:
                        print(f"[AuditAgent] WARN error auditando Mayores: {_ae}")
                    self._json({'ok':True,'income_adj':adj,'transactions':n_txns,'audit':_audit_res})
                except Exception as e:
                    import traceback; print(f'[Upload Mayores] ERROR: {traceback.format_exc()}')
                    self._json({'ok':False,'error':str(e)},500)
                return

            # ── Auditoría contable manual bajo demanda ───────────────────
            if self.path == '/api/audit/run-period':
                sess = self._require_auth('admin')
                if not sess: return
                try:
                    country = str(body.get('country', 'AR')).upper()
                    year    = int(body.get('year', 2026))
                    month   = int(body.get('month', 1))
                    email   = sess.get('email', 'admin') if isinstance(sess, dict) else 'admin'
                    import audit_agent
                    results = audit_agent.audit_period_manual(
                        country, year, month,
                        extract_pdf_fn=extract_pdf,
                        parse_sueldos_fn=parse_sueldos_pdf,
                        parse_mayores_fn=parse_mayores_account,
                        triggered_by=email,
                    )
                    self._json({'ok': True, 'runs': results, 'count': len(results)})
                except Exception as e:
                    self._json({'ok': False, 'error': str(e)}, 500)
                return

            # ── Reset: borrar todo AR y re-sincronizar desde PDFs ────────────
            if self.path == '/api/merlin/sales/reset-and-sync':
                sess = self._require_auth('admin')
                if not sess: return
                con = db.connect()
                try:
                    del_s = con.execute("DELETE FROM merlin_sales WHERE entity='AR'").rowcount
                    del_d = con.execute("DELETE FROM merlin_devengo WHERE entity='AR'").rowcount
                    con.commit()
                finally:
                    con.close()
                print(f'[Reset+Sync] eliminadas: sales={del_s}, devengo={del_d}')
                result_sales = sync_sales_from_invoices(str(AR_DIR / 'Ventas'))
                result_dev   = sync_devengo_from_invoices(str(AR_DIR / 'Ventas'))
                self._json({'ok': True, 'deleted_sales': del_s, 'deleted_devengo': del_d,
                            'sales': result_sales, 'devengo': result_dev})
                return

            # ── ABM: borrar una factura (sales + devengo) ─────────────────────
            if self.path == '/api/merlin/sales/delete-invoice':
                sess = self._require_auth('admin')
                if not sess: return
                invoice_number = (body.get('invoice_number') or '').strip()
                entity = (body.get('entity') or 'AR').upper()
                if not invoice_number:
                    self._json({'ok': False, 'error': 'invoice_number requerido'}, 400); return
                con = db.connect()
                try:
                    del_s = con.execute(
                        'DELETE FROM merlin_sales WHERE invoice_number=? AND entity=?',
                        (invoice_number, entity)).rowcount
                    del_d = con.execute(
                        'DELETE FROM merlin_devengo WHERE invoice_number=? AND entity=?',
                        (invoice_number, entity)).rowcount
                    con.commit()
                finally:
                    con.close()
                self._json({'ok': True, 'deleted_sales': del_s, 'deleted_devengo': del_d})
                return

            # ── ABM: editar campos de una factura ─────────────────────────────
            if self.path == '/api/merlin/sales/update-invoice':
                sess = self._require_auth('admin')
                if not sess: return
                invoice_number = (body.get('invoice_number') or '').strip()
                entity = (body.get('entity') or 'AR').upper()
                if not invoice_number:
                    self._json({'ok': False, 'error': 'invoice_number requerido'}, 400); return
                allowed = {'description', 'product_type', 'amount_local', 'amount_usd',
                           'invoice_date', 'is_recurring', 'client_name',
                           'period_from', 'period_to'}
                updates = {k: v for k, v in body.items() if k in allowed and v is not None}
                con = db.connect()
                try:
                    if updates:
                        set_clause = ', '.join(f'{k}=?' for k in updates)
                        vals = list(updates.values()) + [invoice_number, entity]
                        con.execute(
                            f'UPDATE merlin_sales SET {set_clause}, updated_at=datetime("now")'
                            f' WHERE invoice_number=? AND entity=?', vals)
                    period_from = body.get('period_from')
                    period_to   = body.get('period_to')
                    if period_from or period_to:
                        if period_from:
                            con.execute(
                                'UPDATE merlin_devengo SET period_from=? WHERE invoice_number=? AND entity=?',
                                (period_from, invoice_number, entity))
                        if period_to:
                            con.execute(
                                'UPDATE merlin_devengo SET period_to=? WHERE invoice_number=? AND entity=?',
                                (period_to, invoice_number, entity))
                    con.commit()
                finally:
                    con.close()
                self._json({'ok': True})
                return

            # ── Subir facturas de ventas AR y re-sincronizar devengo ─────────
            if self.path == '/api/merlin/sales/upload-invoices':
                sess = self._require_auth('admin')
                if not sess: return
                import base64 as _b64inv
                year  = int(body.get('year', 2026))
                files = body.get('files', [])
                if not files:
                    self._json({'ok': False, 'error': 'Sin archivos'}); return
                inv_dir = AR_DIR / 'Ventas' / str(year)
                inv_dir.mkdir(parents=True, exist_ok=True)
                saved = []
                errors_save = []
                for f in files:
                    fname = (f.get('filename') or 'invoice.pdf').strip()
                    # Sanitize: strip path separators
                    fname = fname.replace('/', '_').replace('\\', '_')
                    if not fname.lower().endswith('.pdf'):
                        fname += '.pdf'
                    try:
                        pdf_bytes = _b64inv.b64decode(f['pdf_base64'])
                        dest = inv_dir / fname
                        dest.write_bytes(pdf_bytes)
                        saved.append(fname)
                        print(f'[Upload Facturas] guardado: {dest}')
                        gcs.upload_file(str(dest), f'AR/Ventas/{year}/{fname}')
                    except Exception as _fe:
                        errors_save.append({'file': fname, 'error': str(_fe)})
                if not saved:
                    self._json({'ok': False, 'error': 'No se pudo guardar ningún archivo',
                                'details': errors_save}); return
                # Sync only the uploaded year folder — not entire Ventas tree
                result_sales = sync_sales_from_invoices(str(inv_dir))
                result_dev   = sync_devengo_from_invoices(str(inv_dir))
                self._json({'ok': True, 'saved': len(saved), 'files': saved,
                            'sales': result_sales, 'devengo': result_dev,
                            'errors': errors_save})
                return

            # ── GCS endpoints ─────────────────────────────────────────────
            if self.path == '/api/gcs/upload':
                if not self._require_auth('admin'): return
                import base64 as _b64
                file_b64 = body.get('file_base64') or body.get('pdf_base64')
                gcs_path = (body.get('path') or '').strip().lstrip('/')
                mime = body.get('mime', 'application/octet-stream')
                if not file_b64 or not gcs_path:
                    self._json({'ok': False, 'error': 'file_base64 and path required'}, 400); return
                raw = _b64.b64decode(file_b64)
                ok = gcs.upload_bytes(raw, gcs_path, content_type=mime)
                self._json({'ok': ok, 'path': gcs_path, 'size': len(raw)})
                return

            if self.path == '/api/gcs/delete':
                if not self._require_auth('admin'): return
                gcs_path = (body.get('path') or '').strip().lstrip('/')
                if not gcs_path:
                    self._json({'ok': False, 'error': 'path required'}, 400); return
                ok = gcs.delete_file(gcs_path)
                self._json({'ok': ok, 'path': gcs_path})
                return

            if self.path == '/api/gcs/migrate-local':
                if not self._require_auth('superadmin'): return
                if not gcs.enabled():
                    self._json({'ok': False, 'error': 'GCS not configured'}); return
                uploaded, skipped, errors = 0, 0, []
                datos_path = Path(DATOS_ROOT)
                for fpath in datos_path.rglob('*'):
                    if not fpath.is_file(): continue
                    if fpath.suffix.lower() == '.db': continue
                    if 'backups' in fpath.parts: continue
                    try:
                        rel = fpath.relative_to(datos_path)
                        gcs_key = str(rel).replace('\\', '/')
                        ok = gcs.upload_file(str(fpath), gcs_key)
                        if ok: uploaded += 1
                        else: skipped += 1
                    except Exception as e:
                        errors.append(str(e)); skipped += 1
                self._json({'ok': True, 'uploaded': uploaded, 'skipped': skipped, 'errors': errors[:10]})
                return

            # ── Backup manual ─────────────────────────────────────────────
            if self.path == '/api/admin/backup':
                if not self._require_auth('superadmin'): return
                try:
                    path = backup.run('manual')
                    # Also export sales snapshot to GCS for fast cold-start restore
                    if gcs.enabled():
                        threading.Thread(target=export_sales_snapshot, daemon=True).start()
                        gcs.upload_file(str(db.DB_PATH), 'backups/merlin-latest.db')
                    self._json({'ok': True, 'file': path.name,
                                'backups': backup.list_backups()})
                except Exception as e:
                    self._json({'ok': False, 'error': str(e)})
                return

            if self.path == '/api/admin/gcs-snapshot':
                if not self._require_auth('superadmin'): return
                try:
                    ok = export_sales_snapshot()
                    gcs.upload_file(str(db.DB_PATH), 'backups/merlin-latest.db')
                    con_snap = db.connect()
                    n = con_snap.execute('SELECT COUNT(*) FROM merlin_sales').fetchone()[0]
                    con_snap.close()
                    self._json({'ok': ok, 'sales_exported': n})
                except Exception as e:
                    self._json({'ok': False, 'error': str(e)})
                return

            # ── Restaurar backup ──────────────────────────────────────────
            if self.path == '/api/admin/db-restore':
                if not self._require_auth('superadmin'): return
                try:
                    import base64 as _b64, sqlite3 as _sqlite3, shutil as _shutil, tempfile as _tmpmod
                    db_b64 = body.get('db_base64', '')
                    if not db_b64:
                        self._json({'ok': False, 'error': 'Falta db_base64'}); return
                    db_bytes = _b64.b64decode(db_b64)
                    if db_bytes[:6] != b'SQLite':
                        self._json({'ok': False, 'error': 'Archivo no es un SQLite válido'}); return
                    # Write to temp file, then copy to DB_PATH atomically
                    _tmp = _tmpmod.NamedTemporaryFile(delete=False, suffix='.db')
                    _tmp.write(db_bytes); _tmp.close()
                    db.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
                    _shutil.copy2(_tmp.name, str(db.DB_PATH))
                    try: os.unlink(_tmp.name)
                    except: pass
                    # Run migrations
                    db.init_db()
                    # Reload auth sessions
                    _rcon = db.connect()
                    # Sync roles from ALLOWED_USERS
                    for _email, _role in auth.ALLOWED_USERS.items():
                        _rcon.execute("UPDATE users SET role=? WHERE email=?", (_role, _email))
                    _rcon.commit()
                    auth.warmup(_rcon)
                    _sales = _rcon.execute('SELECT COUNT(*) FROM merlin_sales').fetchone()[0]
                    _pl = _rcon.execute('SELECT COUNT(*) FROM pl_monthly').fetchone()[0]
                    _rcon.close()
                    # Rebuild data.json
                    if _pl > 0:
                        _d2 = build_data_from_db()
                        with open(DATA_JSON, 'w', encoding='utf-8') as _f:
                            json.dump(_d2, _f, ensure_ascii=False, indent=2)
                    # Upload to GCS as backup
                    if gcs.enabled():
                        gcs.upload_file(str(db.DB_PATH), 'backups/merlin-latest.db')
                        print(f'[DB-Restore] Subido a GCS — {_sales} ventas, {_pl} filas EERR')
                    print(f'[DB-Restore] BD restaurada desde browser — {_sales} ventas, {_pl} filas EERR')
                    self._json({'ok': True, 'sales': _sales, 'pl': _pl})
                except Exception as e:
                    import traceback; print(f'[DB-Restore] ERROR: {traceback.format_exc()}')
                    self._json({'ok': False, 'error': str(e)})
                return

            if self.path == '/api/admin/restore':
                if not self._require_auth('superadmin'): return
                try:
                    import sqlite3 as _sqlite3
                    filename = (body.get('filename') or '').strip()
                    if not filename or '/' in filename or '\\' in filename or '..' in filename:
                        self._json({'ok': False, 'error': 'Nombre de archivo inválido'}, 400); return
                    src_path = backup.BACKUP_DIR / filename
                    if not src_path.exists():
                        self._json({'ok': False, 'error': 'Archivo no encontrado'}, 404); return
                    # Backup actual antes de restaurar (seguridad)
                    backup.run('pre_restore')
                    # Restaurar: copiar backup → merlin.db usando SQLite backup API
                    _src = _sqlite3.connect(str(src_path))
                    _dst = _sqlite3.connect(str(backup.DB_PATH))
                    _src.backup(_dst)
                    _dst.close(); _src.close()
                    # Reconstruir data.json desde la DB restaurada
                    _d2 = build_data_from_db()
                    with open(DATA_JSON, 'w', encoding='utf-8') as _f:
                        json.dump(_d2, _f, ensure_ascii=False, indent=2)
                    _rcon = db.connect()
                    _pl_rows = _rcon.execute('SELECT COUNT(*) FROM pl_monthly').fetchone()[0]
                    _rcon.close()
                    print(f'[Restore] DB restaurada desde {filename} — {_pl_rows} filas EERR')
                    self._json({'ok': True, 'file': filename, 'pl_rows': _pl_rows,
                                'backups': backup.list_backups()})
                except Exception as e:
                    import traceback; print(f'[Restore] ERROR: {traceback.format_exc()}')
                    self._json({'ok': False, 'error': str(e)})
                return

            # ── ABM de tablas ─────────────────────────────────────────────
            tbl  = body.get('table','')
            if tbl not in ADMIN_WRITE:
                self._json({'error':'tabla no permitida'},400); return
            sess = self._require_auth('superadmin')
            if not sess: return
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

    def _handle_latam_abm_post(self, body):
        if not self._require_auth('admin'): return
        p   = self.path
        now = __import__('datetime').datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
        con = db.connect()
        try:
            if p == '/api/latam/projection-params/save':
                now_ts = __import__('datetime').datetime.utcnow().isoformat()
                sess   = self._require_auth('admin')
                if not sess: return
                if 'param_key' in body and 'param_value' in body:
                    try:
                        val = float(body['param_value'])
                    except (ValueError, TypeError):
                        self._json({'error':'param_value must be numeric'}, 400); return
                    con.execute('UPDATE latam_projection_config SET param_value=?,updated_at=?,updated_by=? WHERE param_key=?',
                                (val, now_ts, sess['email'], body['param_key']))
                elif 'year' in body:
                    year   = int(body['year'])
                    fields = {f: body[f] for f in ['rev_mult','ebitda_margin','sm_pct','ev_multiple','phase'] if f in body and body[f] is not None}
                    if fields:
                        sets = ', '.join(f'{k}=?' for k in fields)
                        con.execute(f'UPDATE latam_projection_model SET {sets},updated_at=?,updated_by=? WHERE year=?',
                                    list(fields.values()) + [now_ts, sess['email'], year])
                con.commit(); self._json({'ok': True})

            elif p == '/api/latam/market-intelligence/save':
                rid     = body.get('id')
                country = (body.get('country') or '').strip()
                vertical= (body.get('industry_vertical') or '').strip()
                pop     = int(body.get('current_population') or 0)
                count   = int(body.get('company_count_in_vertical') or 0)
                density = (body.get('estimated_data_density_score') or 'MEDIUM').strip()
                cagr    = float(body.get('market_cagr_next_5_years') or 0)
                ticket_raw = body.get('avg_ticket_usd')
                ticket  = int(ticket_raw) if ticket_raw not in (None, '', 0, '0') else None
                sam_pct_raw = body.get('sam_pct')
                sam_pct = float(sam_pct_raw) if sam_pct_raw not in (None, '', '0', 0) else 30.0
                dsrc    = body.get('data_sources_json') or '{}'
                if isinstance(dsrc, dict): dsrc = json.dumps(dsrc, ensure_ascii=False)
                if rid:
                    con.execute('UPDATE market_intelligence SET country=?,current_population=?,industry_vertical=?,'
                                'company_count_in_vertical=?,estimated_data_density_score=?,market_cagr_next_5_years=?,'
                                'data_sources_json=?,avg_ticket_usd=?,sam_pct=?,updated_at=? WHERE id=?',
                                (country,pop,vertical,count,density,cagr,dsrc,ticket,sam_pct,now,rid))
                else:
                    con.execute('INSERT INTO market_intelligence(country,current_population,industry_vertical,'
                                'company_count_in_vertical,estimated_data_density_score,market_cagr_next_5_years,'
                                'data_sources_json,avg_ticket_usd,sam_pct,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)',
                                (country,pop,vertical,count,density,cagr,dsrc,ticket,sam_pct,now))
                    rid = con.execute('SELECT last_insert_rowid()').fetchone()[0]
                con.commit(); self._json({'ok': True, 'id': rid})

            elif p == '/api/latam/market-intelligence/bulk-ticket':
                btype  = (body.get('type') or '').strip()   # 'vertical' | 'country'
                bvalue = (body.get('value') or '').strip()
                bticket_raw = body.get('ticket')
                bticket = int(bticket_raw) if bticket_raw not in (None,'','0',0) else None
                if not bvalue or not bticket:
                    self._json({'error': 'value y ticket son requeridos'}, 400); return
                if btype == 'vertical':
                    cur = con.execute(
                        'UPDATE market_intelligence SET avg_ticket_usd=?,updated_at=? WHERE industry_vertical=?',
                        (bticket, now, bvalue))
                elif btype == 'country':
                    cur = con.execute(
                        'UPDATE market_intelligence SET avg_ticket_usd=?,updated_at=? WHERE country=?',
                        (bticket, now, bvalue))
                else:
                    self._json({'error': 'type debe ser "vertical" o "country"'}, 400); return
                con.commit()
                self._json({'ok': True, 'updated': cur.rowcount, 'type': btype, 'value': bvalue, 'ticket': bticket})

            elif p == '/api/latam/market-intelligence/bulk-sam':
                btype  = (body.get('type') or '').strip()
                bvalue = (body.get('value') or '').strip()
                bpct_raw = body.get('sam_pct')
                bpct = float(bpct_raw) if bpct_raw not in (None,'','0',0) else None
                if not bvalue or bpct is None:
                    self._json({'error': 'value y sam_pct son requeridos'}, 400); return
                if btype == 'vertical':
                    cur = con.execute(
                        'UPDATE market_intelligence SET sam_pct=?,updated_at=? WHERE industry_vertical=?',
                        (bpct, now, bvalue))
                elif btype == 'country':
                    cur = con.execute(
                        'UPDATE market_intelligence SET sam_pct=?,updated_at=? WHERE country=?',
                        (bpct, now, bvalue))
                else:
                    self._json({'error': 'type debe ser "vertical" o "country"'}, 400); return
                con.commit()
                self._json({'ok': True, 'updated': cur.rowcount, 'type': btype, 'value': bvalue, 'sam_pct': bpct})

            elif p == '/api/latam/market-intelligence/bulk-ticket-grid':
                updates = body.get('updates', [])
                if not updates:
                    self._json({'error': 'updates requerido'}, 400); return
                updated = 0
                for u in updates:
                    country  = (u.get('country') or '').strip()
                    vertical = (u.get('vertical') or '').strip()
                    ticket_raw = u.get('ticket')
                    if not country or not vertical or ticket_raw is None:
                        continue
                    try:
                        ticket = int(ticket_raw)
                    except (ValueError, TypeError):
                        continue
                    cur = con.execute(
                        'UPDATE market_intelligence SET avg_ticket_usd=?,updated_at=? WHERE country=? AND industry_vertical=?',
                        (ticket, now, country, vertical))
                    updated += cur.rowcount
                con.commit()
                self._json({'ok': True, 'updated': updated})

            elif p == '/api/latam/market-intelligence/bulk-companies':
                updates = body.get('updates', [])
                if not updates:
                    self._json({'error': 'updates requerido'}, 400); return
                updated = 0
                for u in updates:
                    country  = (u.get('country') or '').strip()
                    vertical = (u.get('vertical') or '').strip()
                    count_raw = u.get('count')
                    if not country or not vertical or count_raw is None:
                        continue
                    try:
                        count = int(count_raw)
                    except (ValueError, TypeError):
                        continue
                    cur = con.execute(
                        'UPDATE market_intelligence SET company_count_in_vertical=?,updated_at=? WHERE country=? AND industry_vertical=?',
                        (count, now, country, vertical))
                    updated += cur.rowcount
                con.commit()
                self._json({'ok': True, 'updated': updated})

            elif p == '/api/latam/market-intelligence/research':
                country     = (body.get('country') or '').strip()
                vertical    = (body.get('vertical') or '').strip()
                custom_q    = (body.get('query') or '').strip()
                period      = (body.get('period') or '2025-2026').strip()
                min_emp     = body.get('min_employees')
                min_clients = body.get('min_clients')
                if not country or not vertical:
                    self._json({'error': 'country y vertical son requeridos'}, 400); return
                reg = COUNTRY_REGULATORS.get(country, 'reguladores locales')
                ctx_v = VERTICAL_COUNTRY_CONTEXT.get(
                    (vertical, country),
                    VERTICAL_CONTEXT.get(vertical, vertical)
                )
                if not custom_q:
                    filters = []
                    if min_emp:
                        filters.append(f'con más de {int(min_emp):,} empleados')
                    if min_clients:
                        filters.append(f'con más de {int(min_clients):,} clientes B2C activos')
                    filter_str = (', filtrando solo empresas ' + ' y '.join(filters)) if filters else ''
                    custom_q = (
                        f'Investigá cuántas empresas del segmento "{vertical}" existen actualmente en {country} '
                        f'(datos {period}){filter_str}. Segmento específico: {ctx_v}. '
                        f'Consultá reguladores como {reg}, cámaras sectoriales, censos empresariales '
                        f'y estadísticas gubernamentales. '
                        f'Si no hay un dato exacto consolidado, calculá una estimación razonada '
                        f'sumando los subsegmentos disponibles.'
                    )
                try:
                    result = _call_research_api(custom_q)
                    # Try to parse JSON from response
                    text = result['text'].strip()
                    parsed = None
                    try:
                        # Strip markdown fences if present
                        clean = re.sub(r'^```[a-z]*\n?', '', text, flags=re.M)
                        clean = re.sub(r'\n?```$', '', clean, flags=re.M).strip()
                        parsed = json.loads(clean)
                    except Exception:
                        # Fallback: extract first number in context
                        nums = re.findall(r'\b(\d[\d.,]*)\b', text)
                        count_guess = None
                        for n in nums:
                            val = int(re.sub(r'[.,]', '', n))
                            if 1 <= val <= 500000:
                                count_guess = val
                                break
                        parsed = {'count': count_guess, 'confidence': 'low', 'notes': 'Extraído automáticamente del texto.', 'sources': []}
                    companies = parsed.get('companies', [])
                    if isinstance(companies, list):
                        companies = [c for c in companies if isinstance(c, dict) and c.get('name')]
                    else:
                        companies = []
                    self._json({
                        'ok': True,
                        'country': country, 'vertical': vertical,
                        'query': custom_q,
                        'count': parsed.get('count'),
                        'confidence': parsed.get('confidence', 'medium'),
                        'notes': parsed.get('notes', ''),
                        'sources': parsed.get('sources', result.get('citations', [])),
                        'companies': companies,
                        'raw_text': text,
                    })
                except ValueError as e:
                    self._json({'error': str(e)}, 400)
                except Exception as e:
                    self._json({'error': f'Error Perplexity: {e}'}, 500)

            elif p == '/api/latam/market-intelligence/delete':
                rid = body.get('id')
                if not rid: self._json({'error':'id requerido'},400); return
                con.execute('DELETE FROM market_intelligence WHERE id=?', (rid,))
                con.commit(); self._json({'ok': True})

            elif p == '/api/latam/competitors/save':
                rid     = body.get('id')
                country = (body.get('country') or '').strip()
                name    = (body.get('competitor_name') or '').strip()
                url     = (body.get('website_url') or '').strip()
                svcs    = (body.get('core_services') or '').strip()
                execs   = body.get('key_executives_json') or '{}'
                clients = body.get('local_clients_and_cases_json') or '{}'
                if isinstance(execs, dict):   execs   = json.dumps(execs,   ensure_ascii=False)
                if isinstance(clients, dict): clients = json.dumps(clients, ensure_ascii=False)
                if rid:
                    con.execute('UPDATE competitor_intelligence SET country=?,competitor_name=?,website_url=?,'
                                'core_services=?,key_executives_json=?,local_clients_and_cases_json=?,updated_at=? WHERE id=?',
                                (country,name,url,svcs,execs,clients,now,rid))
                else:
                    con.execute('INSERT INTO competitor_intelligence(country,competitor_name,website_url,core_services,'
                                'key_executives_json,local_clients_and_cases_json,updated_at) VALUES(?,?,?,?,?,?,?)',
                                (country,name,url,svcs,execs,clients,now))
                    rid = con.execute('SELECT last_insert_rowid()').fetchone()[0]
                con.commit(); self._json({'ok': True, 'id': rid})

            elif p == '/api/latam/competitors/delete':
                rid = body.get('id')
                if not rid: self._json({'error':'id requerido'},400); return
                con.execute('DELETE FROM competitor_intelligence WHERE id=?', (rid,))
                con.commit(); self._json({'ok': True})

            elif p == '/api/latam/partners/save':
                rid      = body.get('id')
                country  = (body.get('country') or '').strip()
                name     = (body.get('partner_name') or '').strip()
                url      = (body.get('website_url') or '').strip()
                brands   = (body.get('represented_brands') or '').strip()
                segments = (body.get('target_segments_served') or '').strip()
                contact  = body.get('key_alliance_contact_json') or '{}'
                prop     = (body.get('partnership_value_proposition') or '').strip()
                if isinstance(contact, dict): contact = json.dumps(contact, ensure_ascii=False)
                if rid:
                    con.execute('UPDATE partner_scouting SET country=?,partner_name=?,website_url=?,'
                                'represented_brands=?,target_segments_served=?,key_alliance_contact_json=?,'
                                'partnership_value_proposition=?,updated_at=? WHERE id=?',
                                (country,name,url,brands,segments,contact,prop,now,rid))
                else:
                    con.execute('INSERT INTO partner_scouting(country,partner_name,website_url,represented_brands,'
                                'target_segments_served,key_alliance_contact_json,partnership_value_proposition,updated_at)'
                                ' VALUES(?,?,?,?,?,?,?,?)',
                                (country,name,url,brands,segments,contact,prop,now))
                    rid = con.execute('SELECT last_insert_rowid()').fetchone()[0]
                con.commit(); self._json({'ok': True, 'id': rid})

            elif p == '/api/latam/partners/delete':
                rid = body.get('id')
                if not rid: self._json({'error':'id requerido'},400); return
                con.execute('DELETE FROM partner_scouting WHERE id=?', (rid,))
                con.commit(); self._json({'ok': True})

            elif p == '/api/latam/target-companies/save':
                rid      = body.get('id')
                country  = (body.get('country') or '').strip()
                vertical = (body.get('vertical') or '').strip()
                name     = (body.get('company_name') or '').strip()
                if not name: self._json({'error':'company_name requerido'},400); return
                # Dedup guard: if no explicit id was given (new company being saved
                # from research results), check whether a company with the same
                # normalized name already exists for this country+vertical — name
                # variants like "Claro Argentina" / "Claro Argentina S.A." / "Claro
                # Argentina (AMX Argentina S.A.)" must resolve to one row, not three.
                if not rid and country and vertical:
                    target_key = _norm_company_name(name)
                    existing = con.execute(
                        'SELECT id, company_name FROM target_companies WHERE country=? AND vertical=?',
                        (country, vertical)).fetchall()
                    for ex in existing:
                        if _norm_company_name(ex['company_name']) == target_key:
                            rid = ex['id']
                            break
                website  = (body.get('website') or '').strip()
                linkedin = (body.get('linkedin_url') or '').strip()
                emp_raw  = body.get('employees_estimate')
                employees = int(emp_raw) if emp_raw not in (None,'','0') else None
                cli_raw  = body.get('clients_estimate')
                clients  = int(cli_raw) if cli_raw not in (None,'','0') else None
                rev_raw  = body.get('annual_revenue_usd')
                revenue  = int(rev_raw) if rev_raw not in (None,'','0') else None
                notes    = (body.get('notes') or '').strip()
                source   = (body.get('source') or 'manual').strip()
                researched_at = body.get('researched_at') or now
                dm_name      = body.get('decision_maker_name') or None
                dm_title     = body.get('decision_maker_title') or None
                dm_email     = body.get('decision_maker_email') or None
                dm_linkedin  = body.get('decision_maker_linkedin') or None
                dm_instagram = body.get('decision_maker_instagram') or None
                # Merge the single decisor field (if any) into the full contacts list —
                # a manual save should never drop contacts already found via crawling.
                existing_dms = []
                if rid:
                    existing_row = con.execute('SELECT decision_makers_json FROM target_companies WHERE id=?', (rid,)).fetchone()
                    if existing_row and existing_row['decision_makers_json']:
                        existing_dms = json.loads(existing_row['decision_makers_json'])
                new_dm = [{'name':dm_name,'title':dm_title,'email':dm_email,'linkedin':dm_linkedin,
                           'instagram':dm_instagram,'source':'manual'}] if dm_name else []
                dms_json = json.dumps(_merge_decision_makers(existing_dms, new_dm), ensure_ascii=False)
                if rid:
                    con.execute(
                        'UPDATE target_companies SET country=?,vertical=?,company_name=?,website=?,'
                        'linkedin_url=?,employees_estimate=?,clients_estimate=?,annual_revenue_usd=?,'
                        'notes=?,source=?,researched_at=?,updated_at=?,'
                        'decision_maker_name=?,decision_maker_title=?,decision_maker_email=?,'
                        'decision_maker_linkedin=?,decision_maker_instagram=?,decision_makers_json=? WHERE id=?',
                        (country,vertical,name,website,linkedin,employees,clients,revenue,
                         notes,source,researched_at,now,
                         dm_name,dm_title,dm_email,dm_linkedin,dm_instagram,dms_json,rid))
                else:
                    con.execute(
                        'INSERT INTO target_companies(country,vertical,company_name,website,linkedin_url,'
                        'employees_estimate,clients_estimate,annual_revenue_usd,notes,source,researched_at,updated_at,'
                        'decision_maker_name,decision_maker_title,decision_maker_email,decision_maker_linkedin,decision_maker_instagram,decision_makers_json)'
                        ' VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (country,vertical,name,website,linkedin,employees,clients,revenue,
                         notes,source,researched_at,now,
                         dm_name,dm_title,dm_email,dm_linkedin,dm_instagram,dms_json))
                    rid = con.execute('SELECT last_insert_rowid()').fetchone()[0]
                con.commit(); self._json({'ok': True, 'id': rid})

            elif p == '/api/latam/target-companies/remove-decision-maker':
                cid = body.get('id')
                dm_name_rm = (body.get('name') or '').strip().lower()
                if not cid or not dm_name_rm: self._json({'error':'id y name requeridos'},400); return
                row = con.execute('SELECT decision_makers_json FROM target_companies WHERE id=?', (cid,)).fetchone()
                dms_list = json.loads(row['decision_makers_json']) if row and row['decision_makers_json'] else []
                dms_list = [dm for dm in dms_list if (dm.get('name') or '').strip().lower() != dm_name_rm]
                con.execute('UPDATE target_companies SET decision_makers_json=?,updated_at=? WHERE id=?',
                            (json.dumps(dms_list, ensure_ascii=False), now, cid))
                con.commit()
                self._json({'ok': True, 'decision_makers': dms_list})

            elif p == '/api/latam/target-companies/enrich':
                cid = body.get('id')
                if not cid: self._json({'error':'id requerido'},400); return
                row = con.execute('SELECT * FROM target_companies WHERE id=?', (cid,)).fetchone()
                if not row: self._json({'error':'empresa no encontrada'},404); return
                row = dict(row)
                company  = row.get('company_name','')
                website  = row.get('website','')
                vertical = row.get('vertical','')
                country  = row.get('country','')
                # Load active ICP roles from DB
                icp_rows = con.execute(
                    'SELECT role_title, aliases FROM icp_roles WHERE active=1 ORDER BY priority, role_title'
                ).fetchall()
                if icp_rows:
                    role_list = '; '.join(
                        f"{r['role_title']}" + (f" (también conocido como: {r['aliases']})" if r['aliases'] else '')
                        for r in icp_rows
                    )
                else:
                    role_list = 'CDO, CTO, Head of Data, VP Technology, Gerente de TI'

                enrich_prompt = (
                    f'Para la empresa "{company}" ({website}), que opera en el sector {vertical} en {country}: '
                    f'Buscá en LinkedIn, Instagram y fuentes públicas el nombre completo, cargo actual, '
                    f'URL de perfil LinkedIn, perfil de Instagram (cuenta personal o profesional) '
                    f'y email corporativo (si es público) de las personas que ocupen alguno de estos roles: '
                    f'{role_list}. '
                    f'Priorizá los roles en ese orden de importancia. '
                    f'Incluí hasta 3 personas encontradas. '
                    f'También incluí el URL del perfil de LinkedIn de la empresa si lo encontrás.'
                )
                enrich_system = (
                    'Sos un investigador de inteligencia comercial B2B especializado en LATAM. '
                    'Tu tarea es encontrar los decisores clave de empresas específicas usando LinkedIn, Instagram y fuentes públicas. '
                    'Respondé SIEMPRE con JSON válido y nada más. Formato exacto:\n'
                    '{"company_linkedin": "<URL LinkedIn empresa o null>", '
                    '"decision_makers": [{"name": "<nombre completo>", "title": "<cargo actual>", '
                    '"linkedin": "<URL perfil LinkedIn o null>", '
                    '"instagram": "<URL o @handle Instagram o null>", '
                    '"email": "<email corporativo o null>", '
                    '"notes": "<contexto relevante breve>"}], '
                    '"confidence": "high"|"medium"|"low", '
                    '"sources": ["<URL>"]}'
                )
                import urllib.request as _ur
                if not PERPLEXITY_API_KEY:
                    self._json({'error':'PERPLEXITY_API_KEY no configurada'},400); return
                ep_payload = json.dumps({
                    'model': 'sonar-pro',
                    'messages': [
                        {'role':'system','content': enrich_system},
                        {'role':'user','content': enrich_prompt}
                    ],
                    'temperature': 0.1,
                }).encode()
                req2 = _ur.Request('https://api.perplexity.ai/chat/completions', data=ep_payload,
                    headers={'Authorization':f'Bearer {PERPLEXITY_API_KEY}','Content-Type':'application/json'})
                ctx2 = ssl.create_default_context()
                import urllib.parse as _up
                try:
                    with _ur.urlopen(req2, context=ctx2, timeout=30) as resp2:
                        ep_data = json.loads(resp2.read())
                    ep_text = ep_data['choices'][0]['message']['content'].strip()
                    ep_citations = ep_data.get('citations', [])
                    # Parse JSON from response
                    clean = re.sub(r'^```[a-z]*\n?','',ep_text,flags=re.M)
                    clean = re.sub(r'\n?```$','',clean,flags=re.M).strip()
                    ep_parsed = json.loads(clean)
                    dms = ep_parsed.get('decision_makers',[])
                    primary = dms[0] if dms else {}
                    # Save ALL decision-makers found (not just the primary) — merged with
                    # whatever was already saved from prior crawls / manual edits.
                    existing_row = con.execute('SELECT decision_makers_json FROM target_companies WHERE id=?', (cid,)).fetchone()
                    existing_dms = json.loads(existing_row['decision_makers_json']) if existing_row and existing_row['decision_makers_json'] else []
                    merged_dms = _merge_decision_makers(existing_dms, [{**dm, 'source': 'perplexity'} for dm in dms])
                    con.execute(
                        'UPDATE target_companies SET decision_maker_name=?,decision_maker_title=?,'
                        'decision_maker_linkedin=?,decision_maker_email=?,decision_maker_instagram=?,'
                        'decision_maker_notes=?,decision_makers_json=?,'
                        'linkedin_url=COALESCE(NULLIF(linkedin_url,""),?),enriched_at=?,updated_at=? WHERE id=?',
                        (primary.get('name'), primary.get('title'),
                         primary.get('linkedin'), primary.get('email'), primary.get('instagram'),
                         primary.get('notes'), json.dumps(merged_dms, ensure_ascii=False),
                         ep_parsed.get('company_linkedin'), now, now, cid)
                    )
                    con.commit()
                    self._json({'ok':True,'id':cid,'decision_makers':dms,
                                'company_linkedin':ep_parsed.get('company_linkedin'),
                                'confidence':ep_parsed.get('confidence','low'),
                                'sources':ep_parsed.get('sources',ep_citations),
                                'raw_text':ep_text})
                except json.JSONDecodeError:
                    self._json({'ok':True,'id':cid,'decision_makers':[],'raw_text':ep_text,
                                'warning':'No se pudo parsear JSON de Perplexity — ver raw_text'})

            elif p == '/api/latam/target-companies/enrich-linkedin':
                cid = body.get('id')
                if not cid: self._json({'error':'id requerido'}, 400); return
                row = con.execute('SELECT * FROM target_companies WHERE id=?', (cid,)).fetchone()
                if not row: self._json({'error':'empresa no encontrada'}, 404); return
                row = dict(row)
                li_url = row.get('decision_maker_linkedin', '')
                if not li_url:
                    self._json({'error': 'Este decisor no tiene URL de LinkedIn guardada. Primero usá Enriquecer con IA.'}, 400); return
                if not li_url.startswith('http'):
                    li_url = 'https://' + li_url
                if not PERPLEXITY_API_KEY:
                    self._json({'error': 'PERPLEXITY_API_KEY no configurada'}, 400); return
                li_system = (
                    'Sos un investigador de inteligencia comercial B2B. '
                    'Se te da una URL de perfil LinkedIn de un ejecutivo. '
                    'Buscá toda la información pública disponible sobre esa persona en LinkedIn y otras fuentes. '
                    'Respondé SIEMPRE con JSON válido y nada más. Formato exacto:\n'
                    '{"name": "<nombre completo>", '
                    '"title": "<cargo actual>", '
                    '"company": "<empresa actual>", '
                    '"email": "<email corporativo si es público, sino null>", '
                    '"instagram": "<@handle o URL de Instagram si está mencionado en alguna red pública, sino null>", '
                    '"phone": "<teléfono si está público, sino null>", '
                    '"location": "<ciudad, país>", '
                    '"about": "<resumen profesional de 1 oración en español>", '
                    '"experience": ["<cargo — empresa (año-año)>"], '
                    '"skills": ["<skill 1>", "<skill 2>"], '
                    '"confidence": "high"|"medium"|"low"}'
                )
                li_prompt = (
                    f'Perfil LinkedIn a analizar: {li_url}\n'
                    f'Empresa donde trabaja: {row.get("company_name", "")}\n'
                    f'Vertical: {row.get("vertical", "")} en {row.get("country", "")}\n'
                    f'Extraé toda la información pública del perfil: nombre completo, cargo actual, empresa, '
                    f'email corporativo (si está visible), Instagram (si está mencionado en redes), '
                    f'teléfono, ciudad, resumen profesional, historial laboral reciente y skills clave.'
                )
                import urllib.request as _ur
                ep2 = json.dumps({
                    'model': 'sonar-pro',
                    'messages': [
                        {'role': 'system', 'content': li_system},
                        {'role': 'user',   'content': li_prompt}
                    ],
                    'temperature': 0.1,
                }).encode()
                req3 = _ur.Request('https://api.perplexity.ai/chat/completions', data=ep2,
                    headers={'Authorization': f'Bearer {PERPLEXITY_API_KEY}', 'Content-Type': 'application/json'})

                def _pick(new_val, old_val):
                    return new_val if (new_val and str(new_val).lower() not in ('null', 'none', '')) else old_val

                def _proxycurl_enrich(li_url):
                    """Call Proxycurl and return normalized dict matching Perplexity schema."""
                    pc_url = f'https://nubela.co/proxycurl/api/v2/linkedin?linkedin_profile_url={li_url}&use_cache=if-present'
                    pc_req = _ur.Request(pc_url, headers={'Authorization': f'Bearer {PROXYCURL_API_KEY}'})
                    with _ur.urlopen(pc_req, timeout=30) as pc_resp:
                        pc = json.loads(pc_resp.read())
                    # Map Proxycurl fields to our schema
                    exps = pc.get('experiences') or []
                    exp_list = [
                        f"{e.get('title','?')} — {e.get('company','?')} ({e.get('starts_at',{}).get('year','?')}-{e.get('ends_at',{}).get('year','present') if e.get('ends_at') else 'present'})"
                        for e in exps[:5]
                    ]
                    skills_list = [s.get('name') for s in (pc.get('skills') or [])[:10] if s.get('name')]
                    emails = pc.get('personal_emails') or []
                    email = pc.get('work_email') or (emails[0] if emails else None)
                    location_parts = [pc.get('city'), pc.get('country_full_name')]
                    location = ', '.join(p for p in location_parts if p) or None
                    return {
                        'name':       pc.get('full_name'),
                        'title':      pc.get('headline') or pc.get('occupation'),
                        'company':    exps[0].get('company') if exps else None,
                        'email':      email,
                        'instagram':  None,
                        'phone':      pc.get('phone') or None,
                        'location':   location,
                        'about':      pc.get('summary'),
                        'experience': exp_list,
                        'skills':     skills_list,
                        'confidence': 'high',
                        'source':     'proxycurl',
                    }

                try:
                    with _ur.urlopen(req3, timeout=30) as resp3:
                        ep_data3 = json.loads(resp3.read())
                    ep_text3 = ep_data3['choices'][0]['message']['content'].strip()
                    clean3 = re.sub(r'^```json\s*', '', ep_text3, flags=re.M)
                    clean3 = re.sub(r'\n?```$', '', clean3, flags=re.M).strip()
                    parsed3 = json.loads(clean3)
                    source_used = 'perplexity'

                    # Fallback to Proxycurl if confidence low or name missing
                    needs_proxycurl = (
                        PROXYCURL_API_KEY and
                        (parsed3.get('confidence') == 'low' or not parsed3.get('name'))
                    )
                    if needs_proxycurl:
                        try:
                            pc_data = _proxycurl_enrich(li_url)
                            # Merge: prefer Proxycurl for structured fields, keep Perplexity for extras
                            for field in ('name', 'title', 'company', 'email', 'phone', 'location', 'about'):
                                parsed3[field] = _pick(pc_data.get(field), parsed3.get(field))
                            if pc_data.get('experience'):
                                parsed3['experience'] = pc_data['experience']
                            if pc_data.get('skills'):
                                parsed3['skills'] = pc_data['skills']
                            parsed3['confidence'] = 'high'
                            source_used = 'proxycurl'
                        except Exception as pc_err:
                            parsed3['proxycurl_error'] = str(pc_err)

                    con.execute(
                        'UPDATE target_companies SET '
                        'decision_maker_name=?, decision_maker_title=?, '
                        'decision_maker_email=?, decision_maker_instagram=?, '
                        'enriched_at=?, updated_at=? WHERE id=?',
                        (_pick(parsed3.get('name'),      row.get('decision_maker_name')),
                         _pick(parsed3.get('title'),     row.get('decision_maker_title')),
                         _pick(parsed3.get('email'),     row.get('decision_maker_email')),
                         _pick(parsed3.get('instagram'), row.get('decision_maker_instagram')),
                         now, now, cid)
                    )
                    con.commit()
                    parsed3['source_used'] = source_used
                    self._json({'ok': True, 'profile': parsed3})
                except json.JSONDecodeError:
                    self._json({'ok': True, 'profile': {}, 'raw': ep_text3,
                                'warning': 'No se pudo parsear JSON — ver raw'})
                except Exception as e:
                    self._json({'error': str(e)}, 500)

            elif p == '/api/latam/target-companies/delete':
                rid = body.get('id')
                if not rid: self._json({'error':'id requerido'},400); return
                con.execute('DELETE FROM target_companies WHERE id=?', (rid,))
                con.commit(); self._json({'ok': True})

            elif p == '/api/latam/buyer-personas/save':
                rid    = body.get('id')
                title  = (body.get('role_title') or '').strip()
                if not title: self._json({'error':'role_title requerido'},400); return
                dept   = (body.get('department') or '').strip()
                senior = (body.get('seniority') or 'Manager').strip()
                brole  = (body.get('buying_role') or 'Influencer').strip()
                vfocus = (body.get('vertical_focus') or '').strip()
                pains  = (body.get('pain_points') or '').strip()
                kpis   = (body.get('kpis') or '').strip()
                tools  = (body.get('tools_used') or '').strip()
                objections = (body.get('typical_objections') or '').strip()
                notes  = (body.get('notes') or '').strip()
                if rid:
                    con.execute(
                        'UPDATE buyer_personas SET role_title=?,department=?,seniority=?,buying_role=?,'
                        'vertical_focus=?,pain_points=?,kpis=?,tools_used=?,typical_objections=?,notes=?,updated_at=? WHERE id=?',
                        (title,dept,senior,brole,vfocus,pains,kpis,tools,objections,notes,now,rid))
                else:
                    con.execute(
                        'INSERT INTO buyer_personas(role_title,department,seniority,buying_role,vertical_focus,'
                        'pain_points,kpis,tools_used,typical_objections,notes,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                        (title,dept,senior,brole,vfocus,pains,kpis,tools,objections,notes,now))
                    rid = con.execute('SELECT last_insert_rowid()').fetchone()[0]
                con.commit(); self._json({'ok': True, 'id': rid})

            elif p == '/api/latam/buyer-personas/delete':
                rid = body.get('id')
                if not rid: self._json({'error':'id requerido'},400); return
                con.execute('DELETE FROM buyer_personas WHERE id=?', (rid,))
                con.commit(); self._json({'ok': True})

            elif p == '/api/latam/icp-roles/save':
                rid = body.get('id')
                # Toggle-only: allow updating just 'active' without role_title
                if rid and 'active' in body and 'role_title' not in body:
                    active = 1 if body['active'] not in (False, 0, '0', 'false') else 0
                    con.execute('UPDATE icp_roles SET active=?,updated_at=? WHERE id=?', (active,now,rid))
                    con.commit(); self._json({'ok':True,'id':rid}); return
                title   = (body.get('role_title') or '').strip()
                if not title: self._json({'error':'role_title requerido'},400); return
                aliases = (body.get('aliases') or '').strip()
                dept    = (body.get('department') or '').strip()
                priority= int(body.get('priority') or 3)
                active  = 1 if body.get('active') not in (False, 0, '0', 'false') else 0
                notes   = (body.get('notes') or '').strip()
                if rid:
                    con.execute(
                        'UPDATE icp_roles SET role_title=?,aliases=?,department=?,priority=?,active=?,notes=?,updated_at=? WHERE id=?',
                        (title,aliases,dept,priority,active,notes,now,rid))
                else:
                    con.execute(
                        'INSERT INTO icp_roles(role_title,aliases,department,priority,active,notes,updated_at) VALUES(?,?,?,?,?,?,?)',
                        (title,aliases,dept,priority,active,notes,now))
                    rid = con.execute('SELECT last_insert_rowid()').fetchone()[0]
                con.commit(); self._json({'ok':True,'id':rid})

            elif p == '/api/latam/icp-roles/delete':
                rid = body.get('id')
                if not rid: self._json({'error':'id requerido'},400); return
                con.execute('DELETE FROM icp_roles WHERE id=?', (rid,))
                con.commit(); self._json({'ok': True})

        except Exception as e:
            import traceback
            self._json({'error':str(e),'trace':traceback.format_exc()},500)
        finally:
            con.close()

if __name__ == '__main__':
    import sqlite3 as _sqlite3_boot
    import shutil as _shutil

    CLOUD_RUN = bool(os.environ.get('K_SERVICE'))
    server_dir = str(BASE.parent)

    def _background_init():
        """All heavy initialization runs here — AFTER the HTTP server is already listening."""
        import time as _time
        try:
            # ── Restaurar DB desde GCS si el disco está vacío ───────────────
            _db_path = db.DB_PATH
            _gcs_db_key = 'backups/merlin-latest.db'
            try:
                if gcs.enabled():
                    _db_missing = not _db_path.exists() or _db_path.stat().st_size < 8192
                    if _db_missing:
                        print('[Merlin] DB local ausente — intentando restaurar desde GCS...')
                        _tmp = gcs.download_to_temp(_gcs_db_key)
                        if _tmp:
                            _db_path.parent.mkdir(parents=True, exist_ok=True)
                            _shutil.copy2(_tmp, str(_db_path))
                            try: os.unlink(_tmp)
                            except: pass
                            print('[Merlin] DB restaurada desde GCS.')
                        else:
                            print('[Merlin] Sin backup en GCS — DB vacía.')
            except Exception as _ge:
                print(f'[Merlin] GCS restore error (ignorado): {_ge}')

            # ── DB init ──────────────────────────────────────────────────────
            db.init_db()

            # Migraciones de columnas (idempotentes)
            for _tbl, _col, _type in [
                ('target_companies', 'decision_makers_json', 'TEXT'),
                ('merlin_clients',   'fecha_alta',           'DATE'),
            ]:
                _mc = db.connect()
                try:
                    _mc.execute(f'ALTER TABLE {_tbl} ADD COLUMN {_col} {_type}')
                    _mc.commit()
                    print(f'[Merlin] {_tbl}.{_col} agregada')
                except _sqlite3_boot.OperationalError:
                    pass
                finally:
                    _mc.close()

            # Sincronizar roles desde ALLOWED_USERS
            _rcon = db.connect()
            try:
                for _email, _role in auth.ALLOWED_USERS.items():
                    _existing = _rcon.execute('SELECT id, role FROM users WHERE email=?', (_email,)).fetchone()
                    if _existing and _existing['role'] != _role:
                        _rcon.execute('UPDATE users SET role=? WHERE email=?', (_role, _email))
                        print(f'[Merlin] Rol actualizado: {_email} → {_role}')
                _rcon.commit()
            finally:
                _rcon.close()

            # Rebuild data.json desde DB
            _con = db.connect()
            try:
                _pl_count = _con.execute('SELECT COUNT(*) FROM pl_monthly').fetchone()[0]
                _sales_count = _con.execute('SELECT COUNT(*) FROM merlin_sales').fetchone()[0]
            finally:
                auth.warmup(_con)
                _con.close()

            if _pl_count > 0:
                print(f'[Merlin] Cargando datos desde DB ({_pl_count} filas)...')
                _d = build_data_from_db()
                with open(DATA_JSON, 'w', encoding='utf-8') as f: json.dump(_d, f, ensure_ascii=False, indent=2)
                print('[Merlin] data.json OK')
            else:
                print('[Merlin] DB sin datos EERR — iniciando vacío.')
                with open(DATA_JSON, 'w', encoding='utf-8') as f: json.dump({}, f)

            # Auto-restore ventas AR
            if _sales_count == 0 and gcs.enabled():
                try:
                    n = import_sales_snapshot()
                    if n > 0:
                        print(f'[Merlin] Snapshot importado: {n} ventas.')
                    else:
                        print('[Merlin] Sin snapshot — parseando PDFs desde GCS...')
                        _res = sync_sales_from_invoices(str(AR_DIR / 'Ventas'))
                        n2 = _res.get('inserted', 0)
                        print(f'[Merlin] Parseo completado: {n2} facturas.')
                        if n2 > 0:
                            export_sales_snapshot()
                except Exception as _se:
                    print(f'[Merlin] Auto-restore ventas error: {_se}')

            # Backup periódico cada 30 min
            if gcs.enabled():
                def _periodic_backup():
                    _time.sleep(120)
                    while True:
                        try:
                            gcs.upload_file(str(db.DB_PATH), 'backups/merlin-latest.db')
                            print('[Merlin] Backup periódico DB → GCS ok')
                        except Exception as _be:
                            print(f'[Merlin] Backup periódico error: {_be}')
                        _time.sleep(1800)
                threading.Thread(target=_periodic_backup, daemon=True).start()
                print('[Merlin] Backup periódico GCS habilitado.')

        except Exception as _init_err:
            print(f'[Merlin] ERROR en background_init: {_init_err}')
            import traceback as _tb
            _tb.print_exc()

    # ── Inicialización síncrona MÍNIMA — rápida, necesaria antes del primer request ──
    db.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db.init_db()          # crea todas las tablas — sin esto las primeras requests explotan
    # warmup de sesiones (carga la caché en memoria para que el login funcione de inmediato)
    _wcon = db.connect()
    auth.warmup(_wcon)
    _wcon.close()
    # data.json vacío como placeholder; el background_init lo reemplaza con datos reales
    with open(DATA_JSON, 'w', encoding='utf-8') as f: json.dump({}, f)
    print('[Merlin] Init básico OK — arrancando servidor...')

    # ── Cloud Run mode (K_SERVICE env var is always set by Cloud Run) ─────────
    CLOUD_RUN = bool(os.environ.get('K_SERVICE'))

    if CLOUD_RUN:
        port = int(os.environ.get('PORT', 8080))
        server = ThreadedHTTPServer(
            ('0.0.0.0', port),
            lambda *a, **kw: Handler(*a, directory=server_dir, **kw)
        )
        # Lanzar init pesado en background DESPUÉS de bindear el puerto
        threading.Thread(target=_background_init, daemon=True).start()
        sep = '-' * 58
        print()
        print(sep)
        print(f'  Merlin DQ -- Cloud Run (HTTP en puerto {port})')
        print(sep)
        print()
        server.serve_forever()
    else:
        USE_HTTP = os.environ.get('MERLIN_HTTP', '').lower() in ('1', 'true', 'yes') or DEV_MODE

        if USE_HTTP:
            # ── Local HTTP (dev mode) ─────────────────────────────────────────
            server = ThreadedHTTPServer(
                ('127.0.0.1', 8765),
                lambda *a, **kw: Handler(*a, directory=server_dir, **kw)
            )
            threading.Thread(target=_background_init, daemon=True).start()
            sep = '-' * 58
            print()
            print(sep)
            print('  Merlin DQ -- HTTP (modo dev)')
            print(sep)
            print(f'  URL:  http://127.0.0.1:8765/merlin-eerr')
            print(sep)
            print()
            threading.Timer(1.5, lambda: webbrowser.open('http://127.0.0.1:8765/merlin-eerr')).start()
            server.serve_forever()
        else:
            # ── Local: TLS self-signed ────────────────────────────────────────────
            cert_path, key_path = crypto.ensure_tls_cert()

            if not crypto.install_cert_windows():
                print('[TLS] Para evitar advertencias del browser, ejecutá UNA VEZ como administrador:')
                print(f'      certutil -addstore -f "Root" "{cert_path}"')

            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            ctx.load_cert_chain(certfile=str(cert_path), keyfile=str(key_path))

            crypto.harden_data_dir(BASE.parent / 'datos')

            server = ThreadedHTTPServer(
                ('127.0.0.1', 8765),
                lambda *a, **kw: Handler(*a, directory=server_dir, **kw)
            )
            server.socket = ctx.wrap_socket(server.socket, server_side=True)

            threading.Thread(target=_background_init, daemon=True).start()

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
