import os
import PyPDF2

BASE_DIR = r'E:\Mi unidad\ANTIGRAVITY-NOTEBOOKLM'
OUT_HTML = os.path.join(BASE_DIR, 'dashboard_2025.html')

MONTHS = ['ENERO', 'FEBRERO', 'MARZO', 'ABRIL', 'MAYO', 'JUNIO', 'JULIO', 'AGOSTO', 'SEPTIEMBRE', 'OCTUBRE', 'NOVIEMBRE', 'DICIEMBRE']
MONTHS_SHORT = ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic']

def parse_num(s):
    s = s.replace('.', '')
    is_neg = False
    if '(' in s and ')' in s:
        is_neg = True
        s = s.replace('(', '').replace(')', '')
    s = s.replace(',', '.')
    try:
        val = float(s)
        return -val if is_neg else val
    except ValueError:
        return 0.0

keys = {
    '4.1.0/00/00': 'ingresos',
    '4.2.0/00/00': 'gastos',
    '4.2.1/01/00': 'Impl',
    '4.2.1/02/00': 'I&D',
    '4.2.1/03/00': 'Admin',
    '4.2.1/04/00': 'Comerc',
    '4.2.1/07/00': 'Impst',
}

data = {
    'ingresos': [],
    'gastos': [],
    'res': [],
    'areas_ppto': [0,0,0,0,0] # using it for real areas: Impl, I&D, Admin, Comerc, Impuestos
}

area_map = {'Impl':0, 'I&D':1, 'Admin':2, 'Comerc':3, 'Impst':4}

for i, m in enumerate(MONTHS):
    path = os.path.join(BASE_DIR, f'{i+1}_{m}.pdf')
    ing = 0.0
    gas = 0.0
    if os.path.exists(path):
        reader = PyPDF2.PdfReader(path)
        text = '\n'.join([p.extract_text() for p in reader.pages])
        for line in text.split('\n'):
            for code, k in keys.items():
                if code in line:
                    idx = line.find(code)
                    left_part = line[:idx].strip().split()[-1]
                    val = parse_num(left_part)
                    if k == 'ingresos':
                        ing = abs(val)
                    elif k == 'gastos':
                        gas = val
                    else:
                        data['areas_ppto'][area_map[k]] += val
    data['ingresos'].append(ing)
    data['gastos'].append(gas)
    data['res'].append(ing - gas)

# Prepare HTML
html = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>Merlin Data Quality | EERR 2025 Real</title>
<script src="https://cdn.tailwindcss.com"></script>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2.2.0"></script>
<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@400;600;700;800&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet"/>
<style>
/* MERLIN BRANDING */
:root {{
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
}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:'Inter',sans-serif;background:var(--merlin-bg);color:var(--merlin-text-dark);min-height:100vh}}
h1,h2,h3,.font-montserrat{{font-family:'Montserrat',sans-serif}}
.header-bg{{background:linear-gradient(135deg, var(--merlin-header-blue), var(--merlin-blue));box-shadow:0 4px 6px -1px rgba(0,0,0,0.1)}}
.card{{background:var(--merlin-card);border:1px solid var(--merlin-border);border-radius:12px;padding:20px;box-shadow:0 2px 10px rgba(0,0,0,0.02);margin-bottom:24px;}}
.kpi-title{{font-size:12px;color:var(--merlin-text-muted);font-weight:600;text-transform:uppercase;letter-spacing:0.5px}}
.kpi-value{{font-family:'Montserrat';font-size:28px;font-weight:800;color:var(--merlin-dark-blue);margin:4px 0}}
.section-title{{font-family:'Montserrat';font-size:20px;font-weight:700;color:var(--merlin-dark-blue);margin-bottom:20px}}
</style>
</head>
<body>
<header class="header-bg sticky top-0 z-50 px-6 py-4">
  <div style="max-width:1400px;margin:0 auto;display:flex;align-items:center;justify-content:space-between;">
    <div style="font-family:'Montserrat';font-size:24px;font-weight:800;color:#fff;letter-spacing:-0.5px">
      merlin<span style="font-weight:400;font-size:16px;margin-left:6px;opacity:0.9">data quality</span>
    </div>
    <div style="color:#fff; font-family:'Montserrat'; font-weight:600;">
      🇦🇷 ARGENTINA 2025 REAL (USD)
    </div>
  </div>
</header>

<main style="max-width:1400px;margin:30px auto;padding:0 20px 48px">

<div class="section-title">Resultados Consolidados 2025 (Desde PDFs)</div>
<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:20px;margin-bottom:24px">
  <div class="card" style="margin-bottom:0">
    <div class="kpi-title">Ingresos Totales</div>
    <div class="kpi-value" id="kpi-ing"></div>
  </div>
  <div class="card" style="margin-bottom:0">
    <div class="kpi-title">Gastos Operativos</div>
    <div class="kpi-value" id="kpi-gas" style="color:var(--merlin-coral)"></div>
  </div>
  <div class="card" style="margin-bottom:0">
    <div class="kpi-title">EBITDA (Resultado Neto)</div>
    <div class="kpi-value" id="kpi-res"></div>
  </div>
  <div class="card" style="margin-bottom:0">
    <div class="kpi-title">Margen EBITDA</div>
    <div class="kpi-value" id="kpi-mar"></div>
  </div>
