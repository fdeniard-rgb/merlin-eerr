import re

with open('index.html', 'r', encoding='utf-8') as f:
    html = f.read()

# Add "Ver Dashboard 2025" link next to Actualizar Datos
html = html.replace('<button class="btn-primary" onclick="refreshData()" id="btn-refresh">', '<a href="index.html" class="btn-secondary" style="text-decoration:none; margin-right:8px;">Ver Dashboard 2025</a>\n      <button class="btn-primary" onclick="refreshData()" id="btn-refresh">')

# Modify tabs
html = html.replace('<button class="tab-btn active" data-tab="global" onclick="switchTab(\'global\')">🌍 Global</button>', '<button class="tab-btn" data-tab="global" onclick="switchTab(\'global\')" style="display:none">🌍 Global</button>')
html = html.replace('<button class="tab-btn" data-tab="arg2025" onclick="switchTab(\'arg2025\')">🇦🇷 ARG 2025</button>', '<button class="tab-btn" data-tab="arg2025" onclick="switchTab(\'arg2025\')" style="display:none">🇦🇷 ARG 2025</button>')
html = html.replace('<!-- <button class="tab-btn" data-tab="arg2026"', '<button class="tab-btn active" data-tab="arg2026"')
html = html.replace('onclick="switchTab(\'eeuu2026\')">🇺🇸 EEUU 2026</button> -->', 'onclick="switchTab(\'eeuu2026\')">🇺🇸 EEUU 2026</button>')

html = html.replace('<div id="tab-global" class="tab-panel active">', '<div id="tab-global" class="tab-panel">')
html = html.replace('<div id="tab-arg2026" class="tab-panel">', '<div id="tab-arg2026" class="tab-panel active">')

# Modify year buttons
html = html.replace('<button id="yr-2025" onclick="setYear(2025)" class="btn-secondary active">2025</button>', '<button id="yr-2025" onclick="setYear(2025)" class="btn-secondary" style="display:none">2025</button>')
html = html.replace('<!-- <button id="yr-2026" onclick="setYear(2026)" class="btn-secondary">2026</button>', '<button id="yr-2026" onclick="setYear(2026)" class="btn-secondary active">2026</button>')
html = html.replace('<button id="yr-all" onclick="setYear(0)" class="btn-secondary">Todos</button> -->', '<button id="yr-all" onclick="setYear(0)" class="btn-secondary">Todos</button>')

# Restore javascript calculations
import textwrap

v_replacement = """  const v = {
    arg25I: getSum(DATA.arg2025?.ingresos, true),
    arg25G: getSum(DATA.arg2025?.gastos, true),
    arg26I: getSum(DATA.arg2026?.ingresos, false),
    arg26G: getSum(DATA.arg2026?.gastos, false),
    mx26I:  getSum(DATA.mx2026?.ingresos, false),
    mx26G:  getSum(DATA.mx2026?.gastos, false),
    us26I:  getSum(DATA.eeuu2026?.ingresos, false),
    us26G:  getSum(DATA.eeuu2026?.gastos, false)
  };"""

html = re.sub(r'const v = \{\s*arg25I:.*?\s*us26G:\s*0\s*\};', v_replacement, html, flags=re.DOTALL)

bar_replacement = """  // Bar
  const ctxB = document.getElementById('g-bar').getContext('2d');
  charts['g-bar']=new Chart(ctxB,{type:'bar',data:{
    labels:['ARG 2025 (R)','ARG 2026 (P)','MX 2026 (P)','EEUU 2026 (P)'],
    datasets:[
      {label:'Ingresos',data:[v.arg25I, v.arg26I, v.mx26I, v.us26I],backgroundColor:COLORS.merlinBlue,borderRadius:6},
      {label:'Gastos',data:[v.arg25G, v.arg26G, v.mx26G, v.us26G],backgroundColor:COLORS.merlinCoral,borderRadius:6},
    ]
  },options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'top'},tooltip:tOpts},scales:{x:{grid:{display:false}},y:{grid:{color:'#f1f5f9'},border:{dash:[4,4]},ticks:{callback:v=>fmtUSD(v)}}}}});"""
html = re.sub(r'// Bar.*?\}\}\}\}\}\}\);', bar_replacement, html, flags=re.DOTALL)

donut_replacement = """  // Donut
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
  }).join('');"""
html = re.sub(r'// Donut.*?\}\)\.join\(\'\'\);', donut_replacement, html, flags=re.DOTALL)

# Default state year
html = html.replace('let fState = { from: 0, to: 11, year: 2025 };', 'let fState = { from: 0, to: 11, year: 2026 };')

# Update title
html = html.replace('<title>Merlin Data Quality | EERR Dashboard</title>', '<title>Merlin Data Quality | EERR Presupuesto 2026</title>')

# Unhide markets section
html = html.replace('<span class="badge badge-blue">Oculto</span>', '<span class="badge badge-blue">Expansión</span>')
html = html.replace('<div class="kpi-value">N/A</div>', '<div class="kpi-value">🇲🇽 + 🇺🇸</div>')
html = html.replace('<div style="font-size:12px;color:var(--merlin-text-muted);margin-top:4px">Temporalmente deshabilitado</div>', '<div style="font-size:12px;color:var(--merlin-text-muted);margin-top:4px">Target: USD 800K</div>')

with open('ppto_2026.html', 'w', encoding='utf-8') as f:
    f.write(html)
print("ppto_2026.html created successfully.")
