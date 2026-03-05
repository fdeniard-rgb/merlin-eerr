import os

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, 'index.html')

html = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>Merlin Data Quality | EERR Dashboard</title>
<script src="https://cdn.tailwindcss.com"></script>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@400;600;700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet"/>
<style>
/* MERLIN BRANDING */
:root {
  --merlin-blue: #247AC9;
  --merlin-dark-blue: #1a3a6e;
  --merlin-header-blue: #3562A6;
  --merlin-coral: #FF9388;
  --merlin-cyan: #4DB2E3;
  --merlin-bg: #f8fafc;
  --merlin-card: #ffffff;
  --merlin-text-dark: #1e293b;
  --merlin-text-muted: #64748b;
  --merlin-border: #e2e8f0;
}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Inter',sans-serif;background:var(--merlin-bg);color:var(--merlin-text-dark);min-height:100vh}
h1,h2,h3,.font-montserrat{font-family:'Montserrat',sans-serif}
::-webkit-scrollbar{width:6px}::-webkit-scrollbar-track{background:var(--merlin-bg)}
::-webkit-scrollbar-thumb{background:#cbd5e1;border-radius:3px}
.header-bg{background:linear-gradient(135deg, var(--merlin-header-blue), var(--merlin-blue));box-shadow:0 4px 6px -1px rgba(0,0,0,0.1)}
.card{background:var(--merlin-card);border:1px solid var(--merlin-border);border-radius:12px;padding:20px;transition:all .3s;box-shadow:0 2px 10px rgba(0,0,0,0.02)}
.card:hover{transform:translateY(-2px);box-shadow:0 10px 20px rgba(36,122,201,0.08);border-color:#bae6fd}
.tab-btn{padding:8px 18px;border-radius:8px;font-size:13px;font-weight:600;font-family:'Montserrat';cursor:pointer;border:1px solid transparent;background:transparent;color:rgba(255,255,255,0.7);transition:all .2s;}
.tab-btn:hover{color:#fff;background:rgba(255,255,255,0.1)}
.tab-btn.active{color:var(--merlin-blue);background:#fff;box-shadow:0 2px 5px rgba(0,0,0,0.1)}
.btn-primary{background:var(--merlin-coral);color:#fff;font-family:'Montserrat';font-weight:700;padding:8px 16px;border-radius:6px;border:none;cursor:pointer;transition:all .2s;box-shadow:0 4px 10px rgba(255,147,136,0.3)}
.btn-primary:hover{transform:translateY(-1px);background:#ff8073;box-shadow:0 6px 15px rgba(255,147,136,0.4)}
.btn-secondary{background:rgba(36,122,201,0.1);color:var(--merlin-blue);font-weight:600;padding:6px 12px;border-radius:6px;border:1px solid rgba(36,122,201,0.2);cursor:pointer;transition:all .2s}
.btn-secondary:hover{background:rgba(36,122,201,0.2)}
.btn-secondary.active{background:var(--merlin-blue);color:#fff}
.country-card{border:1px solid var(--merlin-border);border-radius:12px;padding:16px;cursor:pointer;transition:all .25s;background:#fff;box-shadow:0 2px 5px rgba(0,0,0,0.02)}
.country-card:hover{border-color:var(--merlin-blue);box-shadow:0 8px 15px rgba(36,122,201,0.1);transform:translateY(-2px)}
.badge{padding:3px 10px;border-radius:20px;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:0.5px}
.badge-blue{background:rgba(36,122,201,.1);color:var(--merlin-blue);}
.badge-coral{background:rgba(255,147,136,.15);color:#ea580c;}
.badge-green{background:#dcfce7;color:#166534;}
.badge-red{background:#fee2e2;color:#991b1b;}
.section-title{font-family:'Montserrat';font-size:16px;font-weight:700;color:var(--merlin-dark-blue);margin-bottom:12px}
.tab-panel{display:none}.tab-panel.active{display:block}
.stat-row{display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid #f1f5f9}
.stat-row:last-child{border-bottom:none}
.kpi-title{font-size:12px;color:var(--merlin-text-muted);font-weight:600;text-transform:uppercase;letter-spacing:0.5px}
.kpi-value{font-family:'Montserrat';font-size:26px;font-weight:800;color:var(--merlin-dark-blue);margin:4px 0}
select{font-family:'Inter';font-size:12px;padding:6px;border-radius:6px;border:1px solid #cbd5e1;background:#fff;color:var(--merlin-text-dark);outline:none}
select:focus{border-color:var(--merlin-blue);box-shadow:0 0 0 2px rgba(36,122,201,0.2)}
</style>
</head>
<body>
<!-- ── HEADER ───────────────────────────────────────────────────────────── -->
<header class="header-bg sticky top-0 z-50 px-6 py-4">
  <div style="max-width:1600px;margin:0 auto;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap">
    <div style="display:flex;align-items:center;gap:16px">
      <!-- Merlin Logo approx -->
      <div style="font-family:'Montserrat';font-size:24px;font-weight:800;color:#fff;letter-spacing:-0.5px">
        merlin<span style="font-weight:400;font-size:16px;margin-left:6px;opacity:0.9">data quality</span>
      </div>
    </div>
    <div style="display:flex;gap:8px;flex-wrap:wrap" id="main-tabs">
      <button class="tab-btn active" data-tab="global" onclick="switchTab('global')">🌍 Global</button>
      <button class="tab-btn" data-tab="arg2025" onclick="switchTab('arg2025')">🇦🇷 ARG 2025</button>
      <button class="tab-btn" data-tab="arg2026" onclick="switchTab('arg2026')">🇦🇷 ARG 2026</button>
      <button class="tab-btn" data-tab="mx2026" onclick="switchTab('mx2026')">🇲🇽 MX 2026</button>
      <button class="tab-btn" data-tab="eeuu2026" onclick="switchTab('eeuu2026')">🇺🇸 EEUU 2026</button>
    </div>
    <div style="display:flex;align-items:center;gap:12px">
      <button class="btn-primary" onclick="refreshData()" id="btn-refresh">
        <span id="btn-refresh-text">Actualizar Datos</span>
      </button>
    </div>
  </div>
</header>

<main style="max-width:1600px;margin:20px auto;padding:0 20px 48px">

<!-- ── FILTER BAR ─────────────────────────────────────────────────────── -->
<div class="card" style="margin-bottom:24px;padding:12px 20px;display:flex;align-items:center;gap:20px;flex-wrap:wrap">
  <span style="font-family:'Montserrat';font-size:13px;font-weight:700;color:var(--merlin-blue)">FILTROS</span>
  
  <div style="display:flex;align-items:center;gap:8px">
    <span style="font-size:12px;font-weight:600;color:var(--merlin-text-muted)">Año:</span>
    <button id="yr-2025" onclick="setYear(2025)" class="btn-secondary active">2025</button>
    <button id="yr-2026" onclick="setYear(2026)" class="btn-secondary">2026</button>
    <button id="yr-all" onclick="setYear(0)" class="btn-secondary">Todos</button>
  </div>

  <div style="width:1px;height:24px;background:var(--merlin-border)"></div>

  <div style="display:flex;align-items:center;gap:8px">
    <span style="font-size:12px;font-weight:600;color:var(--merlin-text-muted)">Período:</span>
    <select id="sel-from" onchange="applyMonthFilter()">
      <option value="0">Enero</option><option value="1">Febrero</option><option value="2">Marzo</option>
      <option value="3">Abril</option><option value="4">Mayo</option><option value="5">Junio</option>
      <option value="6">Julio</option><option value="7">Agosto</option><option value="8">Septiembre</option>
      <option value="9">Octubre</option><option value="10">Noviembre</option><option value="11">Diciembre</option>
    </select>
    <span style="color:#cbd5e1;font-weight:bold">→</span>
    <select id="sel-to" onchange="applyMonthFilter()">
      <option value="0">Enero</option><option value="1">Febrero</option><option value="2">Marzo</option>
      <option value="3">Abril</option><option value="4">Mayo</option><option value="5">Junio</option>
      <option value="6">Julio</option><option value="7">Agosto</option><option value="8">Septiembre</option>
      <option value="9">Octubre</option><option value="10">Noviembre</option><option value="11" selected>Diciembre</option>
    </select>
  </div>

  <div style="display:flex;gap:6px">
    <button onclick="setRange(0,11)" class="btn-secondary" style="font-size:11px;padding:4px 8px">Año completo</button>
    <button onclick="setRange(0,2)"  class="btn-secondary" style="font-size:11px;padding:4px 8px">Q1</button>
    <button onclick="setRange(3,5)"  class="btn-secondary" style="font-size:11px;padding:4px 8px">Q2</button>
    <button onclick="setRange(6,8)"  class="btn-secondary" style="font-size:11px;padding:4px 8px">Q3</button>
    <button onclick="setRange(9,11)" class="btn-secondary" style="font-size:11px;padding:4px 8px">Q4</button>
  </div>
</div>

<!-- ── GLOBAL TAB ────────────────────────────── -->
<div id="tab-global" class="tab-panel active">
  <div class="section-title" style="font-size:20px;margin-bottom:20px">Resumen Ejecutivo Global</div>
  
  <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:20px;margin-bottom:24px">
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:flex-start">
        <div class="kpi-title">Ingresos Globales</div>
        <span class="badge badge-blue">USD</span>
      </div>
      <div class="kpi-value" id="global-ing">--</div>
    </div>
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:flex-start">
        <div class="kpi-title">Gastos Globales</div>
        <span class="badge badge-coral">Operativo</span>
      </div>
      <div class="kpi-value" id="global-gas" style="color:var(--merlin-coral)">--</div>
    </div>
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:flex-start">
        <div class="kpi-title">Resultado Neto Global</div>
        <div id="global-res-badge"></div>
      </div>
      <div class="kpi-value" id="global-res">--</div>
    </div>
    <div class="card">
      <div style="display:flex;justify-content:space-between;align-items:flex-start">
        <div class="kpi-title">Nuevos Mercados</div>
        <span class="badge badge-blue">Expansión</span>
      </div>
      <div class="kpi-value">🇲🇽 + 🇺🇸</div>
      <div style="font-size:12px;color:var(--merlin-text-muted);margin-top:4px">Target: USD 800K</div>
    </div>
  </div>

  <div style="display:grid;grid-template-columns:3fr 2fr;gap:20px;margin-bottom:24px">
    <div class="card">
      <div class="section-title">Ingresos vs Gastos por Mercado</div>
      <div style="position:relative;height:300px"><canvas id="g-bar"></canvas></div>
    </div>
    <div class="card">
      <div class="section-title">Composición de Ingresos</div>
      <div style="position:relative;height:220px"><canvas id="g-donut"></canvas></div>
      <div id="g-donut-leg" style="margin-top:16px;font-size:12px;color:var(--merlin-text-dark)"></div>
    </div>
  </div>
</div>

<!-- ── COUNTRY TABS ────────────────────────────── -->
<div id="tab-arg2025" class="tab-panel">__COUNTRY_TAB_arg2025__</div>
<div id="tab-arg2026" class="tab-panel">__COUNTRY_TAB_arg2026__</div>
<div id="tab-mx2026" class="tab-panel">__COUNTRY_TAB_mx2026__</div>
<div id="tab-eeuu2026" class="tab-panel">__COUNTRY_TAB_eeuu2026__</div>

</main>

<script>
const MONTHS=['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic'];
const COLORS = {
  merlinBlue: '#247AC9',
  merlinCoral: '#FF9388',
  merlinCyan: '#4DB2E3',
  merlinDark: '#1a3a6e',
  green: '#10b981',
  red: '#ef4444'
};
let DATA = {};
let charts = {};
let fState = { from: 0, to: 11, year: 2025 };

Chart.defaults.color = '#64748b';
Chart.defaults.font.family = 'Inter';
Chart.defaults.font.size = 12;

function fmtUSD(v){
  return (v<0?'-':'')+'USD '+Math.abs(v).toLocaleString('es-AR',{maximumFractionDigits:0});
}

const tOpts = {
  backgroundColor: 'rgba(255,255,255,0.95)',
  titleColor: '#1e293b',
  bodyColor: '#1e293b',
  borderColor: '#e2e8f0',
  borderWidth: 1,
  padding: 12,
  cornerRadius: 8,
  callbacks: {label:c=>c.dataset.label+': '+fmtUSD(c.parsed.y||c.parsed)}
};

/* ── DATA FETCHING ── */
async function loadData() {
  try {
    const res = await fetch('/data.json?t=' + Date.now());
    if(!res.ok) throw new Error('Network response was not ok');
    DATA = await res.json();
    initDashboard();
  } catch(e) {
    console.error("No se pudo cargar data.json", e);
    alert("Error cargando los datos. Asegúrate de ejecutar server.py");
  }
}

async function refreshData() {
  const btnText = document.getElementById('btn-refresh-text');
  btnText.textContent = "Actualizando...";
  try {
    const res = await fetch('/refresh', {method: 'POST'});
    if(res.ok) {
      await loadData();
      btnText.textContent = "Actualizado ✔";
      setTimeout(()=>btnText.textContent="Actualizar Datos", 2000);
    } else {
      throw new Error("Server returned " + res.status);
    }
  } catch(e) {
    console.error("Error al actualizar", e);
    btnText.textContent = "Error ✖";
    setTimeout(()=>btnText.textContent="Actualizar Datos", 2000);
  }
}

function initDashboard() {
  const active = document.querySelector('.tab-panel.active');
  const id = active ? active.id.replace('tab-', '') : 'global';
  switchTab(id); // Recalculates everything
}

/* ── CHARTS ── */
function destroyCharts(prefix) {
  if(charts[prefix+'-bar']) charts[prefix+'-bar'].destroy();
  if(charts[prefix+'-donut']) charts[prefix+'-donut'].destroy();
  if(charts[prefix+'-line']) charts[prefix+'-line'].destroy();
}

function buildGlobal() {
  destroyCharts('g');
  if(!DATA.arg2025) return;
  const sum = (arr) => arr.reduce((a,b)=>a+b,0);
  
  // Calculate Totals based on current filter state
  const mRange = getFilteredMonths();
  const getSum = (ds, isReal) => ds ? sum(mRange.map(i => ds[isReal?'real':'ppto'][i]||0)) : 0;
  
  const v = {
    arg25I: getSum(DATA.arg2025?.ingresos, true),
    arg25G: getSum(DATA.arg2025?.gastos, true),
    arg26I: getSum(DATA.arg2026?.ingresos, false), // use ppto
    arg26G: getSum(DATA.arg2026?.gastos, false),
    mx26I:  getSum(DATA.mx2026?.ingresos, false),
    mx26G:  getSum(DATA.mx2026?.gastos, false),
    us26I:  getSum(DATA.eeuu2026?.ingresos, false),
    us26G:  getSum(DATA.eeuu2026?.gastos, false)
  };

  // Update Global KPIs
  document.getElementById('global-ing').textContent = fmtUSD(v.arg25I + v.arg26I + v.mx26I + v.us26I);
  document.getElementById('global-gas').textContent = fmtUSD(v.arg25G + v.arg26G + v.mx26G + v.us26G);
  const net = (v.arg25I-v.arg25G) + (v.arg26I-v.arg26G) + (v.mx26I-v.mx26G) + (v.us26I-v.us26G);
  document.getElementById('global-res').textContent = fmtUSD(net);
  document.getElementById('global-res').style.color = net>=0 ? COLORS.merlinBlue : COLORS.merlinCoral;
  document.getElementById('global-res-badge').innerHTML = net>=0 
    ? `<span class="badge badge-green">Saludable</span>` 
    : `<span class="badge badge-red">Déficit</span>`;

  // Bar
  const ctxB = document.getElementById('g-bar').getContext('2d');
  charts['g-bar']=new Chart(ctxB,{type:'bar',data:{
    labels:['ARG 2025 (R)','ARG 2026 (P)','MX 2026 (P)','EEUU 2026 (P)'],
    datasets:[
      {label:'Ingresos',data:[v.arg25I, v.arg26I, v.mx26I, v.us26I],backgroundColor:COLORS.merlinBlue,borderRadius:6},
      {label:'Gastos',data:[v.arg25G, v.arg26G, v.mx26G, v.us26G],backgroundColor:COLORS.merlinCoral,borderRadius:6},
    ]
  },options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'top'},tooltip:tOpts},scales:{x:{grid:{display:false}},y:{grid:{color:'#f1f5f9'},border:{dash:[4,4]},ticks:{callback:v=>fmtUSD(v)}}}}});

  // Donut
  const ctxD = document.getElementById('g-donut').getContext('2d');
  const dData = [v.arg25I, v.arg26I, v.mx26I, v.us26I];
  charts['g-donut']=new Chart(ctxD,{type:'doughnut',data:{
    labels:['ARG 2025','ARG 2026','México','EEUU'],
    datasets:[{data:dData,backgroundColor:[COLORS.merlinDark, COLORS.merlinBlue, COLORS.merlinCyan, COLORS.merlinCoral],borderWidth:0,hoverOffset:5}]
  },options:{responsive:true,maintainAspectRatio:false,cutout:'70%',plugins:{legend:{display:false},tooltip:tOpts}}});

  const totI = sum(dData);
  document.getElementById('g-donut-leg').innerHTML = ['ARG 2025','ARG 2026','México','EEUU'].map((l,i)=>{
    const pct=totI?((dData[i]/totI)*100).toFixed(2):'0.00';
    const colors = [COLORS.merlinDark, COLORS.merlinBlue, COLORS.merlinCyan, COLORS.merlinCoral];
    return `<div style="display:flex;justify-content:space-between;margin-bottom:6px"><span style="display:flex;align-items:center;gap:6px"><span style="width:10px;height:10px;border-radius:50%;background:${colors[i]}"></span>${l}</span><b>${pct}%</b></div>`;
  }).join('');
}

function buildCountry(id) {
  destroyCharts(id);
  const d = DATA[id]; if(!d) return;
  const mRange = getFilteredMonths();
  const labels = mRange.map(i=>MONTHS[i]);

  const hasReal = d.totals.ing_real > 0;
  
  // KPI logic
  const sum = (arr) => mRange.reduce((a,i)=>a+(arr[i]||0),0);
  const ing = hasReal ? sum(d.ingresos.real) : sum(d.ingresos.ppto);
  const gas = hasReal ? sum(d.gastos.real) : sum(d.gastos.ppto);
  const res = hasReal ? sum(d.resultado.real) : sum(d.resultado.ppto);
  const mar = ing>0 ? ((res/ing)*100).toFixed(2) : '0.00';
  
  document.getElementById(id+'-ing').textContent = fmtUSD(ing);
  document.getElementById(id+'-gas').textContent = fmtUSD(gas);
  document.getElementById(id+'-res').textContent = fmtUSD(res);
  document.getElementById(id+'-res').style.color = res>=0 ? COLORS.merlinBlue : COLORS.merlinCoral;
  document.getElementById(id+'-mar').textContent = mar+'%';

  // Bar
  const ctxB = document.getElementById(id+'-bar')?.getContext('2d');
  if(ctxB) {
    const dsets = [];
    if(hasReal) {
      dsets.push({label:'Ingresos R',data:mRange.map(i=>d.ingresos.real[i]),backgroundColor:COLORS.merlinBlue,borderRadius:4});
      dsets.push({label:'Gastos R',data:mRange.map(i=>d.gastos.real[i]),backgroundColor:COLORS.merlinCoral,borderRadius:4});
    }
    dsets.push({label:'Ingresos P',data:mRange.map(i=>d.ingresos.ppto[i]),backgroundColor:hasReal?'rgba(36,122,201,0.2)':COLORS.merlinCyan,borderRadius:4});
    dsets.push({label:'Gastos P',data:mRange.map(i=>d.gastos.ppto[i]),backgroundColor:hasReal?'rgba(255,147,136,0.2)':'rgba(255,147,136,0.8)',borderRadius:4});
    
    charts[id+'-bar'] = new Chart(ctxB,{type:'bar',data:{labels,datasets:dsets},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'top'},tooltip:tOpts},scales:{x:{grid:{display:false}},y:{grid:{color:'#f1f5f9'},ticks:{callback:v=>fmtUSD(v)}}}}});
  }

  // Line
  const ctxL = document.getElementById(id+'-line')?.getContext('2d');
  if(ctxL) {
    const dsets2 = [];
    if(hasReal) {
      dsets2.push({label:'Res R',data:mRange.map(i=>d.resultado.real[i]),borderColor:COLORS.merlinBlue,borderWidth:3,pointBackgroundColor:COLORS.merlinBlue,tension:0.3});
    }
    dsets2.push({label:'Res P',data:mRange.map(i=>d.resultado.ppto[i]),borderColor:hasReal?COLORS.merlinCyan:COLORS.merlinBlue,borderDash:hasReal?[5,5]:[],borderWidth:2,pointBackgroundColor:hasReal?COLORS.merlinCyan:COLORS.merlinBlue,tension:0.3});
    charts[id+'-line'] = new Chart(ctxL,{type:'line',data:{labels,datasets:dsets2},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'top'},tooltip:tOpts},scales:{x:{grid:{display:false}},y:{grid:{color:'#f1f5f9'},ticks:{callback:v=>fmtUSD(v)}}}}});
  }

  // Donut
  const ctxD = document.getElementById(id+'-donut')?.getContext('2d');
  if(ctxD) {
    // Para simplificar, la dona de áreas muestra el total anual (o del rango) del Ppto
    const aColors = [COLORS.merlinDark, COLORS.merlinBlue, COLORS.merlinCyan, COLORS.merlinCoral, '#cbd5e1'];
    charts[id+'-donut'] = new Chart(ctxD,{type:'doughnut',data:{labels:d.areas.labels,datasets:[{data:d.areas.ppto,backgroundColor:aColors,borderWidth:0,hoverOffset:4}]},options:{responsive:true,maintainAspectRatio:false,cutout:'65%',plugins:{legend:{position:'right'},tooltip:tOpts}}});
  }
}

/* ── TAB & FILTERS LOGIC ── */
function switchTab(id){
  document.querySelectorAll('.tab-panel').forEach(p=>p.classList.remove('active'));
  document.querySelectorAll('.tab-btn').forEach(b=>b.classList.remove('active'));
  document.getElementById('tab-'+id)?.classList.add('active');
  const btn = document.querySelector(`[data-tab="${id}"]`);
  if(btn) btn.classList.add('active');
  
  if(id==='global') buildGlobal();
  else buildCountry(id);
}

function getFilteredMonths() {
  const arr = [];
  for(let i=fState.from; i<=fState.to; i++) arr.push(i);
  return arr;
}
function setRange(f, t) {
  fState.from=f; fState.to=t;
  document.getElementById('sel-from').value=f;
  document.getElementById('sel-to').value=t;
  applyMonthFilter();
}
function applyMonthFilter() {
  fState.from = parseInt(document.getElementById('sel-from').value);
  fState.to = parseInt(document.getElementById('sel-to').value);
  if(fState.from > fState.to) { fState.to=fState.from; document.getElementById('sel-to').value=fState.from; }
  initDashboard(); // Recalculate
}
function setYear(yr) {
  fState.year = yr;
  document.querySelectorAll('.btn-secondary.active').forEach(b=>b.classList.remove('active'));
  const map={2025:'yr-2025', 2026:'yr-2026', 0:'yr-all'};
  document.getElementById(map[yr])?.classList.add('active');
  if(yr===2025) switchTab('arg2025');
  else if(yr===2026) switchTab('arg2026');
  else switchTab('global');
}

window.addEventListener('DOMContentLoaded', loadData);
</script>
</body></html>
"""

def layout_country(key, title):
    return f"""
<div class="section-title" style="font-size:20px;margin-bottom:20px">{title}</div>
<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:20px;margin-bottom:24px">
  <div class="card">
    <div class="kpi-title">Ingresos</div>
    <div class="kpi-value" id="{key}-ing">--</div>
  </div>
  <div class="card">
    <div class="kpi-title">Gastos Operativos</div>
    <div class="kpi-value" id="{key}-gas" style="color:var(--merlin-coral)">--</div>
  </div>
  <div class="card">
    <div class="kpi-title">Resultado Neto</div>
    <div class="kpi-value" id="{key}-res">--</div>
  </div>
  <div class="card">
    <div class="kpi-title">Margen Operativo</div>
    <div class="kpi-value" id="{key}-mar">--</div>
  </div>
</div>

<div style="display:grid;grid-template-columns:2fr 1fr;gap:20px;margin-bottom:24px">
  <div class="card">
    <div class="section-title">Ingresos vs Gastos Mensuales</div>
    <div style="position:relative;height:260px"><canvas id="{key}-bar"></canvas></div>
  </div>
  <div class="card">
    <div class="section-title">Composición Gastos (Ppto)</div>
    <div style="position:relative;height:260px"><canvas id="{key}-donut"></canvas></div>
  </div>
</div>
<div class="card">
  <div class="section-title">Evolución del Resultado Mensual</div>
  <div style="position:relative;height:220px"><canvas id="{key}-line"></canvas></div>
</div>
"""

for k, title in [
    ('arg2025', '🇦🇷 Argentina 2025 Real'),
    ('arg2026', '🇦🇷 Argentina 2026 Presupuesto'),
    ('mx2026',  '🇲🇽 México 2026 Expansión'),
    ('eeuu2026','🇺🇸 EEUU 2026 Expansión')
]:
    html = html.replace(f'__COUNTRY_TAB_{k}__', layout_country(k, title))

with open(OUT, 'w', encoding='utf-8') as f:
    f.write(html)

print("Dashboard with Merlin branding generated.")
