"""
Adds to dashboard/index.html:
  1. Month-range dropdowns (Desde / Hasta) + Year toggle
  2. SheetJS "Cargar Excel" button to reload data live from .xlsx
"""
import re, os

DASH = r'E:\Mi unidad\ANTIGRAVITY-NOTEBOOKLM\dashboard\index.html'

# ── INJECT SheetJS CDN before </head> ─────────────────────────────────────
SHEETJS = '<script src="https://cdn.sheetjs.com/xlsx-0.20.1/package/dist/xlsx.full.min.js"></script>\n</head>'

# ── FILTER BAR HTML (injected right after <main ...>) ─────────────────────
FILTER_BAR = """
<!-- ── FILTER BAR ─────────────────────────────────────────────────────── -->
<div id="filter-bar" class="glass" style="border-radius:14px;padding:11px 18px;margin-bottom:18px;display:flex;align-items:center;gap:14px;flex-wrap:wrap">
  <span style="font-size:11px;font-weight:700;color:#475569;text-transform:uppercase;letter-spacing:.06em;white-space:nowrap">Filtros</span>

  <!-- Year toggle -->
  <div style="display:flex;align-items:center;gap:6px">
    <span style="font-size:11px;color:#64748b">Año:</span>
    <div style="display:flex;gap:2px;background:rgba(255,255,255,0.04);border:1px solid rgba(255,255,255,0.08);border-radius:8px;padding:3px">
      <button id="yr-2025" onclick="setYear(2025)" class="yr-btn active" style="font-size:11px;font-weight:600;padding:4px 12px;border-radius:6px;border:none;cursor:pointer;transition:all .2s;background:rgba(99,102,241,.25);color:#a5b4fc">2025</button>
      <button id="yr-2026" onclick="setYear(2026)" class="yr-btn" style="font-size:11px;font-weight:600;padding:4px 12px;border-radius:6px;border:none;cursor:pointer;transition:all .2s;background:transparent;color:#475569">2026</button>
      <button id="yr-all" onclick="setYear(0)" class="yr-btn" style="font-size:11px;font-weight:600;padding:4px 12px;border-radius:6px;border:none;cursor:pointer;transition:all .2s;background:transparent;color:#475569">Todos</button>
    </div>
  </div>

  <!-- Month range -->
  <div style="display:flex;align-items:center;gap:6px">
    <span style="font-size:11px;color:#64748b">Período:</span>
    <select id="sel-from" onchange="applyMonthFilter()" style="font-size:11px;padding:4px 8px;border-radius:7px;background:#0f1926;border:1px solid rgba(255,255,255,.12);color:#94a3b8;cursor:pointer">
      <option value="0">Enero</option><option value="1">Febrero</option><option value="2">Marzo</option>
      <option value="3">Abril</option><option value="4">Mayo</option><option value="5">Junio</option>
      <option value="6">Julio</option><option value="7">Agosto</option><option value="8">Septiembre</option>
      <option value="9">Octubre</option><option value="10">Noviembre</option><option value="11">Diciembre</option>
    </select>
    <span style="font-size:11px;color:#334155">→</span>
    <select id="sel-to" onchange="applyMonthFilter()" style="font-size:11px;padding:4px 8px;border-radius:7px;background:#0f1926;border:1px solid rgba(255,255,255,.12);color:#94a3b8;cursor:pointer">
      <option value="0">Enero</option><option value="1">Febrero</option><option value="2">Marzo</option>
      <option value="3">Abril</option><option value="4">Mayo</option><option value="5">Junio</option>
      <option value="6">Julio</option><option value="7">Agosto</option><option value="8">Septiembre</option>
      <option value="9">Octubre</option><option value="10">Noviembre</option><option value="11" selected>Diciembre</option>
    </select>
  </div>

  <!-- Quick selectors -->
  <div style="display:flex;gap:5px">
    <button onclick="setRange(0,11)" style="font-size:10px;padding:3px 9px;border-radius:6px;background:rgba(99,102,241,.15);color:#a5b4fc;border:1px solid rgba(99,102,241,.3);cursor:pointer">Año completo</button>
    <button onclick="setRange(0,2)"  style="font-size:10px;padding:3px 9px;border-radius:6px;background:rgba(255,255,255,.04);color:#64748b;border:1px solid rgba(255,255,255,.1);cursor:pointer">Q1</button>
    <button onclick="setRange(3,5)"  style="font-size:10px;padding:3px 9px;border-radius:6px;background:rgba(255,255,255,.04);color:#64748b;border:1px solid rgba(255,255,255,.1);cursor:pointer">Q2</button>
    <button onclick="setRange(6,8)"  style="font-size:10px;padding:3px 9px;border-radius:6px;background:rgba(255,255,255,.04);color:#64748b;border:1px solid rgba(255,255,255,.1);cursor:pointer">Q3</button>
    <button onclick="setRange(9,11)" style="font-size:10px;padding:3px 9px;border-radius:6px;background:rgba(255,255,255,.04);color:#64748b;border:1px solid rgba(255,255,255,.1);cursor:pointer">Q4</button>
  </div>

  <!-- Excel Loader -->
  <div style="margin-left:auto;display:flex;align-items:center;gap:8px">
    <input type="file" id="excel-input" accept=".xlsx,.xls" style="display:none" onchange="loadExcel(this)"/>
    <button onclick="document.getElementById('excel-input').click()" id="btn-load-excel"
      style="font-size:11px;font-weight:700;padding:6px 14px;border-radius:8px;background:linear-gradient(135deg,#10b981,#059669);color:#fff;border:none;cursor:pointer;display:flex;align-items:center;gap:6px;transition:all .25s;box-shadow:0 4px 15px rgba(16,185,129,.3)"
      onmouseover="this.style.transform='translateY(-1px)';this.style.boxShadow='0 6px 20px rgba(16,185,129,.4)'"
      onmouseout="this.style.transform='';this.style.boxShadow='0 4px 15px rgba(16,185,129,.3)'">
      <svg width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-8l-4-4m0 0L8 8m4-4v12"/></svg>
      Cargar Excel
    </button>
    <div id="excel-status" style="font-size:10px;color:#475569"></div>
  </div>
</div>
<!-- ── END FILTER BAR ──────────────────────────────────────────────────── -->
"""

