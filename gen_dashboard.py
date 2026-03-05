import os, json

OUT = r'E:\Mi unidad\ANTIGRAVITY-NOTEBOOKLM\dashboard\index.html'

# ── DATA ──────────────────────────────────────────────────────────────────
MONTHS = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']

data = {
    'arg2025': {
        'label': '🇦🇷 Argentina 2025',
        'subtitle': 'Estado de Resultados Real',
        'currency': 'USD',
        'flag': '🇦🇷',
        'color': '#10b981',
        'ingresos': {
            'real': [233267,134149,206799,159472,192323,500212,240563,306329,341901,265455,280635,405262],
            'ppto': [233267,134149,206799,159472,192323,506519,315385,565385,444286,263793,173793,413333],
        },
        'gastos': {
            'real': [187632,174526,269396,204277,164440,226951,131114,174501,189039,183864,181197,250718],
            'ppto': [187632,174526,269396,204277,168448,219049,176656,183507,170458,184156,173660,239376],
        },
        'resultado': {
            'real': [45635,-40377,-62597,-44805,27883,273261,109450,131828,152862,81592,99437,154544],
            'ppto': [45635,-40377,-62597,-44805,23875,287470,138729,381877,273828,79637,133,173958],
        },
        'areas': {
            'labels': ['Implementación','I&D','Administración','Comercialización','Impuestos'],
            'real':   [342639, 1337193, 267734, 355240, 69444],
            'ppto':   [353300, 1378208, 269766, 313644, 37317],
        },
        'totals': {'ing_real':3260131,'ing_ppto':3608504,'gas_real':2348210,'gas_ppto':2347132,'res_real':911921,'res_ppto':1261371},
    },
    'arg2026': {
        'label': '🇦🇷 Argentina 2026',
        'subtitle': 'Presupuesto 2026 (Enero: Real)',
        'currency': 'USD',
        'flag': '🇦🇷',
        'color': '#6366f1',
        'ingresos': {
            'real':  [298013,0,0,0,0,0,0,0,0,0,0,0],
            'ppto':  [314359,222155,41600,418845,169243,274692,353057,812056,492097,223745,411300,542429],
        },
        'gastos': {
            'real':  [195361,0,0,0,0,0,0,0,0,0,0,0],
            'ppto':  [202282,207113,315939,214883,211441,288432,232014,232632,222126,229855,234849,302187],
        },
        'resultado': {
            'real':  [102652,0,0,0,0,0,0,0,0,0,0,0],
            'ppto':  [112077,15042,-274340,203962,-42197,-13740,121044,579424,269971,-6111,176451,240242],
        },
        'areas': {
            'labels': ['Implementación','I&D','Administración','Comercialización','Impuestos'],
            'real':   [26985, 102848, 21875, 26990, 9326],
            'ppto':   [395253, 1525363, 390361, 401915, 167866],
        },
        'totals': {'ing_real':298013,'ing_ppto':4275579,'gas_real':195361,'gas_ppto':2886677,'res_real':102652,'res_ppto':1388902},
    },
    'mx2026': {
        'label': '🇲🇽 México 2026',
        'subtitle': 'Presupuesto de expansión MX',
        'currency': 'USD',
        'flag': '🇲🇽',
        'color': '#f59e0b',
        'ingresos': {
            'real':  [0,0,0,0,0,0,0,0,0,0,0,0],
            'ppto':  [0,0,100000,0,0,100000,0,0,100000,0,0,100000],
        },
        'gastos': {
            'real':  [0,0,0,0,0,0,0,0,0,0,0,0],
            'ppto':  [6903,14228,79942,7198,7285,26285,7297,7484,26484,7765,7765,34057],
        },
        'resultado': {
            'real':  [0,0,0,0,0,0,0,0,0,0,0,0],
            'ppto':  [-6903,-14228,20058,-7198,-7285,73715,-7297,-7484,73516,-7765,-7765,65943],
        },
        'areas': {
            'labels': ['Operación','Nómina','Honorarios','Publicidad','Otros'],
            'real':   [0, 0, 0, 0, 0],
            'ppto':   [57900, 73332, 16570, 3366, 20000],
        },
        'totals': {'ing_real':0,'ing_ppto':400000,'gas_real':0,'gas_ppto':471183,'res_real':0,'res_ppto':-71183},
    },
    'eeuu2026': {
        'label': '🇺🇸 EEUU 2026',
        'subtitle': 'Presupuesto de expansión USA',
        'currency': 'USD',
        'flag': '🇺🇸',
        'color': '#3b82f6',
        'ingresos': {
            'real':  [0,0,0,0,0,0,0,0,0,0,0,0],
            'ppto':  [0,0,100000,0,100000,0,0,0,100000,0,0,100000],
        },
        'gastos': {
            'real':  [0,0,0,0,0,0,0,0,0,0,0,0],
            'ppto':  [0,0,12678,0,12678,0,7201,0,7288,0,7768,0],
        },
        'resultado': {
            'real':  [0,0,0,0,0,0,0,0,0,0,0,0],
            'ppto':  [0,0,87322,0,87322,0,-7201,0,92712,0,-7768,0],
        },
        'areas': {
            'labels': ['Operación','Nómina','Honorarios','Publicidad','Otros'],
            'real':   [0, 0, 0, 0, 0],
            'ppto':   [48900, 67984, 14302, 1384, 12000],
        },
        'totals': {'ing_real':0,'ing_ppto':400000,'gas_real':0,'gas_ppto':162691,'res_real':0,'res_ppto':225681},
    },
}