</div>

<div style="display:grid;grid-template-columns:2fr 1fr;gap:20px;margin-bottom:24px">
  <div class="card" style="margin-bottom:0">
    <div class="section-title" style="font-size:16px">Ingresos vs Gastos Mensuales (USD)</div>
    <div style="position:relative;height:350px"><canvas id="bar-chart"></canvas></div>
  </div>
  <div class="card" style="margin-bottom:0">
    <div class="section-title" style="font-size:16px">Composición Gastos Anual</div>
    <div style="position:relative;height:350px"><canvas id="donut-chart"></canvas></div>
  </div>
</div>

<div class="card">
  <div class="section-title" style="font-size:16px">Evolución del Resultado Mensual</div>
  <div style="position:relative;height:240px"><canvas id="line-chart"></canvas></div>
</div>

</main>

<script>
const data = {data};
const months = {MONTHS_SHORT};

function fmt(v){{
  return (v<0?'-':'')+'USD '+Math.abs(v).toLocaleString('es-AR',{{maximumFractionDigits:0}});
}}

const sum = (arr) => arr.reduce((a,b)=>a+b,0);
const totIng = sum(data.ingresos);
const totGas = sum(data.gastos);
const totRes = sum(data.res);
const mar = totIng>0 ? ((totRes/totIng)*100).toFixed(1) : '0.0';

document.getElementById('kpi-ing').textContent = fmt(totIng);
document.getElementById('kpi-gas').textContent = fmt(totGas);
document.getElementById('kpi-res').textContent = fmt(totRes);
document.getElementById('kpi-mar').textContent = mar + '%';
document.getElementById('kpi-res').style.color = totRes >= 0 ? 'var(--merlin-blue)' : 'var(--merlin-coral)';

Chart.register(ChartDataLabels);
Chart.defaults.color = '#64748b';
Chart.defaults.font.family = 'Inter';
Chart.defaults.font.size = 11;

const tOpts = {{
  backgroundColor: 'rgba(255,255,255,0.95)',
  titleColor: '#1e293b',
  bodyColor: '#1e293b',
  borderColor: '#e2e8f0', borderWidth: 1, padding: 12, cornerRadius: 8,
  callbacks: {{label:c=>c.dataset.label+': '+fmt(c.parsed.y||c.parsed)}}
}};

new Chart(document.getElementById('bar-chart'), {{
  type: 'bar',
  data: {{
    labels: months,
    datasets: [
      {{label:'Ingresos', data:data.ingresos, backgroundColor:'#247AC9', borderRadius:4}},
      {{label:'Gastos', data:data.gastos, backgroundColor:'#FF9388', borderRadius:4}},
      {{
        label:'Resultado', 
        data:data.res, 
        backgroundColor:'#4DB2E3', 
        borderRadius:4,
        datalabels: {{
          display: true,
          anchor: 'end',
          align: 'top',
          color: '#1e293b',
          font: {{ weight: 'bold', size: 10 }},
          formatter: (val, ctx) => {{
            const ing = data.ingresos[ctx.dataIndex];
            const pct = ing > 0 ? (val/ing*100).toFixed(1) + '%' : '0%';
            return fmt(val) + '\\n(' + pct + ')';
          }},
          textAlign: 'center',
          padding: 4
        }}
      }}
    ]
  }},
  options: {{
    responsive:true, maintainAspectRatio:false,
    plugins: {{
      tooltip: tOpts,
      datalabels: {{ display: false }}
    }},
    scales: {{
      y: {{ 
        ticks: {{ callback:v=>fmt(v) }},
        suggestedMax: Math.max(...data.ingresos) * 1.2
      }}
    }}
  }}
}});

new Chart(document.getElementById('line-chart'), {{
  type: 'line',
  data: {{
    labels: months,
    datasets: [
      {{label:'Resultado', data:data.res, borderColor:'#247AC9', borderWidth:3, pointBackgroundColor:'#247AC9', tension:0.3}}
    ]
  }},
  options: {{
    responsive:true, maintainAspectRatio:false,
    plugins: {{tooltip: tOpts}},
    scales: {{y: {{ticks: {{callback:v=>fmt(v)}}}}}}
  }}
}});

new Chart(document.getElementById('donut-chart'), {{
  type: 'doughnut',
  data: {{
    labels: ['Implementación', 'I&D', 'Admin', 'Comercial', 'Impuestos'],
    datasets: [{{
      data: data.areas_ppto,
      backgroundColor: ['#1a3a6e', '#247AC9', '#4DB2E3', '#FF9388', '#cbd5e1'],
      borderWidth: 0
    }}]
  }},
  options: {{
    responsive:true, maintainAspectRatio:false, cutout:'65%',
    plugins: {{
      legend:{{position:'right'}}, tooltip: tOpts,
      datalabels: {{
        color: '#fff',
        font: {{ weight: 'bold' }},
        formatter: (val, ctx) => {{
          const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
          return total > 0 ? (val/total*100).toFixed(0) + '%' : '';
        }}
      }}
    }}
  }}
}});
</script>
</body></html>
"""

with open(OUT_HTML, 'w', encoding='utf-8') as f:
    f.write(html)
print(f"Éxito! Dashboard 2025 USD generado en {OUT_HTML}")