# ── FILTER + SHEETJS JAVASCRIPT ───────────────────────────────────────────
FILTER_JS = """
// ── FILTER STATE ─────────────────────────────────────────────────────────
let fState = { from: 0, to: 11, year: 2025 };

function getFilteredMonths() {
  const arr = [];
  for (let i = fState.from; i <= fState.to; i++) arr.push(i);
  return arr;
}

function setRange(f, t) {
  fState.from = f; fState.to = t;
  document.getElementById('sel-from').value = f;
  document.getElementById('sel-to').value = t;
  applyMonthFilter();
}

function applyMonthFilter() {
  fState.from = parseInt(document.getElementById('sel-from').value);
  fState.to   = parseInt(document.getElementById('sel-to').value);
  if (fState.from > fState.to) { fState.to = fState.from; document.getElementById('sel-to').value = fState.from; }
  refreshCurrentTab();
}

function setYear(yr) {
  fState.year = yr;
  document.querySelectorAll('.yr-btn').forEach(b => { b.style.background='transparent'; b.style.color='#475569'; });
  const map = { 2025:'yr-2025', 2026:'yr-2026', 0:'yr-all' };
  const el = document.getElementById(map[yr]);
  if (el) { el.style.background='rgba(99,102,241,.25)'; el.style.color='#a5b4fc'; }
  // Auto-switch to relevant tab
  if (yr === 2025) switchTab('arg2025');
  else if (yr === 2026) switchTab('arg2026');
  else switchTab('global');
}

function refreshCurrentTab() {
  const active = document.querySelector('.tab-panel.active');
  if (!active) return;
  const id = active.id.replace('tab-', '');
  const filteredMonths = getFilteredMonths();
  updateChartMonths(id, filteredMonths);
  updateKPIsFiltered(id, filteredMonths);
}

function updateChartMonths(id, months) {
  const labels = months.map(i => MONTHS[i]);
  // Bar chart
  const bc = charts[id + '-bar'];
  if (bc) {
    bc.data.labels = labels;
    const d = DATA[id];
    if (!d) return;
    bc.data.datasets.forEach(ds => {
      const key = ds.label.includes('Real') ? 'real' : 'ppto';
      const cat = ds.label.toLowerCase().includes('ingreso') ? 'ingresos' : 'gastos';
      ds.data = months.map(i => (d[cat][key][i] || 0));
    });
    bc.update('active');
  }
  // Line chart
  const lc = charts[id + '-line'];
  if (lc) {
    lc.data.labels = labels;
    const d = DATA[id];
    if (!d) return;
    lc.data.datasets.forEach(ds => {
      const key = ds.label.includes('Real') ? 'real' : 'ppto';
      ds.data = months.map(i => (d.resultado[key][i] || 0));
      if (key === 'real') ds.pointBackgroundColor = months.map(i => (d.resultado.real[i]||0) >= 0 ? '#10b981' : '#ef4444');
    });
    lc.update('active');
  }
}

function updateKPIsFiltered(id, months) {
  const d = DATA[id]; if (!d) return;
  const sum = (arr) => months.reduce((a, i) => a + (arr[i] || 0), 0);
  const hasReal = d.totals.ing_real > 0;
  const ing  = hasReal ? sum(d.ingresos.real) : sum(d.ingresos.ppto);
  const gas  = hasReal ? sum(d.gastos.real)   : sum(d.gastos.ppto);
  const res  = hasReal ? sum(d.resultado.real) : sum(d.resultado.ppto);
  const mar  = ing > 0 ? ((res / ing) * 100).toFixed(1) : 0;
  const el = (s) => document.getElementById(id + s);
  if (el('-ing')) el('-ing').textContent = fmtUSD(ing);
  if (el('-gas')) el('-gas').textContent = fmtUSD(gas);
  if (el('-res')) { el('-res').textContent = fmtUSD(res); el('-res').style.color = res >= 0 ? '#fff' : '#f87171'; }
  if (el('-mar')) el('-mar').textContent = mar + '%';
}

// ── SHEETJS EXCEL LOADER ──────────────────────────────────────────────────
function gcv(ws, r, c) {
  const cell = ws[XLSX.utils.encode_cell({ r, c })];
  if (!cell) return 0;
  return (typeof cell.v === 'number') ? cell.v : 0;
}

function extract2025(ws) {
  // Row indices (0-based): Ingresos=5, GastosOrdinarios=9, Resultado=60
  // Col pattern per month m: realUSD = 4+m*4, pptoUSD = 6+m*4  (12 months × 4 cols each)
  const rows = { ing: 5, gas: 9, res: 60 };
  const keys = ['ingresos','gastos','resultado'];
  const src  = [rows.ing, rows.gas, rows.res];
  const out  = { ingresos:{real:[],ppto:[]}, gastos:{real:[],ppto:[]}, resultado:{real:[],ppto:[]} };
  for (let m = 0; m < 12; m++) {
    src.forEach((r, ki) => {
      out[keys[ki]].real.push(Math.round(gcv(ws, r, 4 + m*4)));
      out[keys[ki]].ppto.push(Math.round(gcv(ws, r, 6 + m*4)));
    });
  }
  // Area rows (0-based): Impl=10, ID=17, Admin=24, Comercial=41, Imp=54
  const areaRows = [10, 17, 24, 41, 54];
  const areaReal = areaRows.map(r => Math.round(gcv(ws, r, 52))); // Total Real YTD USD = col 52
  const areaPpto = areaRows.map(r => Math.round(gcv(ws, r, 54))); // Total PPTO USD = col 54
  const totIngR = Math.round(gcv(ws, 5, 52));
  const totIngP = Math.round(gcv(ws, 5, 54));
  const totGasR = Math.round(gcv(ws, 9, 52));
  const totGasP = Math.round(gcv(ws, 9, 54));
  const totResR = Math.round(gcv(ws, 60, 52));
  const totResP = Math.round(gcv(ws, 60, 54));
  out.areas = { labels: DATA.arg2025.areas.labels, real: areaReal, ppto: areaPpto };
  out.totals = { ing_real: totIngR, ing_ppto: totIngP, gas_real: totGasR, gas_ppto: totGasP, res_real: totResR, res_ppto: totResP };
  return out;
}

function extractARG2026(ws) {
  // ARG 2026 has an extra spacer col at index 27 (between Jun and Jul)
  // Col mapping: Ene-Jun same as 2025 (4+m*4 / 6+m*4), Jul+ shifted by 1
  const colReal = [4,8,12,16,20,24,  29,33,37,41,45,49]; // real USD per month
  const colPpto = [6,10,14,18,22,26, 31,35,39,43,47,51]; // ppto USD per month
  const rows = { ing: 5, gas: 8, res: 60 };
  const keys = ['ingresos','gastos','resultado'];
  const src  = [rows.ing, rows.gas, rows.res];
  const out  = { ingresos:{real:[],ppto:[]}, gastos:{real:[],ppto:[]}, resultado:{real:[],ppto:[]} };
  for (let m = 0; m < 12; m++) {
    src.forEach((r, ki) => {
      out[keys[ki]].real.push(Math.round(gcv(ws, r, colReal[m])));
      out[keys[ki]].ppto.push(Math.round(gcv(ws, r, colPpto[m])));
    });
  }
  const areaRows = [9, 17, 24, 41, 54]; // 0-based rows for each area in ARG2026
  const areaPpto = areaRows.map(r => Math.round(gcv(ws, r, 55))); // Total PPTO USD = col 55
  const areaReal = areaRows.map(r => Math.round(gcv(ws, r, 53)));
  out.areas = { labels: DATA.arg2025.areas.labels, real: areaReal, ppto: areaPpto };
  const totIngP = Math.round(gcv(ws, 5, 55));
  const totGasP = Math.round(gcv(ws, 8, 55));
  const totResR = Math.round(gcv(ws, 60, 53));
  const totIngR = Math.round(gcv(ws, 5, 53));
  const totGasR = Math.round(gcv(ws, 8, 53));
  out.totals = { ing_real: totIngR, ing_ppto: totIngP, gas_real: totGasR, gas_ppto: totGasP, res_real: totResR, res_ppto: gcv(ws,60,55)||0 };
  return out;
}

function extractMX2026(ws) {
  // MX 2026: same 4-col per month structure, currency is MXN; USD values already in col+1/col+3
  // Rows (0-based): Ingresos=5, Gastos=7, Resultado=22
  const out = { ingresos:{real:[],ppto:[]}, gastos:{real:[],ppto:[]}, resultado:{real:[],ppto:[]} };
  const src = [{key:'ingresos',r:5},{key:'gastos',r:7},{key:'resultado',r:22}];
  for (let m = 0; m < 12; m++) {
    src.forEach(({key,r}) => {
      out[key].real.push(Math.round(gcv(ws, r, 4+m*4)));
      out[key].ppto.push(Math.round(gcv(ws, r, 6+m*4)));
    });
  }
  out.areas = DATA.mx2026.areas;
  const totIngP = Math.round(gcv(ws, 5, 52)); // Total PPTO col 52 USD
  const totGasP = Math.round(gcv(ws, 7, 52));
  out.totals = { ing_real:0, ing_ppto:totIngP, gas_real:0, gas_ppto:totGasP, res_real:0, res_ppto:totIngP-totGasP };
  return out;
}

function extractEEUU2026(ws) {
  // EEUU has 6-col per month (3 real + 3 ppto: ARS, USD, %var)
  // realUSD = 4+m*6, pptoUSD = 7+m*6
  const out = { ingresos:{real:[],ppto:[]}, gastos:{real:[],ppto:[]}, resultado:{real:[],ppto:[]} };
  const src = [{key:'ingresos',r:5},{key:'gastos',r:8},{key:'resultado',r:23}];
  for (let m = 0; m < 12; m++) {
    src.forEach(({key,r}) => {
      out[key].real.push(Math.round(gcv(ws, r, 4+m*6)));
      out[key].ppto.push(Math.round(gcv(ws, r, 7+m*6)));
    });
  }
  out.areas = DATA.eeuu2026.areas;
  const totIngP = Math.round(gcv(ws, 5, 79)); // col 3 + 12*6 = 75 + 4 = 79 for ppto USD
  const totGasP = Math.round(gcv(ws, 8, 79));
  out.totals = { ing_real:0, ing_ppto:totIngP||400000, gas_real:0, gas_ppto:totGasP||162691, res_real:0, res_ppto:(totIngP||400000)-(totGasP||162691) };
  return out;
}

function loadExcel(input) {
  const file = input.files[0];
  if (!file) return;
  const status = document.getElementById('excel-status');
  status.textContent = '⏳ Leyendo...';
  status.style.color = '#fbbf24';
  const reader = new FileReader();
  reader.onload = function(e) {
    try {
      const wb = XLSX.read(e.target.result, { type: 'array', cellErrors: true });
      let updated = 0;
      const sheetMap = {
        '2025':     { key: 'arg2025',  fn: extract2025   },
        'ARG 2026': { key: 'arg2026',  fn: extractARG2026 },
        'MX 2026':  { key: 'mx2026',   fn: extractMX2026  },
        'EEUU 2026':{ key: 'eeuu2026', fn: extractEEUU2026},
      };
      Object.entries(sheetMap).forEach(([sName, {key, fn}]) => {
        const ws = wb.Sheets[sName];
        if (!ws) return;
        try {
          const extracted = fn(ws);
          // Merge into DATA
          DATA[key].ingresos  = extracted.ingresos;
          DATA[key].gastos    = extracted.gastos;
          DATA[key].resultado = extracted.resultado;
          if (extracted.areas)  DATA[key].areas  = extracted.areas;
          if (extracted.totals) DATA[key].totals = extracted.totals;
          updated++;
        } catch(err) { console.warn('Error extracting '+sName, err); }
      });
      // Destroy all charts so they rebuild with new data
      Object.keys(charts).forEach(k => { if(charts[k]) { charts[k].destroy(); delete charts[k]; }});
      // Rebuild current tab
      const active = document.querySelector('.tab-panel.active');
      const tabId = active ? active.id.replace('tab-', '') : 'global';
      if (tabId === 'global') buildGlobal(); else buildCountry(tabId);
      ['arg2025','arg2026','mx2026','eeuu2026'].forEach(buildKPI);
      status.textContent = '✅ ' + updated + ' solapas actualizadas';
      status.style.color = '#10b981';
      setTimeout(() => { status.textContent = ''; }, 4000);
    } catch(err) {
      console.error(err);
      status.textContent = '❌ Error al leer el archivo';
      status.style.color = '#ef4444';
    }
  };
  reader.readAsArrayBuffer(file);
  input.value = ''; // reset so same file can be reloaded
}
"""

# ── PATCH THE HTML ─────────────────────────────────────────────────────────
with open(DASH, 'r', encoding='utf-8') as f:
    html = f.read()

# 1. Inject SheetJS CDN
html = html.replace('</head>', SHEETJS)

# 2. Inject filter bar after <main ...>
html = re.sub(r'(<main[^>]*>)', r'\1' + FILTER_BAR, html, count=1)

# 3. Inject filter JS before closing </script> of the existing script block
html = html.replace('window.addEventListener(\'DOMContentLoaded\',init);',
                    FILTER_JS + "\nwindow.addEventListener('DOMContentLoaded',init);")

with open(DASH, 'w', encoding='utf-8') as f:
    f.write(html)

print(f"Dashboard patched. New size: {os.path.getsize(DASH):,} bytes")