data_json = json.dumps(data, ensure_ascii=False)

# ── HTML ───────────────────────────────────────────────────────────────────
html = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>Dashboard Global EERR 2025–2026 | ASES Consulting SA</title>
<meta name="description" content="Dashboard financiero global: Argentina 2025 real, Argentina 2026, México 2026 y EEUU 2026 — ASES Consulting SA"/>
<script src="https://cdn.tailwindcss.com"></script>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet"/>
<style>
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Inter',sans-serif;background:#060d1f;color:#f1f5f9;min-height:100vh}
::-webkit-scrollbar{width:5px}::-webkit-scrollbar-track{background:#060d1f}
::-webkit-scrollbar-thumb{background:rgba(255,255,255,0.15);border-radius:3px}
.glass{background:rgba(255,255,255,0.04);backdrop-filter:blur(12px);border:1px solid rgba(255,255,255,0.08)}
.card{background:linear-gradient(135deg,rgba(255,255,255,0.07),rgba(255,255,255,0.02));backdrop-filter:blur(16px);border:1px solid rgba(255,255,255,0.1);border-radius:18px;padding:20px;transition:all .3s}
.card:hover{transform:translateY(-2px);box-shadow:0 20px 40px rgba(0,0,0,0.3);border-color:rgba(255,255,255,0.18)}
.chart-card{background:rgba(255,255,255,0.03);border:1px solid rgba(255,255,255,0.07);border-radius:16px;padding:20px;transition:all .3s}
.chart-card:hover{background:rgba(255,255,255,0.045);border-color:rgba(255,255,255,0.12)}
.tab-btn{padding:8px 18px;border-radius:10px;font-size:12px;font-weight:600;cursor:pointer;border:1px solid rgba(255,255,255,0.1);background:rgba(255,255,255,0.04);color:#64748b;transition:all .25s;white-space:nowrap}
.tab-btn:hover{color:#e2e8f0;background:rgba(255,255,255,0.08)}
.tab-btn.active{color:#fff;border-color:transparent}
.country-card{border:2px solid rgba(255,255,255,0.08);border-radius:16px;padding:16px;cursor:pointer;transition:all .25s;background:rgba(255,255,255,0.03)}
.country-card:hover{border-color:rgba(255,255,255,0.2);background:rgba(255,255,255,0.06);transform:translateY(-2px)}
.country-card.selected{border-color:currentColor}
.badge{padding:3px 10px;border-radius:20px;font-size:11px;font-weight:600}
.badge-g{background:rgba(16,185,129,.15);color:#34d399;border:1px solid rgba(16,185,129,.3)}
.badge-r{background:rgba(239,68,68,.15);color:#f87171;border:1px solid rgba(239,68,68,.3)}
.badge-b{background:rgba(99,102,241,.15);color:#a5b4fc;border:1px solid rgba(99,102,241,.3)}
.badge-a{background:rgba(245,158,11,.15);color:#fbbf24;border:1px solid rgba(245,158,11,.3)}
.kpi-icon{width:40px;height:40px;border-radius:12px;display:flex;align-items:center;justify-content:center;flex-shrink:0}
.section-title{font-size:11px;font-weight:700;color:#475569;text-transform:uppercase;letter-spacing:.07em;margin-bottom:12px}
.prog-bg{background:rgba(255,255,255,0.06);border-radius:4px;height:6px;overflow:hidden;margin:4px 0}
.prog-fill{height:100%;border-radius:4px;transition:width .8s ease}
@keyframes fadeUp{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
.fade1{animation:fadeUp .4s .05s forwards;opacity:0}
.fade2{animation:fadeUp .4s .15s forwards;opacity:0}
.fade3{animation:fadeUp .4s .25s forwards;opacity:0}
.fade4{animation:fadeUp .4s .35s forwards;opacity:0}
.fade5{animation:fadeUp .4s .45s forwards;opacity:0}
.tab-panel{display:none}.tab-panel.active{display:block}
.stat-row{display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid rgba(255,255,255,0.05)}
.stat-row:last-child{border-bottom:none}
</style>
</head>
<body>
<header class="glass sticky top-0 z-50 border-b border-white/5 px-5 py-3">
  <div style="max-width:1600px;margin:0 auto;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
    <div style="display:flex;align-items:center;gap:12px">
      <div style="width:38px;height:38px;border-radius:11px;background:linear-gradient(135deg,#6366f1,#8b5cf6);display:flex;align-items:center;justify-content:center;flex-shrink:0">
        <svg width="18" height="18" fill="none" stroke="white" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3.055 11H5a2 2 0 012 2v1a2 2 0 002 2 2 2 0 012 2v2.945M8 3.935V5.5A2.5 2.5 0 0010.5 8h.5a2 2 0 012 2 2 2 0 104 0 2 2 0 012-2h1.064M15 20.488V18a2 2 0 012-2h3.064"/></svg>
      </div>
      <div>
        <div style="font-size:14px;font-weight:800;color:#fff">ASES Consulting SA</div>
        <div style="font-size:11px;color:#475569">Dashboard Global · Ejercicios 2025–2026</div>
      </div>
    </div>
    <div style="display:flex;gap:6px;flex-wrap:wrap" id="main-tabs">
      <button class="tab-btn active" data-tab="global" onclick="switchTab('global')" style="background:linear-gradient(135deg,#6366f1,#8b5cf6);border-color:transparent;color:#fff">🌍 Global</button>
      <button class="tab-btn" data-tab="arg2025" onclick="switchTab('arg2025')">🇦🇷 ARG 2025</button>
      <button class="tab-btn" data-tab="arg2026" onclick="switchTab('arg2026')">🇦🇷 ARG 2026</button>
      <button class="tab-btn" data-tab="mx2026" onclick="switchTab('mx2026')">🇲🇽 MX 2026</button>
      <button class="tab-btn" data-tab="eeuu2026" onclick="switchTab('eeuu2026')">🇺🇸 EEUU 2026</button>
    </div>
    <div style="font-size:11px;color:#334155">📅 Feb 2026</div>
  </div>
</header>

<main style="max-width:1600px;margin:0 auto;padding:20px 20px 48px">

<!-- ── GLOBAL TAB ────────────────────────────── -->
<div id="tab-global" class="tab-panel active">
  <div style="margin-bottom:20px">
    <div class="section-title">Resumen Ejecutivo Global</div>
    <!-- Global KPIs -->
    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:20px">
      <div class="card fade1">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:14px">
          <div class="kpi-icon" style="background:rgba(16,185,129,.15);border:1px solid rgba(16,185,129,.3)">
            <svg width="16" height="16" fill="none" stroke="#10b981" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6"/></svg>
          </div>
          <span class="badge badge-g">2026 PPTO</span>
        </div>
        <div style="font-size:11px;color:#64748b;margin-bottom:3px">Ingresos Globales</div>
        <div style="font-size:24px;font-weight:800;color:#fff;letter-spacing:-.5px">USD 5.08M</div>
        <div style="font-size:11px;color:#475569;margin-top:5px">vs 2025 Real: USD 3.26M <span style="color:#10b981">▲ 55.8%</span></div>
      </div>
      <div class="card fade2">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:14px">
          <div class="kpi-icon" style="background:rgba(239,68,68,.15);border:1px solid rgba(239,68,68,.3)">
            <svg width="16" height="16" fill="none" stroke="#ef4444" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M13 17h8m0 0V9m0 8l-8-8-4 4-6-6"/></svg>
          </div>
          <span class="badge badge-r">Global</span>
        </div>
        <div style="font-size:11px;color:#64748b;margin-bottom:3px">Gastos Globales</div>
        <div style="font-size:24px;font-weight:800;color:#fff;letter-spacing:-.5px">USD 3.83M</div>
        <div style="font-size:11px;color:#475569;margin-top:5px">vs 2025 Real: USD 2.35M <span style="color:#ef4444">▲ 63.1%</span></div>
      </div>
      <div class="card fade3">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:14px">
          <div class="kpi-icon" style="background:rgba(99,102,241,.15);border:1px solid rgba(99,102,241,.3)">
            <svg width="16" height="16" fill="none" stroke="#818cf8" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"/></svg>
          </div>
          <span class="badge badge-b">Neto</span>
        </div>
        <div style="font-size:11px;color:#64748b;margin-bottom:3px">Resultado Neto Global</div>
        <div style="font-size:24px;font-weight:800;color:#fff;letter-spacing:-.5px">USD 1.25M</div>
        <div style="font-size:11px;color:#475569;margin-top:5px">vs 2025 Real: USD 912K <span style="color:#10b981">▲ 36.7%</span></div>
      </div>
      <div class="card fade4">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:14px">
          <div class="kpi-icon" style="background:rgba(245,158,11,.15);border:1px solid rgba(245,158,11,.3)">
            <svg width="16" height="16" fill="none" stroke="#f59e0b" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3.055 11H5a2 2 0 012 2v1a2 2 0 002 2 2 2 0 012 2v2.945"/></svg>
          </div>
          <span class="badge badge-a">Mercados</span>
        </div>
        <div style="font-size:11px;color:#64748b;margin-bottom:3px">Nuevos Mercados</div>
        <div style="font-size:24px;font-weight:800;color:#fff;letter-spacing:-.5px">2 países</div>
        <div style="font-size:11px;color:#475569;margin-top:5px">🇲🇽 México + 🇺🇸 EEUU · Target: USD 800K</div>
      </div>
    </div>

    <!-- Country Comparison + Pie -->
    <div style="display:grid;grid-template-columns:3fr 2fr;gap:18px;margin-bottom:20px">
      <div class="chart-card fade2">
        <div style="font-size:13px;font-weight:700;color:#fff;margin-bottom:4px">Ingresos vs Gastos por Mercado</div>
        <div style="font-size:11px;color:#475569;margin-bottom:16px">Presupuesto 2026 vs Real 2025 (USD)</div>
        <div style="position:relative;height:260px"><canvas id="g-bar"></canvas></div>
      </div>
      <div class="chart-card fade3">
        <div style="font-size:13px;font-weight:700;color:#fff;margin-bottom:4px">Composición de Ingresos 2026</div>
        <div style="font-size:11px;color:#475569;margin-bottom:12px">Participación por mercado</div>
        <div style="position:relative;height:190px"><canvas id="g-donut"></canvas></div>
        <div style="margin-top:14px;display:flex;flex-direction:column;gap:7px">
          <div style="display:flex;align-items:center;justify-content:space-between"><span style="display:flex;align-items:center;gap:6px;font-size:11px;color:#94a3b8"><span style="width:9px;height:9px;border-radius:50%;background:#10b981;display:inline-block"></span>ARG 2025</span><span style="font-size:11px;font-weight:700;color:#cbd5e1">USD 3.26M (64%)</span></div>
          <div style="display:flex;align-items:center;justify-content:space-between"><span style="display:flex;align-items:center;gap:6px;font-size:11px;color:#94a3b8"><span style="width:9px;height:9px;border-radius:50%;background:#6366f1;display:inline-block"></span>ARG 2026 Ppto</span><span style="font-size:11px;font-weight:700;color:#cbd5e1">USD 4.28M (84%)</span></div>
          <div style="display:flex;align-items:center;justify-content:space-between"><span style="display:flex;align-items:center;gap:6px;font-size:11px;color:#94a3b8"><span style="width:9px;height:9px;border-radius:50%;background:#f59e0b;display:inline-block"></span>🇲🇽 México 2026</span><span style="font-size:11px;font-weight:700;color:#cbd5e1">USD 400K (8%)</span></div>
          <div style="display:flex;align-items:center;justify-content:space-between"><span style="display:flex;align-items:center;gap:6px;font-size:11px;color:#94a3b8"><span style="width:9px;height:9px;border-radius:50%;background:#3b82f6;display:inline-block"></span>🇺🇸 EEUU 2026</span><span style="font-size:11px;font-weight:700;color:#cbd5e1">USD 400K (8%)</span></div>
        </div>
      </div>
    </div>

    <!-- Market Cards -->
    <div class="section-title" style="margin-top:4px">Detalle por Mercado — click para ver</div>
    <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:14px">
      <div class="country-card fade2" style="color:#10b981;border-color:rgba(16,185,129,0.3)" onclick="switchTab('arg2025')">
        <div style="font-size:22px;margin-bottom:8px">🇦🇷</div>
        <div style="font-size:13px;font-weight:700;color:#fff">Argentina 2025</div>
        <div style="font-size:10px;color:#64748b;margin-bottom:12px">Estado de Resultados Real</div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Ingresos</span><span style="font-size:11px;font-weight:700;color:#10b981">USD 3.26M</span></div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Gastos</span><span style="font-size:11px;font-weight:700;color:#f87171">USD 2.35M</span></div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Resultado</span><span style="font-size:11px;font-weight:700;color:#a5b4fc">USD 912K</span></div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Margen</span><span style="font-size:11px;font-weight:700;color:#fbbf24">28.0%</span></div>
        <div style="margin-top:10px;padding:5px 10px;border-radius:8px;background:rgba(16,185,129,.1);text-align:center;font-size:10px;color:#10b981;font-weight:600">✓ Datos Reales 12 meses →</div>
      </div>
      <div class="country-card fade3" style="color:#6366f1;border-color:rgba(99,102,241,0.3)" onclick="switchTab('arg2026')">
        <div style="font-size:22px;margin-bottom:8px">🇦🇷</div>
        <div style="font-size:13px;font-weight:700;color:#fff">Argentina 2026</div>
        <div style="font-size:10px;color:#64748b;margin-bottom:12px">Presupuesto · 1 mes real</div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Ppto Ingresos</span><span style="font-size:11px;font-weight:700;color:#10b981">USD 4.28M</span></div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Ppto Gastos</span><span style="font-size:11px;font-weight:700;color:#f87171">USD 2.89M</span></div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Ppto Resultado</span><span style="font-size:11px;font-weight:700;color:#a5b4fc">USD 1.39M</span></div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Margen Ppto</span><span style="font-size:11px;font-weight:700;color:#fbbf24">32.5%</span></div>
        <div style="margin-top:10px;padding:5px 10px;border-radius:8px;background:rgba(99,102,241,.1);text-align:center;font-size:10px;color:#a5b4fc;font-weight:600">📊 Ver detalle →</div>
      </div>
      <div class="country-card fade4" style="color:#f59e0b;border-color:rgba(245,158,11,0.3)" onclick="switchTab('mx2026')">
        <div style="font-size:22px;margin-bottom:8px">🇲🇽</div>
        <div style="font-size:13px;font-weight:700;color:#fff">México 2026</div>
        <div style="font-size:10px;color:#64748b;margin-bottom:12px">Nuevo mercado · Expansión</div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Ppto Ingresos</span><span style="font-size:11px;font-weight:700;color:#10b981">USD 400K</span></div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Ppto Gastos</span><span style="font-size:11px;font-weight:700;color:#f87171">USD 471K</span></div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Ppto Resultado</span><span style="font-size:11px;font-weight:700;color:#f87171">-USD 71K</span></div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Estado</span><span style="font-size:11px;font-weight:700;color:#fbbf24">Inversión inicial</span></div>
        <div style="margin-top:10px;padding:5px 10px;border-radius:8px;background:rgba(245,158,11,.1);text-align:center;font-size:10px;color:#fbbf24;font-weight:600">🚀 Ver plan →</div>
      </div>
      <div class="country-card fade5" style="color:#3b82f6;border-color:rgba(59,130,246,0.3)" onclick="switchTab('eeuu2026')">
        <div style="font-size:22px;margin-bottom:8px">🇺🇸</div>
        <div style="font-size:13px;font-weight:700;color:#fff">EEUU 2026</div>
        <div style="font-size:10px;color:#64748b;margin-bottom:12px">Nuevo mercado · Expansión</div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Ppto Ingresos</span><span style="font-size:11px;font-weight:700;color:#10b981">USD 400K</span></div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Ppto Gastos</span><span style="font-size:11px;font-weight:700;color:#f87171">USD 163K</span></div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Ppto Resultado</span><span style="font-size:11px;font-weight:700;color:#10b981">USD 226K</span></div>
        <div class="stat-row"><span style="font-size:11px;color:#94a3b8">Margen Ppto</span><span style="font-size:11px;font-weight:700;color:#fbbf24">56.4%</span></div>
        <div style="margin-top:10px;padding:5px 10px;border-radius:8px;background:rgba(59,130,246,.1);text-align:center;font-size:10px;color:#60a5fa;font-weight:600">📈 Ver plan →</div>
      </div>
    </div>
  </div>
</div>

<!-- ── COUNTRY TABS ────────────────────────────── -->
""" + """
<div id="tab-arg2025" class="tab-panel">__COUNTRY_TAB_arg2025__</div>
<div id="tab-arg2026" class="tab-panel">__COUNTRY_TAB_arg2026__</div>
<div id="tab-mx2026" class="tab-panel">__COUNTRY_TAB_mx2026__</div>
<div id="tab-eeuu2026" class="tab-panel">__COUNTRY_TAB_eeuu2026__</div>

</main>

<footer class="glass" style="border-top:1px solid rgba(255,255,255,0.05);padding:12px 24px;margin-top:0">
  <div style="max-width:1600px;margin:0 auto;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;font-size:11px;color:#334155">
    <div style="display:flex;align-items:center;gap:6px">
      <span style="width:6px;height:6px;border-radius:50%;background:#10b981;display:inline-block"></span>
      <span>ASES Consulting SA · Datos al <strong style="color:#64748b">Febrero 2026</strong></span>
    </div>
    <div style="display:flex;gap:16px;flex-wrap:wrap">
      <span>Fuente: <strong style="color:#64748b">EERR.xlsx</strong></span>
      <span>TC ARG 2026 Ppto: <strong style="color:#64748b">1.580 ARS/USD prom.</strong></span>
      <span>TC MX / EEUU: <strong style="color:#64748b">17.2 MXN/USD</strong></span>
    </div>
  </div>
</footer>

<script>
const MONTHS=['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic'];
""" + f"const DATA={data_json};\n" + r"""
const COLORS={arg2025:'#10b981',arg2026:'#6366f1',mx2026:'#f59e0b',eeuu2026:'#3b82f6'};
let charts={};

Chart.defaults.color='#94a3b8';
Chart.defaults.borderColor='rgba(255,255,255,0.06)';
Chart.defaults.font.family='Inter';
Chart.defaults.font.size=11;

function fmtUSD(v){
  const a=Math.abs(v);
  if(a>=1e6) return (v<0?'-':'')+'USD '+(a/1e6).toFixed(2)+'M';
  if(a>=1e3) return (v<0?'-':'')+'USD '+(a/1e3).toFixed(0)+'K';
  return (v<0?'-':'')+'USD '+Math.abs(v).toLocaleString('es-AR',{maximumFractionDigits:0});
}

function tooltip(label,val){return{label:label+': '+fmtUSD(val)};}

const tOpts={backgroundColor:'rgba(15,23,42,.95)',borderColor:'rgba(255,255,255,.1)',borderWidth:1,padding:12,cornerRadius:10,callbacks:{label:c=>c.dataset.label+': '+fmtUSD(c.parsed.y)}};

/* ── GLOBAL CHARTS ── */
function buildGlobal(){
  // Bar
  const gbc=document.getElementById('g-bar')?.getContext('2d');
  if(gbc&&!charts['g-bar']){
    charts['g-bar']=new Chart(gbc,{type:'bar',data:{
      labels:['ARG 2025\n(Real)','ARG 2026\n(Ppto)','MX 2026\n(Ppto)','EEUU 2026\n(Ppto)'],
      datasets:[
        {label:'Ingresos',data:[3260131,4275579,400000,400000],backgroundColor:['rgba(16,185,129,.75)','rgba(99,102,241,.75)','rgba(245,158,11,.75)','rgba(59,130,246,.75)'],borderRadius:8,borderSkipped:false},
        {label:'Gastos',data:[2348210,2886677,471183,162691],backgroundColor:['rgba(16,185,129,.3)','rgba(99,102,241,.3)','rgba(245,158,11,.3)','rgba(59,130,246,.3)'],borderRadius:8,borderSkipped:false},
      ]
    },options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'top',labels:{boxWidth:10,padding:14}},tooltip:tOpts},scales:{x:{grid:{display:false},ticks:{color:'#64748b'}},y:{grid:{color:'rgba(255,255,255,.04)'},ticks:{color:'#64748b',callback:v=>fmtUSD(v)},border:{dash:[4,4]}}},animation:{duration:700}}});
  }
  // Donut
  const gdc=document.getElementById('g-donut')?.getContext('2d');
  if(gdc&&!charts['g-donut']){
    charts['g-donut']=new Chart(gdc,{type:'doughnut',data:{
      labels:['ARG 2025 Real','ARG 2026 Ppto','México 2026','EEUU 2026'],
      datasets:[{data:[3260131,4275579,400000,400000],backgroundColor:['#10b981cc','#6366f1cc','#f59e0bcc','#3b82f6cc'],borderColor:['#10b981','#6366f1','#f59e0b','#3b82f6'],borderWidth:2,hoverOffset:8}]
    },options:{responsive:true,maintainAspectRatio:false,cutout:'70%',plugins:{legend:{display:false},tooltip:{...tOpts,callbacks:{label:c=>c.label+': '+fmtUSD(c.parsed)}}},animation:{duration:700}}});
  }
}

/* ── COUNTRY CHARTS ── */
function buildCountry(id){
  const d=DATA[id];
  if(!d) return;
  const color=COLORS[id];
  const src = id==='arg2026' ? 'ppto' : 'real'; // for ARG2026 default to ppto

  // Bar
  const bc=document.getElementById(id+'-bar')?.getContext('2d');
  if(bc&&!charts[id+'-bar']){
    const ingR=d.ingresos.real, ingP=d.ingresos.ppto;
    const gasR=d.gastos.real, gasP=d.gastos.ppto;
    const showReal=ingR.some(x=>x!==0);
    const dsets=[];
    if(showReal){
      dsets.push({label:'Ingresos Real',data:ingR,backgroundColor:'rgba(16,185,129,.75)',borderRadius:5,borderSkipped:false});
      dsets.push({label:'Gastos Real',data:gasR,backgroundColor:'rgba(239,68,68,.65)',borderRadius:5,borderSkipped:false});
    }
    dsets.push({label:'Ingresos Ppto',data:ingP,backgroundColor:showReal?'rgba(16,185,129,.2)':color+'cc',borderRadius:5,borderSkipped:false,borderColor:'rgba(16,185,129,.5)',borderWidth:showReal?1:0});
    dsets.push({label:'Gastos Ppto',data:gasP,backgroundColor:showReal?'rgba(239,68,68,.15)':'rgba(239,68,68,.55)',borderRadius:5,borderSkipped:false,borderColor:'rgba(239,68,68,.4)',borderWidth:showReal?1:0});
    charts[id+'-bar']=new Chart(bc,{type:'bar',data:{labels:MONTHS,datasets:dsets},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'top',labels:{boxWidth:9,padding:12,font:{size:10}}},tooltip:tOpts},scales:{x:{grid:{display:false},ticks:{color:'#64748b',font:{size:10}}},y:{grid:{color:'rgba(255,255,255,.04)'},ticks:{color:'#64748b',callback:v=>fmtUSD(v)},border:{dash:[4,4]}}},animation:{duration:600}}});
  }

  // Line
  const lc=document.getElementById(id+'-line')?.getContext('2d');
  if(lc&&!charts[id+'-line']){
    const resR=d.resultado.real, resP=d.resultado.ppto;
    const showReal=resR.some(x=>x!==0);
    const dsets2=[];
    if(showReal){
      dsets2.push({label:'Resultado Real',data:resR,borderColor:'#818cf8',borderWidth:2.5,pointBackgroundColor:resR.map(x=>x>=0?'#10b981':'#ef4444'),pointRadius:5,fill:true,backgroundColor:ctx=>{const g=ctx.chart.ctx.createLinearGradient(0,0,0,240);g.addColorStop(0,'rgba(129,140,248,.2)');g.addColorStop(1,'rgba(129,140,248,0)');return g;},tension:.4});
    }
    dsets2.push({label:'Resultado Ppto',data:resP,borderColor:color,borderWidth:showReal?1.5:2.5,borderDash:showReal?[5,4]:[],pointBackgroundColor:resP.map(x=>x>=0?color:'#ef4444'),pointRadius:showReal?3:5,fill:!showReal,backgroundColor:ctx=>{if(showReal)return 'transparent';const g=ctx.chart.ctx.createLinearGradient(0,0,0,240);g.addColorStop(0,color+'33');g.addColorStop(1,color+'00');return g;},tension:.4});
    charts[id+'-line']=new Chart(lc,{type:'line',data:{labels:MONTHS,datasets:dsets2},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'top',labels:{boxWidth:9,padding:12,font:{size:10}}},tooltip:tOpts},scales:{x:{grid:{display:false},ticks:{color:'#64748b',font:{size:10}}},y:{grid:{color:'rgba(255,255,255,.04)'},ticks:{color:'#64748b',callback:v=>fmtUSD(v)},border:{dash:[4,4]}}},animation:{duration:600}}});
  }

  // Donut
  const dc=document.getElementById(id+'-donut')?.getContext('2d');
  if(dc&&!charts[id+'-donut']){
    const areas=d.areas;
    const vals=areas.ppto;
    const aColors=['#6366f1cc','#10b981cc','#f59e0bcc','#3b82f6cc','#ec4899cc'];
    const aBorder=['#6366f1','#10b981','#f59e0b','#3b82f6','#ec4899'];
    charts[id+'-donut']=new Chart(dc,{type:'doughnut',data:{labels:areas.labels,datasets:[{data:vals,backgroundColor:aColors,borderColor:aBorder,borderWidth:1.5,hoverOffset:6}]},options:{responsive:true,maintainAspectRatio:false,cutout:'65%',plugins:{legend:{display:false},tooltip:{...tOpts,callbacks:{label:c=>c.label+': '+fmtUSD(c.parsed)}}},animation:{duration:600}}});

    // legend
    const leg=document.getElementById(id+'-donut-leg');
    if(leg){
      const total=vals.reduce((a,b)=>a+b,0);
      leg.innerHTML=areas.labels.map((l,i)=>`<div style="display:flex;align-items:center;justify-content:space-between;padding:3px 0"><span style="display:flex;align-items:center;gap:6px;font-size:11px;color:#94a3b8"><span style="width:8px;height:8px;border-radius:50%;background:${aBorder[i]};display:inline-block"></span>${l}</span><span style="font-size:11px;font-weight:700;color:#cbd5e1">${((vals[i]/total)*100).toFixed(1)}%</span></div>`).join('');
    }
  }
}

/* ── TABS ── */
function switchTab(id){
  document.querySelectorAll('.tab-panel').forEach(p=>p.classList.remove('active'));
  document.querySelectorAll('.tab-btn').forEach(b=>{b.classList.remove('active');b.style.background='';b.style.borderColor='';b.style.color='';});
  document.getElementById('tab-'+id)?.classList.add('active');
  const btn=document.querySelector(`[data-tab="${id}"]`);
  if(btn){btn.classList.add('active');if(id==='global'){btn.style.background='linear-gradient(135deg,#6366f1,#8b5cf6)';btn.style.borderColor='transparent';btn.style.color='#fff';}else{const c=DATA[id]?.color||'#6366f1';btn.style.background=c+'22';btn.style.borderColor=c+'88';btn.style.color=c;}}
  setTimeout(()=>{
    if(id==='global') buildGlobal();
    else buildCountry(id);
  },50);
}

function buildKPI(id){
  const d=DATA[id];if(!d)return;
  const t=d.totals;
  const hasReal=t.ing_real>0;
  const ing=hasReal?t.ing_real:t.ing_ppto;
  const gas=hasReal?t.gas_real:t.gas_ppto;
  const res=hasReal?t.res_real:t.res_ppto;
  const margin=ing>0?((res/ing)*100).toFixed(1):0;
  const el=(sel)=>document.getElementById(id+sel);
  if(el('-ing')) el('-ing').textContent=fmtUSD(ing);
  if(el('-gas')) el('-gas').textContent=fmtUSD(gas);
  if(el('-res')) el('-res').textContent=fmtUSD(res);
  if(el('-mar')) el('-mar').textContent=margin+'%';
  if(el('-res')){ el('-res').style.color=res>=0?'#fff':'#f87171'; }
}

window.addEventListener('DOMContentLoaded',()=>{
  buildGlobal();
  ['arg2025','arg2026','mx2026','eeuu2026'].forEach(buildKPI);
});
</script>
</body></html>
"""

def country_tab(key):
    d = data[key]
    color = d['color']
    label = d['label']
    subtitle = d['subtitle']
    t = d['totals']
    has_real = t['ing_real'] > 0
    src_label = 'Real' if has_real else 'Ppto'
    ing = t['ing_real'] if has_real else t['ing_ppto']
    gas = t['gas_real'] if has_real else t['gas_ppto']
    res = t['res_real'] if has_real else t['res_ppto']
    margin = round((res/ing*100),1) if ing else 0

    # determine vs label
    if key == 'arg2026':
        vs = f"Real Ene: {fmtUSD(t['ing_real'])} · Ppto anual: {fmtUSD(t['ing_ppto'])}"
        vs_g = f"Real Ene: {fmtUSD(t['gas_real'])} · Ppto anual: {fmtUSD(t['gas_ppto'])}"
        vs_r = f"Real Ene: {fmtUSD(t['res_real'])} · Ppto anual: {fmtUSD(t['res_ppto'])}"
    elif not has_real:
        vs = "Sin datos reales aún"
        vs_g = "Sin datos reales aún"
        vs_r = "Sin datos reales aún"
    else:
        vs = f"Ppto: {fmtUSD(t['ing_ppto'])}"
        vs_g = f"Ppto: {fmtUSD(t['gas_ppto'])}"
        vs_r = f"Ppto: {fmtUSD(t['res_ppto'])}"

    res_badge_class = 'badge-g' if res >= 0 else 'badge-r'
    res_label = '▲ Positivo' if res >= 0 else '▼ Negativo / Inversión'
    mar_class = 'badge-g' if margin > 20 else ('badge-a' if margin > 0 else 'badge-r')
    mar_label = '► Saludable' if margin > 20 else ('► Positivo' if margin > 0 else '► Inversión')
    type_label = 'Real YTD' if has_real else 'Ppto Anual'

    return f"""
  <div class="section-title">{label} · {subtitle}</div>
  <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:18px">
    <div class="card fade1">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:12px">
        <div class="kpi-icon" style="background:rgba(16,185,129,.15);border:1px solid rgba(16,185,129,.3)">
          <svg width="15" height="15" fill="none" stroke="#10b981" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6"/></svg>
        </div>
        <span class="badge badge-g">{type_label}</span>
      </div>
      <div style="font-size:11px;color:#64748b;margin-bottom:3px">Ingresos</div>
      <div style="font-size:22px;font-weight:800;color:#fff" id="{key}-ing">{fmtUSD(ing)}</div>
      <div style="font-size:10px;color:#475569;margin-top:4px">{vs}</div>
    </div>
    <div class="card fade2">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:12px">
        <div class="kpi-icon" style="background:rgba(239,68,68,.15);border:1px solid rgba(239,68,68,.3)">
          <svg width="15" height="15" fill="none" stroke="#ef4444" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M13 17h8m0 0V9m0 8l-8-8-4 4-6-6"/></svg>
        </div>
        <span class="badge badge-r">Ordin.</span>
      </div>
      <div style="font-size:11px;color:#64748b;margin-bottom:3px">Gastos</div>
      <div style="font-size:22px;font-weight:800;color:#fff" id="{key}-gas">{fmtUSD(gas)}</div>
      <div style="font-size:10px;color:#475569;margin-top:4px">{vs_g}</div>
    </div>
    <div class="card fade3">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:12px">
        <div class="kpi-icon" style="background:rgba(99,102,241,.15);border:1px solid rgba(99,102,241,.3)">
          <svg width="15" height="15" fill="none" stroke="#818cf8" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z"/></svg>
        </div>
        <span class="badge {res_badge_class}">{res_label}</span>
      </div>
      <div style="font-size:11px;color:#64748b;margin-bottom:3px">Resultado Neto</div>
      <div style="font-size:22px;font-weight:800;color:{'#fff' if res>=0 else '#f87171'}" id="{key}-res">{fmtUSD(res)}</div>
      <div style="font-size:10px;color:#475569;margin-top:4px">{vs_r}</div>
    </div>
    <div class="card fade4">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:12px">
        <div class="kpi-icon" style="background:rgba(245,158,11,.15);border:1px solid rgba(245,158,11,.3)">
          <svg width="15" height="15" fill="none" stroke="#f59e0b" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M11 3.055A9.001 9.001 0 1020.945 13H11V3.055z"/></svg>
        </div>
        <span class="badge {mar_class}">{mar_label}</span>
      </div>
      <div style="font-size:11px;color:#64748b;margin-bottom:3px">Margen Operativo</div>
      <div style="font-size:22px;font-weight:800;color:#fff" id="{key}-mar">{margin}%</div>
      <div style="font-size:10px;color:#475569;margin-top:4px">Resultado / Ingresos</div>
    </div>
  </div>

  <div style="display:grid;grid-template-columns:2fr 1fr;gap:16px;margin-bottom:16px">
    <div class="chart-card fade2">
      <div style="font-size:13px;font-weight:700;color:#fff;margin-bottom:3px">Ingresos vs Gastos Mensuales</div>
      <div style="font-size:11px;color:#475569;margin-bottom:14px">Comparativa mensual en USD</div>
      <div style="position:relative;height:260px"><canvas id="{key}-bar"></canvas></div>
    </div>
    <div class="chart-card fade3">
      <div style="font-size:13px;font-weight:700;color:#fff;margin-bottom:3px">Composición de Gastos</div>
      <div style="font-size:11px;color:#475569;margin-bottom:10px">Distribución por área</div>
      <div style="position:relative;height:180px"><canvas id="{key}-donut"></canvas></div>
      <div id="{key}-donut-leg" style="margin-top:12px"></div>
    </div>
  </div>

  <div class="chart-card fade4">
    <div style="font-size:13px;font-weight:700;color:#fff;margin-bottom:3px">Evolución del Resultado Mensual</div>
    <div style="font-size:11px;color:#475569;margin-bottom:14px">↑ Positivo · ↓ Negativo / Inversión</div>
    <div style="position:relative;height:220px"><canvas id="{key}-line"></canvas></div>
  </div>
"""

def fmtUSD(v):
    a = abs(v)
    prefix = '-' if v < 0 else ''
    if a >= 1e6: return f"{prefix}USD {a/1e6:.2f}M"
    if a >= 1e3: return f"{prefix}USD {a/1e3:.0f}K"
    return f"{prefix}USD {a:,.0f}"

for key in ['arg2025','arg2026','mx2026','eeuu2026']:
    html = html.replace(f'__COUNTRY_TAB_{key}__', country_tab(key))

with open(OUT, 'w', encoding='utf-8') as f:
    f.write(html)

print(f"Dashboard written to: {OUT}")
print(f"File size: {os.path.getsize(OUT):,} bytes")
