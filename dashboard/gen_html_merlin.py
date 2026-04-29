import os

BASE = os.path.dirname(os.path.abspath(__file__))
OUT  = os.path.join(BASE, 'index.html')

def layout_country(key, title, has_ppto=False, has_yoy=False, yoy_label='2025'):
    p_hide = 'style="display:none"'
    ppc = '' if has_ppto else p_hide
    yyc = '' if has_yoy  else p_hide
    return f"""
<div class="pl-layout">

  <!-- KPI bar -->
  <div class="kpi-bar">
    <div class="kpi-card kpi-c-ing">
      <div class="kpi-label" data-i18n="kpi_ing">Ingresos</div>
      <div class="kpi-val blue" id="{key}-kpi-ing">--</div>
      <div class="kpi-sub" id="{key}-kpi-ing-sub"></div>
    </div>
    <div class="kpi-card kpi-c-gas">
      <div class="kpi-label" data-i18n="kpi_gas">Gastos</div>
      <div class="kpi-val red" id="{key}-kpi-gas">--</div>
      <div class="kpi-sub" id="{key}-kpi-gas-sub"></div>
    </div>
    <div class="kpi-card kpi-c-res">
      <div class="kpi-label" data-i18n="kpi_res">Resultado Neto</div>
      <div class="kpi-val" id="{key}-kpi-res">--</div>
      <div class="kpi-sub" id="{key}-kpi-res-sub"></div>
    </div>
    <div class="kpi-card kpi-c-mar">
      <div class="kpi-label" data-i18n="kpi_mar">Margen Operativo</div>
      <div class="kpi-val" id="{key}-kpi-mar">--</div>
      <div class="kpi-sub" data-i18n="kpi_mar_sub">Resultado / Ingresos</div>
    </div>
    <div class="kpi-card kpi-c-exec" {ppc}>
      <div class="kpi-label" data-i18n="kpi_exec">Ejecución Ppto</div>
      <div class="kpi-val" id="{key}-kpi-exec">--</div>
      <div class="kpi-sub" data-i18n="kpi_exec_sub">Real vs Presupuesto</div>
    </div>
    <div class="kpi-card kpi-c-yoy" {yyc}>
      <div class="kpi-label" data-i18n="kpi_yoy">YOY Ingresos</div>
      <div class="kpi-val" id="{key}-kpi-yoy">--</div>
      <div class="kpi-sub">vs {yoy_label}</div>
    </div>
  </div>

  <!-- P&L table -->
  <div class="pl-wrap">
    <div class="pl-title-row">
      <span class="pl-title">{title}</span>
      <div style="display:flex;align-items:center;gap:10px">
        <div style="display:flex;gap:6px" id="{key}-view-btns">
          <button class="btn-view active" data-i18n="view_pl" onclick="setPLView('{key}','pl')">Estado de Resultados</button>
          <button class="btn-view" data-i18n="view_charts" onclick="setPLView('{key}','charts')">Gráficos</button>
        </div>
        <button onclick="exportPDF('{key}')" title="Exportar reporte PDF para directores" style="padding:4px 13px;border-radius:6px;font-size:13px;font-weight:700;cursor:pointer;border:1px solid #2563eb;background:#eff6ff;color:#2563eb;transition:all .12s;display:flex;align-items:center;gap:5px" onmouseover="this.style.background='#2563eb';this.style.color='#fff'" onmouseout="this.style.background='#eff6ff';this.style.color='#2563eb'">⬇ PDF</button>
      </div>
    </div>

    <div id="{key}-top-scroll" style="overflow-x:auto;overflow-y:hidden;height:18px;border-bottom:1px solid #cbd5e1;background:#e2e8f0;flex-shrink:0">
      <div id="{key}-scroll-sizer" style="height:1px;width:100%"></div>
    </div>
    <div id="{key}-view-pl" style="overflow-x:auto">
      <table class="pl-table" id="{key}-table">
        <thead id="{key}-thead"></thead>
        <tbody id="{key}-pl-body"></tbody>
      </table>
    </div>

    <div id="{key}-view-charts" style="display:none;padding:16px">
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
        <div class="chart-card">
          <div class="chart-title" data-i18n="chart_bar_title">Ingresos vs Gastos por Mes</div>
          <div style="position:relative;height:260px"><canvas id="{key}-bar"></canvas></div>
        </div>
        <div class="chart-card">
          <div class="chart-title" data-i18n="chart_donut_title">Composición de Gastos</div>
          <div style="position:relative;height:260px"><canvas id="{key}-donut"></canvas></div>
        </div>
      </div>
      <div class="chart-card" style="margin-top:16px">
        <div class="chart-title" data-i18n="chart_line_title">Evolución del Resultado Mensual</div>
        <div style="position:relative;height:220px"><canvas id="{key}-line"></canvas></div>
      </div>
    </div>
  </div>
</div>
"""

html = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>Merlin | Estado de Resultados</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/chartjs-plugin-datalabels@2.2.0/dist/chartjs-plugin-datalabels.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet"/>
<style>
*{box-sizing:border-box;margin:0;padding:0}
html,body{height:100%;background:#fff;color:#111827;font-family:'Inter',sans-serif;overflow:hidden}
.shell{display:flex;flex-direction:column;height:100%}

/* HEADER */
.header{display:flex;align-items:center;justify-content:space-between;padding:0 24px;height:60px;border-bottom:none;background:linear-gradient(135deg,#2a52d4 0%,#4169e8 60%,#5a7ef0 100%);flex-shrink:0;box-shadow:0 2px 12px rgba(42,82,212,.4)}
.logo{display:flex;align-items:center;gap:16px}
.logo img{height:42px;width:auto;display:block;filter:brightness(0) invert(1);drop-shadow:0 1px 4px rgba(0,0,0,.2)}
.logo-sep{width:1px;height:28px;background:rgba(255,255,255,.35)}
.logo-sub{font-size:14px;font-weight:700;color:#fff;letter-spacing:.2px;text-shadow:0 1px 3px rgba(0,0,0,.15)}
.btn-refresh{background:rgba(255,255,255,.18);color:#fff;font-weight:700;font-size:12px;padding:6px 16px;border-radius:7px;border:1px solid rgba(255,255,255,.4);cursor:pointer;transition:background .4s,border-color .4s;backdrop-filter:blur(4px)}
.btn-refresh:hover{background:rgba(255,255,255,.32);border-color:rgba(255,255,255,.7)}
.btn-refresh.ok{background:rgba(34,197,94,.75);border-color:rgba(34,197,94,.9)}

/* BODY */
.body{display:flex;flex:1;overflow:hidden}

/* SIDEBAR */
.sidebar{width:228px;flex-shrink:0;background:#f1f5f9;border-right:1px solid #e2e8f0;padding:10px 0 16px;overflow-y:auto;display:flex;flex-direction:column;gap:0}
.sb-section{padding:18px 14px 6px;font-size:10px;font-weight:800;color:#2563eb;letter-spacing:1.4px;text-transform:uppercase}
.sb-year{margin:4px 10px 2px;padding:7px 11px;font-size:12.5px;font-weight:700;color:#1e3a5f;background:linear-gradient(90deg,#dbeafe,#eff6ff);border-radius:8px;display:flex;align-items:center;gap:6px;border:1px solid #bfdbfe}
.nav-item{display:flex;align-items:center;gap:7px;margin:2px 8px;padding:8px 11px;font-size:13.5px;font-weight:500;color:#475569;cursor:pointer;border-radius:8px;border-left:none;transition:all .13s}
.nav-item:hover{color:#1e293b;background:#e2eaf5;transform:translateX(1px)}
.nav-item.active{color:#1d4ed8;background:linear-gradient(90deg,#dbeafe,#eff6ff);font-weight:700;box-shadow:0 1px 4px rgba(37,99,235,.15)}

/* MAIN */
.main{flex:1;display:flex;flex-direction:column;overflow:hidden;min-width:0}

/* FILTER BAR */
.fbar{display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:7px 18px;border-bottom:1px solid #e5e7eb;background:#fff;flex-shrink:0}
.flabel{font-size:12px;font-weight:800;color:#2563eb;letter-spacing:.8px;text-transform:uppercase;white-space:nowrap}
.fgroup{display:flex;align-items:center;gap:5px;flex-shrink:0}
.fglabel{font-size:13px;font-weight:700;color:#374151;white-space:nowrap}
.fdiv{width:1px;height:20px;background:#e5e7eb;flex-shrink:0}
.btn-f{padding:4px 13px;border-radius:6px;font-size:13px;font-weight:700;cursor:pointer;border:1px solid #e5e7eb;background:#fff;color:#6b7280;transition:all .12s;white-space:nowrap}
.btn-f:hover{color:#111827;background:#f9fafb}
.btn-f.active{background:#2563eb;color:#fff;border-color:#2563eb;box-shadow:0 1px 4px rgba(37,99,235,.25)}
select{font-family:'Inter';font-size:13px;font-weight:700;padding:4px 8px;border-radius:6px;border:1px solid #e5e7eb;background:#fff;color:#111827;outline:none;cursor:pointer}

/* PAGE BODY */
.page-body{flex:1;overflow-y:auto;padding:0}
.page-body::-webkit-scrollbar{width:14px}
.page-body::-webkit-scrollbar-track{background:#f1f5f9;border-left:1px solid #e2e8f0}
.page-body::-webkit-scrollbar-thumb{background:#94a3b8;border-radius:8px;border:3px solid #f1f5f9;min-height:48px}
.page-body::-webkit-scrollbar-thumb:hover{background:#475569}
.page-body::-webkit-scrollbar-thumb:active{background:#1e3a5f}

/* Horizontal scrollbars on P&L table and top-scroll mirror */
[id$="-view-pl"]::-webkit-scrollbar{height:14px}
[id$="-view-pl"]::-webkit-scrollbar-track{background:#e2e8f0;border-top:1px solid #cbd5e1}
[id$="-view-pl"]::-webkit-scrollbar-thumb{background:#475569;border-radius:8px;border:3px solid #e2e8f0;min-width:60px}
[id$="-view-pl"]::-webkit-scrollbar-thumb:hover{background:#1e3a5f}
[id$="-view-pl"]::-webkit-scrollbar-thumb:active{background:#1d4ed8}
[id$="-top-scroll"]::-webkit-scrollbar{height:14px}
[id$="-top-scroll"]::-webkit-scrollbar-track{background:#e2e8f0;border-bottom:1px solid #cbd5e1}
[id$="-top-scroll"]::-webkit-scrollbar-thumb{background:#475569;border-radius:8px;border:3px solid #e2e8f0;min-width:60px}
[id$="-top-scroll"]::-webkit-scrollbar-thumb:hover{background:#1e3a5f}
[id$="-top-scroll"]::-webkit-scrollbar-thumb:active{background:#1d4ed8}

/* P&L LAYOUT */
.pl-layout{display:flex;flex-direction:column;min-height:100%}

/* KPI BAR */
.kpi-bar{display:flex;gap:10px;padding:10px 16px;border-bottom:1px solid #e5e7eb;background:#f8fafc;flex-shrink:0}
.kpi-card{flex:1;background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:11px 14px;box-shadow:0 1px 3px rgba(0,0,0,.06),0 1px 8px rgba(0,0,0,.03);position:relative;overflow:hidden;transition:box-shadow .15s,transform .1s}
.kpi-card:hover{box-shadow:0 4px 12px rgba(0,0,0,.1);transform:translateY(-1px)}
.kpi-card::before{content:'';position:absolute;top:0;left:0;right:0;height:3px}
.kpi-c-ing::before{background:linear-gradient(90deg,#2563eb,#60a5fa)}
.kpi-c-gas::before{background:linear-gradient(90deg,#dc2626,#f87171)}
.kpi-c-res::before{background:linear-gradient(90deg,#16a34a,#4ade80)}
.kpi-c-mar::before{background:linear-gradient(90deg,#0891b2,#38bdf8)}
.kpi-c-exec::before{background:linear-gradient(90deg,#d97706,#fbbf24)}
.kpi-c-yoy::before{background:linear-gradient(90deg,#7c3aed,#c084fc)}
.kpi-label{font-size:10px;font-weight:700;color:#94a3b8;text-transform:uppercase;letter-spacing:.7px;margin-bottom:5px}
.kpi-val{font-size:16px;font-weight:800;color:#0f172a;line-height:1.2;word-break:break-all}
.kpi-val.blue{color:#2563eb}
.kpi-val.red{color:#dc2626}
.kpi-val.npos{color:#16a34a}
.kpi-val.nneg{color:#dc2626}
.kpi-sub{font-size:10px;color:#94a3b8;margin-top:4px;font-weight:500}

/* P&L WRAP */
.pl-wrap{flex:1;overflow:hidden;display:flex;flex-direction:column}
.pl-title-row{display:flex;align-items:center;justify-content:space-between;padding:8px 16px;border-bottom:1px solid #e5e7eb;flex-shrink:0;background:#fff}
.pl-title{font-size:13px;font-weight:700;color:#111827}
.btn-view{padding:4px 12px;border-radius:5px;font-size:12px;font-weight:600;cursor:pointer;border:1px solid #e5e7eb;background:#fff;color:#6b7280;transition:all .12s}
.btn-view:hover{background:#f9fafb;color:#111827}
.btn-view.active{background:#2563eb;color:#fff;border-color:#2563eb}

/* P&L TABLE */
.pl-table{width:max-content;min-width:100%;border-collapse:collapse;font-size:12px}

/* Sticky header */
.pl-table thead{position:sticky;top:0;z-index:20;background:#fff}
.pl-table thead tr{border-bottom:2px solid #1e3a5f}
.pl-table th{padding:6px 10px;text-align:right;font-size:10px;font-weight:700;color:#374151;text-transform:uppercase;letter-spacing:.4px;white-space:nowrap;background:#f9fafb;border-bottom:2px solid #1e3a5f}
.pl-table th.th-concept{text-align:left;min-width:220px;max-width:280px;background:#f9fafb}
.pl-table th.th-month{min-width:82px;color:#6b7280}
.pl-table th.th-total{min-width:110px;background:#eff6ff;color:#1e3a5f}
.pl-table th.th-ppto{min-width:110px;background:#f0fdf4;color:#166534}
.pl-table th.th-var{min-width:90px;background:#fefce8;color:#854d0e}
.pl-table th.th-yoy{min-width:90px;background:#fdf4ff;color:#6b21a8}

/* Sticky first column */
.pl-table td.tc, .pl-table th.th-concept{
  position:sticky;left:0;z-index:5;
}
.pl-table th.th-concept{z-index:15}

/* Body cells */
.pl-table tbody td{padding:4px 10px;text-align:right;white-space:nowrap;font-size:12px;border-bottom:1px solid #f3f4f6}
.pl-table tbody td.tc{text-align:left;background:#fff}
.pl-table tbody tr:hover td{background:#f0f5ff!important}
.pl-table tbody tr:hover td.tc{background:#f0f5ff!important}
.pl-table tbody .row-acc:hover td{background:#e8f0fe!important}
.pl-table tbody .row-acc:hover td.tc{background:#e8f0fe!important}

/* Row types */
.row-div td{background:#1e3a5f!important;color:#fff!important;font-size:10px;font-weight:700;letter-spacing:1px;text-transform:uppercase;padding:5px 10px!important;border:none!important}
.row-div td.tc{background:#1e3a5f!important}

.row-area{cursor:pointer;user-select:none}
.row-area:hover td{background:#dbeafe!important}
.row-area td{background:#f0f4ff!important;color:#1e3a5f;font-size:11px;font-weight:700;padding:4px 10px!important;border-top:1px solid #dbeafe!important;border-bottom:none!important}
.row-area td.tc{background:#f0f4ff!important}
.grp-toggle{font-size:9px;margin-right:6px;display:inline-block;width:10px;text-align:center;transition:transform .15s;color:#2563eb}
/* Prevent hover from overriding fixed-color row types */
.pl-table tbody .row-div td,.pl-table tbody .row-div td.tc,
.pl-table tbody .row-div:hover td,.pl-table tbody .row-div:hover td.tc{background:#1e3a5f!important;color:#fff!important}
.pl-table tbody .row-sub:hover td{background:#f9fafb!important}
.pl-table tbody .row-sub:hover td.tc{background:#f9fafb!important}
.pl-table tbody .row-tot:hover td{background:#eff6ff!important}
.pl-table tbody .row-tot:hover td.tc{background:#eff6ff!important}
.pl-table tbody .row-res:hover td{background:#f0fdf4!important}
.pl-table tbody .row-res.deficit:hover td{background:#fef2f2!important}
.pl-table tbody .row-mar:hover td{background:#f1f5f9!important}
.pl-table tbody .row-mar:hover td.tc{background:#f1f5f9!important}

.row-acc{cursor:pointer}
.row-acc td{background:#fff;color:#374151}

.row-sub td{background:#f9fafb!important;font-weight:700;border-top:1px solid #e5e7eb!important;border-bottom:1px solid #e5e7eb!important}
.row-sub td.tc{background:#f9fafb!important}

.row-tot td{background:#eff6ff!important;font-weight:800;font-size:12.5px;border-top:2px solid #2563eb!important;border-bottom:2px solid #2563eb!important;color:#1e3a5f}
.row-tot td.tc{background:#eff6ff!important}

.row-res td{background:#f0fdf4!important;font-weight:800;font-size:13.5px;border-top:3px solid #16a34a!important;border-bottom:1px solid #bbf7d0!important;color:#15803d}
.row-res td.tc{background:#f0fdf4!important}
.row-res.deficit td{background:#fef2f2!important;border-top-color:#dc2626!important;border-bottom-color:#fecdd3!important;color:#b91c1c}
.row-res.deficit td.tc{background:#fef2f2!important}

.row-mar td{background:#f1f5f9!important;color:#475569;font-size:11.5px;font-weight:600;border-top:1px solid #e2e8f0!important}
.row-mar td.tc{background:#f1f5f9!important}

/* Number styling */
.vpos{color:#16a34a!important;font-weight:600}
.vneg{color:#dc2626!important;font-weight:600}
.npos{color:#16a34a!important}
.nneg{color:#dc2626!important}
.muted{color:#9ca3af}
.num-total{font-weight:700}
.num-ppto{color:#166534}
.num-zero{color:#d1d5db}

/* Audit sidebar */
.sb-audit-hdr{padding:18px 14px 6px;font-size:10px;font-weight:800;color:#2563eb;letter-spacing:1.4px;text-transform:uppercase;display:flex;align-items:center;gap:5px}
.audit-badge{display:inline-flex;align-items:center;justify-content:center;min-width:17px;height:17px;padding:0 5px;border-radius:9px;font-size:9px;font-weight:700;background:#2563eb;color:#fff;line-height:1}
.audit-search-wrap{padding:4px 10px 5px;position:relative}
.audit-search-wrap svg{position:absolute;left:17px;top:50%;transform:translateY(-50%);pointer-events:none}
#audit-search{width:100%;padding:6px 8px 6px 25px;font-size:11px;border:1px solid #cbd5e1;border-radius:7px;outline:none;font-family:inherit;color:#374151;background:#fff;transition:all .12s;box-shadow:0 1px 2px rgba(0,0,0,.04)}
#audit-search:focus{border-color:#2563eb;box-shadow:0 0 0 2px rgba(37,99,235,.1)}
.audit-actions{padding:0 10px 5px;display:flex;align-items:center;justify-content:space-between;min-height:22px}
.btn-audit-clear{padding:3px 10px;border-radius:6px;font-size:10.5px;font-weight:600;cursor:pointer;border:1px solid #fecdd3;background:#fff5f5;color:#dc2626;transition:all .12s;line-height:1.5}
.btn-audit-clear:hover{background:#fee2e2;border-color:#fca5a5}
#audit-res-count{font-size:9.5px;color:#94a3b8}
.audit-list-wrap{max-height:220px;overflow-y:auto;border-top:1px solid #e2e8f0;margin-top:2px}
.audit-empty{padding:14px 10px;font-size:10.5px;color:#94a3b8;text-align:center;font-style:italic}
.audit-item{display:flex;align-items:flex-start;gap:7px;margin:2px 8px;padding:6px 10px;cursor:pointer;transition:all .12s;border-radius:7px;border-left:none}
.audit-item:hover{background:#e2eaf5}
.audit-item-on{background:linear-gradient(90deg,#dbeafe,#eff6ff);box-shadow:0 1px 3px rgba(37,99,235,.12)}
.audit-item-on:hover{background:#dbeafe!important}
.audit-name{font-size:11px;color:#374151;font-weight:400;line-height:1.3;display:block}
.audit-item-on .audit-name{font-weight:600;color:#1e3a5f}
.audit-code{font-size:9.5px;color:#94a3b8;display:block;margin-top:2px}
/* Audit row highlight in P&L table */
.audit-hl td{background:#fef9c3!important}
.audit-hl td.tc{background:#fef9c3!important;box-shadow:inset 3px 0 0 #f59e0b}

/* Indentation */
.ind0{padding-left:12px!important}
.ind1{padding-left:20px!important}
.ind2{padding-left:32px!important}

/* Chart cards */
.chart-card{background:#fff;border:1px solid #e5e7eb;border-radius:8px;padding:16px}
.chart-title{font-size:12px;font-weight:700;color:#374151;margin-bottom:12px}

/* Indicator tables */
.ind-card-title{font-size:13px;font-weight:700;color:#111827;margin-bottom:10px;line-height:1.4}
.ind-table{width:100%;border-collapse:collapse;font-size:12px}
.ind-table thead th{padding:6px 10px;text-align:right;font-size:10px;font-weight:700;color:#374151;text-transform:uppercase;letter-spacing:.4px;background:#f9fafb;border-bottom:2px solid #1e3a5f;white-space:nowrap}
.ind-table thead th:first-child{text-align:left}
.ind-table tbody td{padding:5px 10px;text-align:right;border-bottom:1px solid #f3f4f6;white-space:nowrap;font-size:12px}
.ind-table tbody td:first-child{text-align:left;font-weight:500;color:#374151}
.ind-table tbody tr:hover td{background:#f9fafb}
.ind-table tbody tr.row-tot-ind td{font-weight:700;background:#eff6ff;border-top:2px solid #2563eb;border-bottom:2px solid #2563eb;color:#1e3a5f}
.ind-footer{font-size:10px;color:#9ca3af;margin-top:6px;font-style:italic}

/* Scrollbars */
::-webkit-scrollbar{width:5px;height:5px}
::-webkit-scrollbar-track{background:transparent}
::-webkit-scrollbar-thumb{background:#d1d5db;border-radius:3px}
::-webkit-scrollbar-thumb:hover{background:#9ca3af}

/* ── Consolidado Holding ── */
.cons-table{width:100%;border-collapse:collapse;font-size:13px}
.cons-table thead th{background:#1e3a8a;color:#fff;padding:7px 10px;text-align:right;font-weight:700;font-size:12px;white-space:nowrap}
.cons-table thead th:first-child{text-align:left}
.cons-table tbody tr td{padding:6px 10px;text-align:right;border-bottom:1px solid #f1f5f9;white-space:nowrap}
.cons-table tbody tr td:first-child{text-align:left}
.cons-hdr td{font-weight:800;font-size:13.5px;border-top:2px solid}
.cons-hdr-ing td{background:#dbeafe;color:#1e3a8a;border-top-color:#2563eb}
.cons-hdr-gas td{background:#fee2e2;color:#991b1b;border-top-color:#dc2626}
.cons-hdr-res td{background:#f0fdf4;color:#166534;border-top-color:#16a34a}
.cons-hdr-res.cons-neg td{background:#fef2f2;color:#991b1b;border-top-color:#dc2626}
.cons-sub td{background:#f8fafc;font-size:12.5px}
.cons-flag{padding-left:22px!important;font-weight:500}
.cons-b{font-weight:700}
.cons-neg{color:#dc2626!important}
.cons-res{font-weight:700}
.cons-tot{font-weight:700;background:#f1f5f9!important;border-left:1px solid #cbd5e1!important}
.cons-pct{font-style:italic;color:#64748b;font-size:11.5px;text-align:center!important}
.cons-sep td{height:6px;background:#fff;border:none!important}
.cons-margin td{background:#f8fafc;font-size:12px}
.cons-kpi{flex:1;background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:11px 14px;box-shadow:0 1px 3px rgba(0,0,0,.06)}
.cons-kpi-lbl{font-size:11px;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:.5px;margin-bottom:3px}
.cons-kpi-val{font-size:18px;font-weight:800;color:#111827}
.cons-kpi-ing .cons-kpi-val{color:#1d4ed8}
.cons-kpi-gas .cons-kpi-val{color:#dc2626}
.cons-kpi-sub{font-size:11px;color:#94a3b8;margin-top:2px}

/* ── Chat AI Widget ── */
#chat-fab{position:fixed;bottom:26px;right:26px;width:54px;height:54px;border-radius:50%;background:linear-gradient(135deg,#2563eb,#7c3aed);color:#fff;display:flex;align-items:center;justify-content:center;cursor:pointer;box-shadow:0 4px 18px rgba(37,99,235,.45);z-index:800;transition:transform .2s,box-shadow .2s;border:none}
#chat-fab:hover{transform:scale(1.1);box-shadow:0 6px 24px rgba(37,99,235,.55)}
#chat-fab svg{pointer-events:none}
#chat-panel{position:fixed;bottom:92px;right:26px;width:400px;height:540px;background:#fff;border-radius:18px;box-shadow:0 20px 56px rgba(0,0,0,.2);z-index:800;flex-direction:column;overflow:hidden;border:1px solid rgba(0,0,0,.07);display:none}
#chat-panel.open{display:flex}
#chat-hd{display:flex;align-items:center;justify-content:space-between;padding:14px 18px;background:linear-gradient(135deg,#2563eb,#7c3aed);color:#fff}
.chat-hd-l{display:flex;align-items:center;gap:10px}
.chat-hd-icon{width:34px;height:34px;background:rgba(255,255,255,.2);border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:17px}
.chat-hd-name{font-weight:700;font-size:14px;line-height:1.2}
.chat-hd-ctx{font-size:11px;opacity:.8}
#chat-close{background:none;border:none;color:#fff;font-size:22px;cursor:pointer;opacity:.75;line-height:1;padding:0 2px}
#chat-close:hover{opacity:1}
#chat-msgs{flex:1;overflow-y:auto;padding:14px;display:flex;flex-direction:column;gap:10px;background:#f8fafc}
.cmsg{max-width:90%;padding:10px 14px;border-radius:14px;font-size:13px;line-height:1.6;word-break:break-word;white-space:pre-wrap}
.cmsg-user{background:linear-gradient(135deg,#2563eb,#7c3aed);color:#fff;align-self:flex-end;border-bottom-right-radius:4px}
.cmsg-ai{background:#fff;color:#1e293b;align-self:flex-start;border-bottom-left-radius:4px;box-shadow:0 1px 4px rgba(0,0,0,.1)}
.cmsg-loading{color:#94a3b8;font-style:italic}
#chat-ia{display:flex;gap:8px;padding:12px;background:#fff;border-top:1px solid #e2e8f0}
#chat-inp{flex:1;border:1px solid #cbd5e1;border-radius:10px;padding:9px 13px;font-size:13px;outline:none;font-family:inherit;transition:border-color .15s}
#chat-inp:focus{border-color:#2563eb;box-shadow:0 0 0 3px rgba(37,99,235,.1)}
#chat-go{background:linear-gradient(135deg,#2563eb,#7c3aed);color:#fff;border:none;border-radius:10px;width:42px;font-size:18px;cursor:pointer;transition:opacity .15s;flex-shrink:0}
#chat-go:hover{opacity:.85}
#chat-go:disabled{opacity:.4;cursor:default}
</style>
</head>
<body>
<div class="shell">

<header class="header">
  <div class="logo">
    <img src="/datos/Logo%20Merlin%20Data%20Quality.png" alt="Merlin Data Quality">
    <div class="logo-sep"></div>
    <span class="logo-sub" data-i18n="title_pl">Estado de Resultados</span>
  </div>
  <button class="btn-refresh" onclick="refreshData()"><span id="btn-ref" data-i18n="btn_refresh">↻ Actualizar</span></button>
</header>

<div class="body">
  <nav class="sidebar">
    <div class="sb-section" data-i18n="sidebar_reports">Reportes</div>
    <div class="sb-year">📅 2025</div>
    <div class="nav-item active" data-tab="yr2025-arg"  onclick="goTab('yr2025');goSub25('arg2025')"><img src="https://flagcdn.com/w20/ar.png" height="13" style="vertical-align:middle;margin-right:6px;border-radius:2px">Argentina</div>
    <div class="nav-item"        data-tab="yr2025-mx"   onclick="goTab('yr2025');goSub25('mx2025')"><img src="https://flagcdn.com/w20/mx.png" height="13" style="vertical-align:middle;margin-right:6px;border-radius:2px">México</div>
    <div class="nav-item"        data-tab="yr2025-eeuu" onclick="goTab('yr2025');goSub25('eeuu2025')"><img src="https://flagcdn.com/w20/us.png" height="13" style="vertical-align:middle;margin-right:6px;border-radius:2px">EEUU</div>
    <div class="sb-year" style="margin-top:6px">📅 2026</div>
    <div class="nav-item" data-tab="yr2026-arg"  onclick="goTab('yr2026');goSub('arg2026')"><img src="https://flagcdn.com/w20/ar.png" height="13" style="vertical-align:middle;margin-right:6px;border-radius:2px">Argentina</div>
    <div class="nav-item" data-tab="yr2026-mx"   onclick="goTab('yr2026');goSub('mx2026')"><img src="https://flagcdn.com/w20/mx.png" height="13" style="vertical-align:middle;margin-right:6px;border-radius:2px">México</div>
    <div class="nav-item" data-tab="yr2026-eeuu" onclick="goTab('yr2026');goSub('eeuu2026')"><img src="https://flagcdn.com/w20/us.png" height="13" style="vertical-align:middle;margin-right:6px;border-radius:2px">EEUU</div>
    <div style="margin:6px 12px 0;border-top:1px solid #e2e8f0"></div>
    <div class="sb-section" style="color:#166534">Holding</div>
    <div class="sb-year" style="background:linear-gradient(90deg,#dcfce7,#f0fdf4);border-color:#86efac;color:#166534">🏢 Consolidado</div>
    <div class="nav-item" data-tab="consolidado25" onclick="goTab('consolidado25')"><span style="margin-right:4px">🌐</span>2025 — Todos los países</div>
    <div class="nav-item" data-tab="consolidado26" onclick="goTab('consolidado26')"><span style="margin-right:4px">🌐</span>2026 — Todos los países</div>
    <div style="margin:10px 12px 0;border-top:1px solid #e2e8f0"></div>
    <div class="sb-section" data-i18n="sidebar_indicators">Indicadores</div>
    <div class="nav-item" data-tab="indicadores" onclick="goTab('indicadores')">📊 TC e IPC</div>
    <div class="sb-audit-hdr">Auditoría <span id="audit-badge" class="audit-badge" style="display:none">0</span></div>
    <div class="audit-search-wrap">
      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="#9ca3af" stroke-width="2.5"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
      <input id="audit-search" placeholder="Buscar por nombre o código..." oninput="buildAuditList(this.value)">
    </div>
    <div class="audit-actions">
      <button id="audit-clear-btn" class="btn-audit-clear" onclick="clearAudit()" style="display:none">✕ Limpiar selección</button>
      <span id="audit-res-count"></span>
    </div>
    <div id="audit-list" class="audit-list-wrap"></div>
  </nav>

  <div class="main">
    <div class="fbar">
      <span class="flabel" data-i18n="label_filters">Filtros</span>
      <div class="fgroup">
        <span class="fglabel" data-i18n="label_year">Año:</span>
        <button id="yb-yr2025" class="btn-f active" onclick="goTab('yr2025')">2025</button>
        <button id="yb-yr2026" class="btn-f"        onclick="goTab('yr2026')">2026</button>
      </div>
      <div class="fdiv"></div>
      <div class="fgroup">
        <span class="fglabel" data-i18n="label_period">Período:</span>
        <select id="sel-from" onchange="applyFilter()">
          <option value="0">Enero</option><option value="1">Febrero</option><option value="2">Marzo</option>
          <option value="3">Abril</option><option value="4">Mayo</option><option value="5">Junio</option>
          <option value="6">Julio</option><option value="7">Agosto</option><option value="8">Septiembre</option>
          <option value="9">Octubre</option><option value="10">Noviembre</option><option value="11">Diciembre</option>
        </select>
        <span style="color:#9ca3af;font-size:12px">→</span>
        <select id="sel-to" onchange="applyFilter()">
          <option value="0">Enero</option><option value="1">Febrero</option><option value="2">Marzo</option>
          <option value="3">Abril</option><option value="4">Mayo</option><option value="5">Junio</option>
          <option value="6">Julio</option><option value="7">Agosto</option><option value="8">Septiembre</option>
          <option value="9">Octubre</option><option value="10">Noviembre</option><option value="11" selected>Diciembre</option>
        </select>
      </div>
      <div class="fdiv"></div>
      <div class="fgroup" style="gap:3px">
        <button onclick="setRange(0,11)" class="btn-f" data-i18n="q_annual">Anual</button>
        <button onclick="setRange(0,2)"  class="btn-f">Q1</button>
        <button onclick="setRange(3,5)"  class="btn-f">Q2</button>
        <button onclick="setRange(6,8)"  class="btn-f">Q3</button>
        <button onclick="setRange(9,11)" class="btn-f">Q4</button>
      </div>
      <div class="fdiv"></div>
      <div class="fgroup">
        <span class="fglabel" data-i18n="label_currency">Moneda:</span>
        <button id="cb-usd" class="btn-f active" onclick="setCur('usd')">USD</button>
        <button id="cb-ars" class="btn-f"        onclick="setCur('ars')">PESOS</button>
      </div>
      <div class="fdiv"></div>
      <div class="fgroup" style="gap:3px">
        <button id="lb-es" class="btn-f active" onclick="setLang('es')">ES</button>
        <button id="lb-en" class="btn-f"        onclick="setLang('en')">EN</button>
      </div>
    </div>

    <div class="page-body">
      <div id="tab-yr2025">
        <div id="sub-arg2025"  class="yr-sub">__TAB_arg2025__</div>
        <div id="sub-mx2025"   class="yr-sub" style="display:none">__TAB_mx2025__</div>
        <div id="sub-eeuu2025" class="yr-sub" style="display:none">__TAB_eeuu2025__</div>
      </div>
      <div id="tab-yr2026" style="display:none">
        <div id="sub-arg2026" class="yr-sub">__TAB_arg2026__</div>
        <div id="sub-mx2026"   class="yr-sub" style="display:none">__TAB_mx2026__</div>
        <div id="sub-eeuu2026" class="yr-sub" style="display:none">__TAB_eeuu2026__</div>
      </div>
      <div id="tab-consolidado25" style="display:none"></div>
      <div id="tab-consolidado26" style="display:none"></div>
      <div id="tab-indicadores" style="display:none;padding:20px">
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:24px;max-width:1100px">

          <!-- TC BNA -->
          <div>
            <div class="ind-card-title">Tipo de Cambio — Dólar BNA Billete Vendedor<br><span style="font-size:10px;font-weight:400;color:#9ca3af">Último día hábil del mes</span></div>
            <table class="ind-table">
              <thead><tr>
                <th>Mes</th>
                <th>2024</th><th>Var%</th>
                <th>2025</th><th>Var%</th>
                <th>2026</th><th>Var%</th>
              </tr></thead>
              <tbody id="tc-body"></tbody>
            </table>
            <div class="ind-footer" id="tc-footer"></div>
          </div>

          <!-- IPC -->
          <div>
            <div class="ind-card-title">IPC — Variación Mensual INDEC<br><span style="font-size:10px;font-weight:400;color:#9ca3af">Índice de Precios al Consumidor</span></div>
            <table class="ind-table">
              <thead><tr>
                <th>Mes</th>
                <th>2024 %</th>
                <th>2025 %</th>
                <th>2026 %</th>
                <th>Acum. 2025</th>
                <th>Acum. 2026</th>
              </tr></thead>
              <tbody id="ipc-body"></tbody>
            </table>
            <div class="ind-footer" id="ipc-footer"></div>
          </div>

          <!-- TC Banxico MXN/USD -->
          <div style="grid-column:1/-1">
            <div class="ind-card-title">Tipo de Cambio — Peso Mexicano / Dólar (MXN/USD)<br><span style="font-size:10px;font-weight:400;color:#9ca3af">Tipo de cambio FIX — Banco de México (Banxico)</span></div>
            <table class="ind-table">
              <thead><tr>
                <th>Mes</th>
                <th>2025</th><th>Var%</th>
                <th>2026</th><th>Var%</th>
              </tr></thead>
              <tbody id="mxn-body"></tbody>
            </table>
            <div class="ind-footer" id="mxn-footer"></div>
          </div>

        </div>
      </div>
    </div>
  </div>
</div>

<script>
const LANGS = {
  es: {
    months:       ['Ene','Feb','Mar','Abr','May','Jun','Jul','Ago','Sep','Oct','Nov','Dic'],
    months_long:  ['Enero','Febrero','Marzo','Abril','Mayo','Junio','Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre'],
    kpi_ing:'Ingresos', kpi_gas:'Gastos', kpi_res:'Resultado Neto', kpi_mar:'Margen Operativo',
    kpi_mar_sub:'Resultado / Ingresos', kpi_exec:'Ejecución Ppto', kpi_exec_sub:'Real vs Presupuesto', kpi_yoy:'YOY Ingresos',
    label_filters:'Filtros', label_year:'Año:', label_period:'Período:', label_currency:'Moneda:',
    view_pl:'Estado de Resultados', view_charts:'Gráficos',
    title_pl:'Estado de Resultados', sidebar_reports:'Reportes', sidebar_indicators:'Indicadores',
    th_concept:'Cuenta', th_ppto:'Presupuesto', th_var:'Variación',
    row_ing:'▸ INGRESOS', row_gas:'▸ GASTOS OPERATIVOS',
    total_ing:'TOTAL INGRESOS', total_gas:'TOTAL GASTOS', resultado:'RESULTADO NETO', margen:'Margen operativo',
    sec_00_1:'Ingresos Operativos', sec_00_2:'Otros Ingresos / Resultados',
    sec_01:'Implementación', sec_02:'I&D', sec_03:'Administración',
    sec_04:'Comercialización', sec_05:'Financieros', sec_07:'Impuestos',
    sec_p01:'Personal', sec_p02:'Operación', sec_p03:'Costo de Ventas', sec_p05:'Financieros',
    sec_e01:'Servicios Profesionales', sec_e02:'Gastos Operativos',
    area_labels:['Implementación','I&D','Administración','Comercialización','Financieros','Impuestos'],
    mx_area_labels:['Personal','Operación','Costo de Ventas','Financieros'],
    eeuu_area_labels:['Servicios Profesionales','Gastos Operativos'],
    chart_ing_real:'Ingresos Real', chart_gas_real:'Gastos Real',
    chart_ing_ppto:'Ingresos Ppto', chart_gas_ppto:'Gastos Ppto',
    chart_res_real:'Resultado Real', chart_res_ppto:'Resultado Ppto',
    chart_lic:'Ventas Licencias Cloud', chart_gas_op:'Gastos Operativos',
    chart_bar_title:'Ingresos vs Gastos por Mes', chart_donut_title:'Composición de Gastos', chart_line_title:'Evolución del Resultado Mensual',
    btn_refresh:'↻ Actualizar', btn_refreshing:'Actualizando...', btn_done:'✔ Listo', btn_error:'✖ Error',
    q_annual:'Anual',
  },
  en: {
    months:       ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'],
    months_long:  ['January','February','March','April','May','June','July','August','September','October','November','December'],
    kpi_ing:'Revenue', kpi_gas:'Expenses', kpi_res:'Net Income', kpi_mar:'Operating Margin',
    kpi_mar_sub:'Income / Revenue', kpi_exec:'Budget Exec.', kpi_exec_sub:'Actual vs Budget', kpi_yoy:'YOY Revenue',
    label_filters:'Filters', label_year:'Year:', label_period:'Period:', label_currency:'Currency:',
    view_pl:'P&L Statement', view_charts:'Charts',
    title_pl:'P&L Statement', sidebar_reports:'Reports', sidebar_indicators:'Indicators',
    th_concept:'Account', th_ppto:'Budget', th_var:'Variance',
    row_ing:'▸ REVENUE', row_gas:'▸ OPERATING EXPENSES',
    total_ing:'TOTAL REVENUE', total_gas:'TOTAL EXPENSES', resultado:'NET INCOME', margen:'Operating margin',
    sec_00_1:'Operating Revenue', sec_00_2:'Other Income / Results',
    sec_01:'Implementation', sec_02:'R&D', sec_03:'Administration',
    sec_04:'Sales & Marketing', sec_05:'Financial', sec_07:'Taxes',
    sec_p01:'Payroll', sec_p02:'Operations', sec_p03:'Cost of Sales', sec_p05:'Financial',
    sec_e01:'Professional Services', sec_e02:'Operating Expenses',
    area_labels:['Implementation','R&D','Administration','Sales & Mktg','Financial','Taxes'],
    mx_area_labels:['Payroll','Operations','Cost of Sales','Financial'],
    eeuu_area_labels:['Professional Services','Operating Expenses'],
    chart_ing_real:'Actual Revenue', chart_gas_real:'Actual Expenses',
    chart_ing_ppto:'Budget Revenue', chart_gas_ppto:'Budget Expenses',
    chart_res_real:'Actual Net Income', chart_res_ppto:'Budget Net Income',
    chart_lic:'Cloud License Sales', chart_gas_op:'Operating Expenses',
    chart_bar_title:'Revenue vs Expenses by Month', chart_donut_title:'Expense Breakdown', chart_line_title:'Monthly Net Income Trend',
    btn_refresh:'↻ Refresh', btn_refreshing:'Updating...', btn_done:'✔ Done', btn_error:'✖ Error',
    q_annual:'Annual',
  }
};
let curLang = 'es';
function L(key){ return (LANGS[curLang]||LANGS.es)[key] || key; }
function Ls(sec){ return L('sec_'+sec); }
function setLang(lang){
  curLang=lang;
  ['es','en'].forEach(l=>document.getElementById('lb-'+l)?.classList.toggle('active',l===curLang));
  document.querySelectorAll('[data-i18n]').forEach(el=>{ el.textContent=L(el.dataset.i18n); });
  const mos=LANGS[curLang].months_long;
  ['sel-from','sel-to'].forEach(id=>{
    const s=document.getElementById(id);
    if(s) Array.from(s.options).forEach((o,i)=>{ o.text=mos[i]; });
  });
  render();
}

const INC_SECS      = ['00_1','00_2'];
const GAS_SECS      = ['01','02','03','04','05','07'];
const MX_GAS_SECS    = ['p01','p02','p03','p05'];
const EEUU_GAS_SECS  = ['e01','e02'];
const AREA_COLORS    = ['#2563eb','#16a34a','#0891b2','#d97706','#dc2626','#7c3aed'];
const MX_AREA_COLORS   = ['#2563eb','#0891b2','#16a34a','#dc2626'];
const EEUU_AREA_COLORS = ['#2563eb','#0891b2'];
function gasSecs(id){
  if(id.startsWith('mx'))   return MX_GAS_SECS;
  if(id.startsWith('eeuu')) return EEUU_GAS_SECS;
  return GAS_SECS;
}
function areaLbls(id){
  if(id.startsWith('mx'))   return LANGS[curLang].mx_area_labels;
  if(id.startsWith('eeuu')) return LANGS[curLang].eeuu_area_labels;
  return LANGS[curLang].area_labels;
}
function areaCols(id){
  if(id.startsWith('mx'))   return MX_AREA_COLORS;
  if(id.startsWith('eeuu')) return EEUU_AREA_COLORS;
  return AREA_COLORS;
}

let DATA={}, charts={};
let fState={from:0, to:11};
let activeTab='yr2025', activeSub='arg2026', activeSub25='arg2025', curCur='usd';

// ── Formatters ────────────────────────────────────────────────────────────────
function fmtUSD(v,c=true){
  const a=Math.abs(v),s=v<0?'-':'';
  return s+'USD '+Math.round(a).toLocaleString('es-AR');
}
function fmtARS(v,c=true){
  const a=Math.abs(v),s=v<0?'-':'';
  return s+'$ '+Math.round(a).toLocaleString('es-AR');
}
function fmt(v,c=true){ return curCur==='ars'?fmtARS(v,c):fmtUSD(v,c); }
function pct(v,base){ return base&&Math.abs(base)>1?(v/base*100).toFixed(1)+'%':'-'; }
function vpct(v,ref){ return ref!==0?((v-ref)/Math.abs(ref)*100):null; }
function fvp(vp){ return vp!==null?(vp>=0?'+':'')+vp.toFixed(1)+'%':'-'; }

// ── Month helpers ─────────────────────────────────────────────────────────────
function ms(){ const a=[]; for(let i=fState.from;i<=fState.to;i++) a.push(i); return a; }
function sumM(arr){ return ms().reduce((a,m)=>a+(arr&&arr[m]?arr[m]:0),0); }

// Get per-account value for one month
function monthVal(info, m){
  const arr = curCur==='ars' ? info.vals_ars : info.vals;
  return arr?.[m]||0;
}
// Get per-account total for filtered period
function accTotal(info){
  return ms().reduce((a,m)=>a+monthVal(info,m),0);
}
// Get ppto total for a code over filtered months
function pptoCodes(code, yearKey){
  const arr=DATA.ppto_2026?.[code];
  if(!arr) return 0;
  if(curCur==='ars'){
    const rates=DATA.rates?.[yearKey]||[];
    return ms().reduce((a,m)=>a+(arr[m]||0)*(rates[m]||1500),0);
  }
  return ms().reduce((a,m)=>a+(arr[m]||0),0);
}
// Get 2025 reference value for a code
function yoyVal(code, sec){
  const info=DATA.arg2025?.details?.[sec]?.[code];
  if(!info) return 0;
  return accTotal(info);
}

// ── Currency toggle ───────────────────────────────────────────────────────────
function setCur(c){
  curCur=c;
  ['usd','ars'].forEach(x=>document.getElementById('cb-'+x)?.classList.toggle('active',x===c));
  render();
}

// ── P&L Builder ───────────────────────────────────────────────────────────────
function buildPL(dataId, hasPpto, hasYoy){
  const d=DATA[dataId];
  const tbody=document.getElementById(dataId+'-pl-body');
  const thead=document.getElementById(dataId+'-thead');
  if(!d||!tbody) return;

  const yearKey=dataId.includes('2026')?'2026':'2025';
  const details=d.details||{};
  // Only show months that have at least one non-zero value
  const allSecs=[...INC_SECS,...gasSecs(dataId)];
  const msList=ms().filter(m=>allSecs.some(s=>Object.values(details[s]||{}).some(info=>monthVal(info,m)!==0)));
  const NM=msList.length;

  // Column count: Concept | months... | Total | [Ppto | Var%] | [2025 | YOY%]
  const NCOLS = 1 + NM + 1 + (hasPpto?2:0) + (hasYoy?2:0);

  // ── Thead ──
  const thMonth = msList.map(m=>`<th class="th-month">${LANGS[curLang].months[m]}</th>`).join('');
  const thPpto  = hasPpto ? `<th class="th-ppto">${L('th_ppto')}</th><th class="th-var">${L('th_var')}</th>` : '';
  const thYoy   = hasYoy  ? `<th class="th-yoy">2025</th><th class="th-yoy">YOY%</th>` : '';
  thead.innerHTML = `<tr>
    <th class="th-concept">${L('th_concept')}</th>
    ${thMonth}
    <th class="th-total">Total</th>
    ${thPpto}${thYoy}
  </tr>`;

  // ── Row cell helpers ──
  // Monthly cells (compact)
  const mCells=(info)=>msList.map(m=>{
    const v=monthVal(info,m);
    return `<td class="${v===0?'num-zero':''}">${v===0?'—':fmt(v,true)}</td>`;
  }).join('');

  // Monthly cells for a pre-computed array (totals)
  const mCellsArr=(arr)=>msList.map(m=>{
    const v=arr[m]||0;
    return `<td class="${v===0?'num-zero':''} num-total">${v===0?'—':fmt(v,true)}</td>`;
  }).join('');

  const totCell=(v,cls='num-total')=>`<td class="${cls}">${fmt(v,false)}</td>`;
  const pptoVarCells=(real,ref,isExp)=>{
    if(!hasPpto) return '';
    const v=real-ref, vp=vpct(real,ref);
    const good=isExp?v<=0:v>=0;
    const cls=good?'vpos':'vneg';
    return `<td class="num-ppto">${fmt(ref,false)}</td><td class="${cls}">${(v>=0?'+':'')+fmt(v,false)}</td>`;
  };
  const yoyCells=(real,ref)=>{
    if(!hasYoy) return '';
    const vp=vpct(real,ref);
    const cls=vp!==null?(vp>=0?'vpos':'vneg'):'muted';
    return `<td class="muted">${fmt(ref,false)}</td><td class="${cls}">${fvp(vp)}</td>`;
  };
  const divRow=(lbl)=>`<tr class="row-div"><td class="tc ind0" colspan="${NCOLS}">${lbl}</td></tr>`;
  const divRowData=(lbl,monthly,total,ppto,yoy,isExp=false)=>`<tr class="row-div">
    <td class="tc ind0">${lbl}</td>
    ${msList.map(m=>{const v=monthly[m]||0;return `<td>${v===0?'—':fmt(v,true)}</td>`;}).join('')}
    <td style="font-weight:800;text-align:right">${fmt(total,false)}</td>
    ${hasPpto?`<td style="text-align:right;opacity:.8">${fmt(ppto,false)}</td><td style="text-align:right;opacity:.9">${(isExp?(total<=ppto?'+':'-'):(total>=ppto?'+':'-'))+fmt(Math.abs(total-ppto),false)}</td>`:''}
    ${hasYoy?`<td style="text-align:right;opacity:.8">${fmt(yoy,false)}</td><td style="text-align:right;opacity:.9">${fvp(vpct(total,yoy))}</td>`:''}
  </tr>`;
  const blankMonths=()=>msList.map(()=>'<td></td>').join('');

  // ── Compute section monthly arrays and totals ──
  // Returns {monthly: [12], total, ppto, yoy} per section
  function secData(secs, excl=new Set()){
    const monthly=new Array(12).fill(0);
    let total=0, ppto=0, yoy=0;
    for(const sec of secs){
      for(const [code,info] of Object.entries(details[sec]||{})){
        if(excl.has(code)) continue;
        for(let m=0;m<12;m++) monthly[m]+=monthVal(info,m);
        total += accTotal(info);
        if(hasPpto) ppto += pptoCodes(code, yearKey);
        if(hasYoy)  yoy  += yoyVal(code, sec);
      }
    }
    return {monthly, total, ppto, yoy};
  }
  // Reclassify Resultados por FCI → Otros Ingresos (stored in expenses, displayed as income)
  const FCI_CODE='4.2.1/05/11';
  let fciInfo=null;
  for(const codes of Object.values(details)){ if(codes[FCI_CODE]){fciInfo=codes[FCI_CODE];break;} }
  // Reclassify Tenencia de Acciones → Otros Ingresos (move from 00_1 to 00_2, display only)
  const ACCIONES_CODE='4.1.1/03/02';
  const accionesInfo=details['00_1']?.[ACCIONES_CODE]||null;

  const ing=secData(INC_SECS);
  const gas=secData(gasSecs(dataId), new Set([FCI_CODE]));
  // Add FCI (negated) to income totals so TOTAL INGRESOS and RESULTADO are correct
  if(fciInfo){
    const fciTot=-accTotal(fciInfo);
    for(let m=0;m<12;m++) ing.monthly[m]+=-monthVal(fciInfo,m);
    ing.total+=fciTot;
  }
  const resMonthly=new Array(12).fill(0).map((_,i)=>ing.monthly[i]-gas.monthly[i]);
  const resTotal=ing.total-gas.total;
  const resPpto =ing.ppto -gas.ppto;
  const resYoy  =ing.yoy  -gas.yoy;
  const margin  =ing.total>0?(resTotal/ing.total*100):0;

  let rows='';

  // ══ INGRESOS ══
  rows += divRowData(L('row_ing'), ing.monthly, ing.total, ing.ppto, ing.yoy, false);

  for(const sec of INC_SECS){
    const codes=details[sec]||{};
    const isOtros=sec==='00_2';
    const hasFci=isOtros&&fciInfo;
    const hasAcciones=isOtros&&accionesInfo;
    if(!Object.keys(codes).length&&!hasFci&&!hasAcciones) continue;

    const secM=new Array(12).fill(0);
    let secT=0, secP=0, secY=0;
    const acRows=[];

    for(const [code,info] of Object.entries(codes)){
      if(code===ACCIONES_CODE) continue;  // reclassified to Otros Ingresos
      for(let m=0;m<12;m++) secM[m]+=monthVal(info,m);
      const tot=accTotal(info);
      const p=hasPpto?pptoCodes(code,yearKey):0;
      const y=hasYoy?yoyVal(code,sec):0;
      secT+=tot; secP+=p; secY+=y;
      acRows.push(`<tr class="row-acc" data-grp="${dataId}-${sec}" data-code="${code}" onclick="showTxns('${code}','${info.name.replace(/'/g,"\\'")}','${yearKey}')">
        <td class="tc ind2">${info.name} <span style="color:#9ca3af;font-size:10px;font-weight:400">(${code})</span></td>
        ${mCells(info)}
        ${totCell(tot)}
        ${pptoVarCells(tot,p,false)}
        ${yoyCells(tot,y)}
      </tr>`);
    }
    // Inject Tenencia de Acciones into Otros Ingresos (same sign — it's a real income account)
    if(hasAcciones){
      const aTot=accTotal(accionesInfo);
      const aP=hasPpto?pptoCodes(ACCIONES_CODE,yearKey):0;
      const aY=hasYoy?yoyVal(ACCIONES_CODE,'00_1'):0;
      for(let m=0;m<12;m++) secM[m]+=monthVal(accionesInfo,m);
      secT+=aTot; secP+=aP; secY+=aY;
      acRows.push(`<tr class="row-acc" data-grp="${dataId}-${sec}" data-code="${ACCIONES_CODE}" onclick="showTxns('${ACCIONES_CODE}','${accionesInfo.name.replace(/'/g,"\\'")}','${yearKey}')">
        <td class="tc ind2">${accionesInfo.name} <span style="color:#9ca3af;font-size:10px;font-weight:400">(${ACCIONES_CODE})</span></td>
        ${mCells(accionesInfo)}
        ${totCell(aTot)}
        ${pptoVarCells(aTot,aP,false)}
        ${yoyCells(aTot,aY)}
      </tr>`);
    }
    // Inject FCI into Otros Ingresos (negated — stored as expense, displayed as income)
    if(hasFci){
      const fciTot=-accTotal(fciInfo);
      for(let m=0;m<12;m++) secM[m]+=-monthVal(fciInfo,m);
      secT+=fciTot;
      const fciDInfo={vals:fciInfo.vals?.map(v=>-v),vals_ars:fciInfo.vals_ars?.map(v=>-v)};
      acRows.push(`<tr class="row-acc" data-grp="${dataId}-${sec}" data-code="${FCI_CODE}" onclick="showTxns('${FCI_CODE}','${fciInfo.name.replace(/'/g,"\\'")}','${yearKey}')">
        <td class="tc ind2">${fciInfo.name} <span style="color:#9ca3af;font-size:10px;font-weight:400">(${FCI_CODE})</span></td>
        ${mCells(fciDInfo)}
        ${totCell(fciTot)}
        ${pptoVarCells(fciTot,0,false)}
        ${yoyCells(fciTot,0)}
      </tr>`);
    }

    const grpKey=dataId+'-'+sec;
    if(!(grpKey in grpState)) grpState[grpKey]=true;
    const secCol=grpState[grpKey];

    rows+=`<tr class="row-area" onclick="toggleGroup('${dataId}','${sec}')">
      <td class="tc ind1">
        <span class="grp-toggle" id="tog-${dataId}-${sec}">${secCol?'▶':'▼'}</span>${Ls(sec)}
      </td>
      ${mCellsArr(secM)}
      ${totCell(secT)}
      ${pptoVarCells(secT,secP,false)}
      ${yoyCells(secT,secY)}
    </tr>`;
    rows+=secCol ? acRows.map(r=>r.replace('class="row-acc"','class="row-acc" style="display:none"')).join('') : acRows.join('');
  }

  // Total Ingresos
  rows+=`<tr class="row-tot">
    <td class="tc ind0">${L('total_ing')}</td>
    ${mCellsArr(ing.monthly)}
    ${totCell(ing.total)}
    ${pptoVarCells(ing.total,ing.ppto,false)}
    ${yoyCells(ing.total,ing.yoy)}
  </tr>`;

  // ══ GASTOS ══
  rows += divRowData(L('row_gas'), gas.monthly, gas.total, gas.ppto, gas.yoy, true);

  for(const sec of gasSecs(dataId)){
    const codes=details[sec]||{};
    if(!Object.keys(codes).length) continue;

    const secM=new Array(12).fill(0);
    let secT=0, secP=0, secY=0;
    const acRows=[];

    for(const [code,info] of Object.entries(codes)){
      if(code===FCI_CODE) continue;  // reclassified to Otros Ingresos
      for(let m=0;m<12;m++) secM[m]+=monthVal(info,m);
      const tot=accTotal(info);
      const p=hasPpto?pptoCodes(code,yearKey):0;
      const y=hasYoy?yoyVal(code,sec):0;
      secT+=tot; secP+=p; secY+=y;
      acRows.push(`<tr class="row-acc" data-grp="${dataId}-${sec}" data-code="${code}" onclick="showTxns('${code}','${info.name.replace(/'/g,"\\'")}','${yearKey}')">
        <td class="tc ind2">${info.name} <span style="color:#9ca3af;font-size:10px;font-weight:400">(${code})</span></td>
        ${mCells(info)}
        ${totCell(tot)}
        ${pptoVarCells(tot,p,true)}
        ${yoyCells(tot,y)}
      </tr>`);
    }

    // Default collapsed on first load; preserve state on re-render
    const grpKey=dataId+'-'+sec;
    if(!(grpKey in grpState)) grpState[grpKey]=true;
    const secCol=grpState[grpKey];

    rows+=`<tr class="row-area" onclick="toggleGroup('${dataId}','${sec}')">
      <td class="tc ind1">
        <span class="grp-toggle" id="tog-${dataId}-${sec}">${secCol?'▶':'▼'}</span>${Ls(sec)}
      </td>
      ${mCellsArr(secM)}
      ${totCell(secT)}
      ${pptoVarCells(secT,secP,true)}
      ${yoyCells(secT,secY)}
    </tr>`;
    rows+=secCol ? acRows.map(r=>r.replace('class="row-acc"','class="row-acc" style="display:none"')).join('') : acRows.join('');
  }

  rows+=`<tr class="row-tot">
    <td class="tc ind0">${L('total_gas')}</td>
    ${mCellsArr(gas.monthly)}
    ${totCell(gas.total)}
    ${pptoVarCells(gas.total,gas.ppto,true)}
    ${yoyCells(gas.total,gas.yoy)}
  </tr>`;

  // ══ RESULTADO ══
  const def=resTotal<0;
  const resMCells=msList.map(m=>{const v=resMonthly[m]||0;return `<td class="${v>=0?'npos':'nneg'} num-total">${fmt(v,true)}</td>`;}).join('');
  rows+=`<tr class="row-res${def?' deficit':''}">
    <td class="tc ind0">${L('resultado')}</td>
    ${resMCells}
    <td class="${resTotal>=0?'npos':'nneg'} num-total">${fmt(resTotal,false)}</td>
    ${hasPpto?`<td class="num-ppto">${fmt(resPpto,false)}</td><td class="${(resTotal-resPpto)>=0?'vpos':'vneg'}">${(resTotal-resPpto>=0?'+':'')+fmt(resTotal-resPpto,false)}</td>`:''}
    ${hasYoy?`<td class="muted">${fmt(resYoy,false)}</td><td class="${(vpct(resTotal,resYoy)||0)>=0?'vpos':'vneg'}">${fvp(vpct(resTotal,resYoy))}</td>`:''}
  </tr>`;
  const marM=msList.map(m=>{const i=ing.monthly[m],r=resMonthly[m];if(!i)return`<td class="muted">—</td>`;const p=r/i*100;return`<td class="${p>=0?'npos':'nneg'}">${p.toFixed(1)}%</td>`;}).join('');
  const pptMar=ing.ppto>0?((ing.ppto-gas.ppto)/ing.ppto*100):null;
  rows+=`<tr class="row-mar">
    <td class="tc ind0">${L('margen')}</td>
    ${marM}
    <td class="${margin>=0?'npos':'nneg'}">${margin.toFixed(1)}%</td>
    ${hasPpto?`<td class="${pptMar!==null?(pptMar>=0?'npos':'nneg'):'muted'}">${pptMar!==null?pptMar.toFixed(1)+'%':'-'}</td><td></td>`:''}
    ${hasYoy?`<td></td><td></td>`:''}
  </tr>`;

  tbody.innerHTML=rows;
  _currentMsList=msList;
  buildAuditList();
  applyAuditFilter();

  // ── Sync top scrollbar ──
  const _wrap=document.getElementById(dataId+'-view-pl');
  const _top=document.getElementById(dataId+'-top-scroll');
  const _sizer=document.getElementById(dataId+'-scroll-sizer');
  if(_wrap&&_top&&_sizer){
    setTimeout(()=>{ _sizer.style.width=_wrap.scrollWidth+'px'; },0);
    _top.onscroll=()=>{ _wrap.scrollLeft=_top.scrollLeft; };
    _wrap.onscroll=()=>{ _top.scrollLeft=_wrap.scrollLeft; _sizer.style.width=_wrap.scrollWidth+'px'; };
  }

  // ── KPI cards ──
  const set=(id,v)=>{const e=document.getElementById(id);if(e)e.textContent=v;};
  set(dataId+'-kpi-ing', fmt(ing.total,false));
  set(dataId+'-kpi-gas', fmt(gas.total,false));
  set(dataId+'-kpi-res', fmt(resTotal,false));
  set(dataId+'-kpi-mar', margin.toFixed(1)+'%');
  const re=document.getElementById(dataId+'-kpi-res');
  if(re) re.className='kpi-val '+(resTotal>=0?'npos':'nneg');
  if(hasPpto&&ing.ppto>0){
    set(dataId+'-kpi-exec', pct(ing.total,ing.ppto));
    set(dataId+'-kpi-ing-sub','Ppto: '+fmt(ing.ppto,false));
    set(dataId+'-kpi-gas-sub','Ppto: '+fmt(gas.ppto,false));
    const vr=resTotal-resPpto;
    set(dataId+'-kpi-res-sub',(vr>=0?'+':'')+fmt(vr,false)+' vs ppto');
  }
  if(hasYoy&&ing.yoy>0){
    const yp=vpct(ing.total,ing.yoy);
    set(dataId+'-kpi-yoy', fvp(yp));
    const ye=document.getElementById(dataId+'-kpi-yoy');
    if(ye) ye.style.color=(yp>=0)?'#16a34a':'#dc2626';
  }
}

// ── Charts ────────────────────────────────────────────────────────────────────
// Center-text plugin: draws total in the donut hole
const _centerTextPlugin={
  id:'_centerText',
  beforeDraw(chart){
    const {ctx,chartArea,data}=chart;
    if(!chartArea||chart.config.type!=='doughnut') return;
    const cx=(chartArea.left+chartArea.right)/2;
    const cy=(chartArea.top+chartArea.bottom)/2;
    const tot=data.datasets[0].data.reduce((a,b)=>a+b,0);
    ctx.save();
    ctx.textAlign='center'; ctx.textBaseline='middle';
    ctx.font='600 9px Inter,sans-serif'; ctx.fillStyle='#94a3b8';
    ctx.fillText(L('total_gas'),cx,cy-9);
    ctx.font='bold 13px Inter,sans-serif'; ctx.fillStyle='#0f172a';
    ctx.fillText(fmt(tot,false),cx,cy+8);
    ctx.restore();
  }
};

const tOpts=()=>({
  backgroundColor:'#fff',titleColor:'#111827',bodyColor:'#374151',
  borderColor:'#e5e7eb',borderWidth:1,padding:10,cornerRadius:6,
  callbacks:{label:c=>(c.dataset?.label||c.label)+': '+fmt(c.parsed?.y??c.parsed)}
});
function destroyCharts(id){
  ['bar','donut','line'].forEach(t=>{if(charts[id+'-'+t]){charts[id+'-'+t].destroy();delete charts[id+'-'+t];}});
}
function buildCharts(dataId){
  destroyCharts(dataId);
  const d=DATA[dataId]; if(!d) return;
  const yearKey=dataId.includes('2026')?'2026':'2025';
  const rates=DATA.rates?.[yearKey]||[];
  const isARS=curCur==='ars';
  const msList=ms(), lbls=msList.map(i=>LANGS[curLang].months[i]);
  const det=d.details||{};

  // Build monthly arrays from details
  const ingM=new Array(12).fill(0), gasM=new Array(12).fill(0);
  for(const [sec,codes] of Object.entries(det)){
    for(const info of Object.values(codes)){
      const arr=isARS?info.vals_ars:info.vals;
      for(let m=0;m<12;m++){
        if(INC_SECS.includes(sec)) ingM[m]+=(arr?.[m]||0);
        else                        gasM[m]+=(arr?.[m]||0);
      }
    }
  }
  const ingR=msList.map(i=>ingM[i]), gasR=msList.map(i=>gasM[i]);
  const ingP=msList.map(i=>isARS?(d.ingresos?.ppto?.[i]||0)*(rates[i]||1500):(d.ingresos?.ppto?.[i]||0));
  const gasP=msList.map(i=>isARS?(d.gastos?.ppto?.[i]||0)*(rates[i]||1500):(d.gastos?.ppto?.[i]||0));
  const hasR=ingR.some(v=>v>0);
  const axO={grid:{color:'rgba(0,0,0,0.05)'},ticks:{callback:v=>fmt(v)}};

  const cb=document.getElementById(dataId+'-bar')?.getContext('2d');
  if(cb){
    const ds=[];
    if(hasR){ ds.push({label:L('chart_ing_real'),data:ingR,backgroundColor:'#2563eb',borderRadius:3});
              ds.push({label:L('chart_gas_real'),data:gasR,backgroundColor:'#dc2626',borderRadius:3}); }
    if(ingP.some(v=>v>0)){
      ds.push({label:L('chart_ing_ppto'),data:ingP,backgroundColor:hasR?'rgba(37,99,235,.2)':'#2563eb',borderRadius:3});
      ds.push({label:L('chart_gas_ppto'),data:gasP,backgroundColor:hasR?'rgba(220,38,38,.2)':'rgba(220,38,38,.7)',borderRadius:3});
    }
    charts[dataId+'-bar']=new Chart(cb,{type:'bar',data:{labels:lbls,datasets:ds},
      options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'top'},tooltip:tOpts()},
        scales:{x:{grid:{display:false}},y:axO}}});
  }
  const cd=document.getElementById(dataId+'-donut')?.getContext('2d');
  if(cd){
    const arR=gasSecs(dataId).map(sec=>Object.values(det[sec]||{}).reduce((a,info)=>{
      const arr=isARS?info.vals_ars:info.vals;
      return a+msList.reduce((b,m)=>b+(arr?.[m]||0),0);
    },0));
    const donutTotal=arR.reduce((a,b)=>a+b,0);
    const _cdl=typeof ChartDataLabels!=='undefined'?ChartDataLabels:null;
    charts[dataId+'-donut']=new Chart(cd,{
      type:'doughnut',
      plugins:_cdl?[_cdl,_centerTextPlugin]:[_centerTextPlugin],
      data:{
        labels:areaLbls(dataId),
        datasets:[{
          data:arR,
          backgroundColor:areaCols(dataId),
          borderWidth:3,borderColor:'#fff',hoverOffset:8,hoverBorderWidth:3
        }]
      },
      options:{
        responsive:true,maintainAspectRatio:false,cutout:'62%',
        animation:{animateRotate:true,animateScale:true},
        plugins:{
          legend:{
            position:'right',
            labels:{font:{size:11,family:'Inter,sans-serif'},padding:12,boxWidth:12,boxHeight:12,color:'#374151',
              generateLabels(chart){
                return chart.data.labels.map((lbl,i)=>{
                  const v=chart.data.datasets[0].data[i];
                  const pct=donutTotal>0?(v/donutTotal*100).toFixed(1):'0';
                  return {text:lbl+' '+pct+'%',fillStyle:chart.data.datasets[0].backgroundColor[i],
                    hidden:false,index:i,strokeStyle:'#fff',lineWidth:2};
                });
              }
            }
          },
          tooltip:{
            backgroundColor:'#fff',titleColor:'#111827',bodyColor:'#374151',
            borderColor:'#e5e7eb',borderWidth:1,padding:10,cornerRadius:6,
            callbacks:{label:c=>{
              const pct=donutTotal>0?(c.parsed/donutTotal*100).toFixed(1):'0';
              return ' '+c.label+': '+fmt(c.parsed)+' ('+pct+'%)';
            }}
          },
          datalabels:_cdl?{
            color:'#fff',
            font:{size:10,weight:'bold',family:'Inter,sans-serif'},
            textShadowBlur:4,textShadowColor:'rgba(0,0,0,.35)',
            anchor:'center',align:'center',
            formatter:(value)=>{
              if(!donutTotal) return '';
              const pct=value/donutTotal*100;
              return pct<5?'':pct.toFixed(1)+'%';
            },
            display:'auto'
          }:false
        }
      }
    });
  }
  const cl=document.getElementById(dataId+'-line')?.getContext('2d');
  if(cl){
    const resR=msList.map((_,i)=>ingR[i]-gasR[i]);
    const resP=msList.map((_,i)=>ingP[i]-gasP[i]);
    // Ventas de Licencia Cloud: account 4.1.1/01/01
    let licVals=new Array(12).fill(0);
    for(const codes of Object.values(det)){
      if(codes['4.1.1/01/01']){
        const arr=isARS?codes['4.1.1/01/01'].vals_ars:codes['4.1.1/01/01'].vals;
        if(arr) licVals=arr;
        break;
      }
    }
    const licData=msList.map(i=>licVals[i]||0);
    const ds2=[];
    if(hasR) ds2.push({label:L('chart_res_real'),data:resR,borderColor:'#2563eb',borderWidth:2,tension:.4,pointRadius:3,fill:false});
    if(resP.some(v=>v!==0)) ds2.push({label:L('chart_res_ppto'),data:resP,borderColor:'#0891b2',borderDash:hasR?[4,4]:[],borderWidth:2,tension:.4,pointRadius:3,fill:false});
    if(licData.some(v=>v!==0)) ds2.push({label:L('chart_lic'),data:licData,borderColor:'#16a34a',borderWidth:2,tension:.4,pointRadius:3,pointBackgroundColor:'#16a34a',fill:false});
    if(hasR) ds2.push({label:L('chart_gas_op'),data:gasR,borderColor:'#dc2626',borderWidth:2,tension:.4,pointRadius:3,pointBackgroundColor:'#dc2626',fill:false});
    charts[dataId+'-line']=new Chart(cl,{type:'line',data:{labels:lbls,datasets:ds2},
      options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'top'},tooltip:tOpts()},
        scales:{x:{grid:{display:false}},y:axO}}});
  }
}

// ── View toggle ───────────────────────────────────────────────────────────────
function setPLView(key,mode){
  document.getElementById(key+'-view-pl').style.display    =mode==='pl'?'':'none';
  document.getElementById(key+'-top-scroll').style.display =mode==='pl'?'':'none';
  document.getElementById(key+'-view-charts').style.display=mode==='charts'?'':'none';
  document.querySelectorAll(`#${key}-view-btns .btn-view`).forEach(b=>b.classList.remove('active'));
  const btn=document.querySelector(`#${key}-view-btns .btn-view:${mode==='pl'?'first':'last'}-child`);
  if(btn) btn.classList.add('active');
  if(mode==='charts') buildCharts(activeTab==='yr2025'?activeSub25:activeSub);
}

// ── Consolidado Holding ───────────────────────────────────────────────────────
const ENTITIES = {
  AR:{name:'Ases Consulting SA',            flag:'ar', full:'Ases Consulting S.A.'},
  MX:{name:'Data Quality Mexico SAPI de CV',flag:'mx', full:'Data Quality México SAPI de CV'},
  US:{name:'Data Quality USA LLC',          flag:'us', full:'Data Quality USA LLC'},
};

function _consCountryData(key){
  const d=DATA[key];
  if(!d||!d.details) return {ing:new Array(12).fill(0),gas:new Array(12).fill(0)};
  const details=d.details;
  const FCI='4.2.1/05/11';
  const gsecs=key.startsWith('mx')?MX_GAS_SECS:key.startsWith('eeuu')?EEUU_GAS_SECS:GAS_SECS;
  function arrUSD(secs,excl=new Set()){
    const a=new Array(12).fill(0);
    for(const sec of secs)
      for(const [code,info] of Object.entries(details[sec]||{}))
        if(!excl.has(code))
          for(let m=0;m<12;m++) a[m]+=(info.vals?.[m]||0);
    return a;
  }
  let fciInfo=null;
  for(const codes of Object.values(details)){ if(codes[FCI]){fciInfo=codes[FCI];break;} }
  const ing=arrUSD(INC_SECS);
  if(fciInfo) for(let m=0;m<12;m++) ing[m]-=(fciInfo.vals?.[m]||0);
  const gas=arrUSD(gsecs, fciInfo?new Set([FCI]):new Set());
  return {ing,gas};
}

function buildConsolidado(yr){
  // yr = '25' or '26'
  const year='20'+yr;
  const countries=['AR','MX','US'];
  const keys={AR:'arg'+year, MX:'mx'+year, US:'eeuu'+year};
  const mo=LANGS[curLang].months;
  const moL=LANGS[curLang].months_long;
  const msList=ms();

  const cdata={};
  for(const c of countries) cdata[c]=_consCountryData(keys[c]);

  const addArr=(a,b)=>a.map((v,i)=>v+(b[i]||0));
  const ingTotalArr=countries.reduce((acc,c)=>addArr(acc,cdata[c].ing),new Array(12).fill(0));
  const gasTotalArr=countries.reduce((acc,c)=>addArr(acc,cdata[c].gas),new Array(12).fill(0));
  const resTotalArr=ingTotalArr.map((v,m)=>v-gasTotalArr[m]);

  const sp=arr=>msList.reduce((a,m)=>a+(arr[m]||0),0);
  const ingTot=sp(ingTotalArr), gasTot=sp(gasTotalArr);
  const resTot=ingTot-gasTot;
  const margin=ingTot>0?(resTot/ingTot*100):0;

  const fU=v=>{const a=Math.abs(v),s=v<0?'-':'';return s+'USD '+Math.round(a).toLocaleString('es-AR');};
  const fUC=v=>{if(!v)return '—';const a=Math.abs(v),s=v<0?'-':'';const n=a>=1e6?(a/1e6).toFixed(1)+'M':a>=1000?(a/1000).toFixed(0)+'K':Math.round(a).toString();return s+'$'+n;};
  const pctOf=(v,t)=>t?((v/t*100).toFixed(1)+'%'):'—';
  const kpiCol=v=>v>=0?'#16a34a':'#dc2626';

  const thC=msList.map(m=>`<th>${mo[m]}</th>`).join('');
  const numR=(arr,cls='')=>msList.map(m=>{const v=arr[m]||0;return `<td class="${cls}${v<0?' cons-neg':''}">${fUC(v)}</td>`;}).join('');
  const totC=(v,cls='')=>`<td class="cons-tot ${cls}${v<0?' cons-neg':''}">${fU(v)}</td>`;
  const pctR=(num,den)=>msList.map(m=>{const n=num[m]||0,d=den[m]||0;return `<td class="cons-pct">${d?(n/d*100).toFixed(1)+'%':'—'}</td>`;}).join('');

  let rows='';
  // INGRESOS
  rows+=`<tr class="cons-hdr cons-hdr-ing"><td colspan="2">TOTAL INGRESOS</td>${numR(ingTotalArr,'cons-b')}${totC(ingTot,'cons-b')}</tr>`;
  for(const c of countries){
    const arr=cdata[c].ing,t=sp(arr);
    rows+=`<tr class="cons-sub"><td class="cons-flag"><img src="https://flagcdn.com/w20/${ENTITIES[c].flag}.png" height="11" style="vertical-align:middle;border-radius:2px;margin-right:5px">${ENTITIES[c].name}</td><td class="cons-pct">${pctOf(t,ingTot)}</td>${numR(arr)}${totC(t)}</tr>`;
  }
  // GASTOS
  rows+=`<tr class="cons-sep"><td colspan="${2+msList.length+1}"></td></tr>`;
  rows+=`<tr class="cons-hdr cons-hdr-gas"><td colspan="2">TOTAL GASTOS OPERATIVOS</td>${numR(gasTotalArr,'cons-b')}${totC(gasTot,'cons-b')}</tr>`;
  for(const c of countries){
    const arr=cdata[c].gas,t=sp(arr);
    rows+=`<tr class="cons-sub"><td class="cons-flag"><img src="https://flagcdn.com/w20/${ENTITIES[c].flag}.png" height="11" style="vertical-align:middle;border-radius:2px;margin-right:5px">${ENTITIES[c].name}</td><td class="cons-pct">${pctOf(t,gasTot)}</td>${numR(arr)}${totC(t)}</tr>`;
  }
  // RESULTADO
  rows+=`<tr class="cons-sep"><td colspan="${2+msList.length+1}"></td></tr>`;
  rows+=`<tr class="cons-hdr cons-hdr-res${resTot<0?' cons-neg':''}"><td colspan="2">RESULTADO NETO</td>${numR(resTotalArr,'cons-b cons-res')}${totC(resTot,'cons-res')}</tr>`;
  for(const c of countries){
    const r=cdata[c].ing.map((v,m)=>v-(cdata[c].gas[m]||0)),t=sp(r);
    rows+=`<tr class="cons-sub"><td class="cons-flag"><img src="https://flagcdn.com/w20/${ENTITIES[c].flag}.png" height="11" style="vertical-align:middle;border-radius:2px;margin-right:5px">${ENTITIES[c].name}</td><td class="cons-pct${t<0?' cons-neg':''}">${t>0?'+':''} ${fU(t)}</td>${numR(r,'cons-res')}${totC(t,'cons-res')}</tr>`;
  }
  rows+=`<tr class="cons-margin"><td colspan="2" style="font-style:italic;color:#475569;padding-left:22px!important;font-size:12px">Margen operativo</td>${pctR(resTotalArr,ingTotalArr)}<td class="cons-tot cons-pct">${margin.toFixed(1)}%</td></tr>`;

  const periodFrom=moL[fState.from], periodTo=moL[fState.to];
  const periodLabel=fState.from===0&&fState.to===11?'Año completo':`${periodFrom} – ${periodTo}`;

  const container=document.getElementById('tab-consolidado'+yr);
  if(!container) return;
  container.innerHTML=`<div>
    <div style="display:flex;gap:10px;padding:12px 16px;background:#f8fafc;border-bottom:1px solid #e5e7eb;flex-wrap:wrap">
      <div class="cons-kpi cons-kpi-ing"><div class="cons-kpi-lbl">Total Ingresos</div><div class="cons-kpi-val">${fU(ingTot)}</div><div class="cons-kpi-sub">${periodLabel} ${year}</div></div>
      <div class="cons-kpi cons-kpi-gas"><div class="cons-kpi-lbl">Total Gastos</div><div class="cons-kpi-val">${fU(gasTot)}</div><div class="cons-kpi-sub">${periodLabel} ${year}</div></div>
      <div class="cons-kpi"><div class="cons-kpi-lbl">Resultado Neto</div><div class="cons-kpi-val" style="color:${kpiCol(resTot)}">${fU(resTot)}</div><div class="cons-kpi-sub">${periodLabel} ${year}</div></div>
      <div class="cons-kpi"><div class="cons-kpi-lbl">Margen Operativo</div><div class="cons-kpi-val" style="color:${kpiCol(margin)}">${margin.toFixed(1)}%</div><div class="cons-kpi-sub">Resultado / Ingresos</div></div>
      <div class="cons-kpi" style="flex:0.35"><div class="cons-kpi-lbl">Moneda</div><div class="cons-kpi-val" style="color:#2563eb;font-size:22px">USD</div><div class="cons-kpi-sub">Dólares</div></div>
    </div>
    <div style="display:flex;align-items:center;justify-content:space-between;padding:8px 16px;border-bottom:1px solid #e5e7eb;background:#fff">
      <span style="font-size:15px;font-weight:700;color:#1e293b">🏢 Merlin Data Quality Holding — Consolidado ${year}</span>
      <button onclick="exportPDFConsolidado('${yr}')" style="padding:4px 13px;border-radius:6px;font-size:13px;font-weight:700;cursor:pointer;border:1px solid #2563eb;background:#eff6ff;color:#2563eb" onmouseover="this.style.background='#2563eb';this.style.color='#fff'" onmouseout="this.style.background='#eff6ff';this.style.color='#2563eb'">⬇ PDF Holding</button>
    </div>
    <div style="overflow-x:auto">
      <table class="cons-table">
        <thead><tr><th style="text-align:left;min-width:230px">Entidad</th><th style="text-align:center;min-width:60px">% Total</th>${thC}<th style="text-align:right;min-width:120px">Total</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>
    </div>
  </div>`;
}

function exportPDFConsolidado(yr){
  const year='20'+yr;
  const countries=['AR','MX','US'];
  const keys={AR:'arg'+year, MX:'mx'+year, US:'eeuu'+year};
  const mo=LANGS[curLang].months;
  const moL=LANGS[curLang].months_long;
  const msList=ms();

  const cdata={};
  for(const c of countries) cdata[c]=_consCountryData(keys[c]);

  const addArr=(a,b)=>a.map((v,i)=>v+(b[i]||0));
  const ingTotalArr=countries.reduce((acc,c)=>addArr(acc,cdata[c].ing),new Array(12).fill(0));
  const gasTotalArr=countries.reduce((acc,c)=>addArr(acc,cdata[c].gas),new Array(12).fill(0));
  const resTotalArr=ingTotalArr.map((v,m)=>v-gasTotalArr[m]);

  const sp=arr=>msList.reduce((a,m)=>a+(arr[m]||0),0);
  const ingTot=sp(ingTotalArr), gasTot=sp(gasTotalArr);
  const resTot=ingTot-gasTot;
  const margin=ingTot>0?(resTot/ingTot*100):0;

  const fU=v=>{const a=Math.abs(v),s=v<0?'-':'';return s+'USD '+Math.round(a).toLocaleString('es-AR');};
  const fUC=v=>{if(!v)return '—';const a=Math.abs(v),s=v<0?'-':'';const n=a>=1e6?(a/1e6).toFixed(1)+'M':a>=1000?(a/1000).toFixed(0)+'K':Math.round(a).toString();return s+'$'+n;};
  const pctOf=(v,t)=>t?((v/t*100).toFixed(1)+'%'):'—';
  const today=new Date().toLocaleDateString('es-AR',{day:'2-digit',month:'long',year:'numeric'});
  const periodFrom=moL[fState.from], periodTo=moL[fState.to];
  const periodLabel=fState.from===0&&fState.to===11?'Año completo':`${periodFrom} – ${periodTo}`;
  const kpiCol=v=>v>=0?'#16a34a':'#dc2626';

  const thC=msList.map(m=>`<th>${mo[m]}</th>`).join('');
  const numR=(arr,cls='')=>msList.map(m=>{const v=arr[m]||0;return `<td class="${cls}${v<0?' neg':''}">${fUC(v)}</td>`;}).join('');
  const totC=(v,cls='')=>`<td class="tot ${cls}${v<0?' neg':''}">${fU(v)}</td>`;
  const pctR=(num,den)=>msList.map(m=>{const n=num[m]||0,d=den[m]||0;return `<td class="pct">${d?(n/d*100).toFixed(1)+'%':'—'}</td>`;}).join('');

  let rows='';
  rows+=`<tr class="hdr-ing"><td colspan="2">TOTAL INGRESOS</td>${numR(ingTotalArr,'b')}${totC(ingTot,'b')}</tr>`;
  for(const c of countries){
    const arr=cdata[c].ing,t=sp(arr);
    rows+=`<tr class="sub"><td class="ind">${ENTITIES[c].full}</td><td class="pct">${pctOf(t,ingTot)}</td>${numR(arr)}${totC(t)}</tr>`;
  }
  rows+=`<tr class="sep"><td colspan="${2+msList.length+1}"></td></tr>`;
  rows+=`<tr class="hdr-gas"><td colspan="2">TOTAL GASTOS OPERATIVOS</td>${numR(gasTotalArr,'b')}${totC(gasTot,'b')}</tr>`;
  for(const c of countries){
    const arr=cdata[c].gas,t=sp(arr);
    rows+=`<tr class="sub"><td class="ind">${ENTITIES[c].full}</td><td class="pct">${pctOf(t,gasTot)}</td>${numR(arr)}${totC(t)}</tr>`;
  }
  rows+=`<tr class="sep"><td colspan="${2+msList.length+1}"></td></tr>`;
  rows+=`<tr class="hdr-res${resTot<0?' neg':''}"><td colspan="2">RESULTADO NETO</td>${numR(resTotalArr,'b res')}${totC(resTot,'b res')}</tr>`;
  for(const c of countries){
    const r=cdata[c].ing.map((v,m)=>v-(cdata[c].gas[m]||0)),t=sp(r);
    rows+=`<tr class="sub"><td class="ind">${ENTITIES[c].full}</td><td class="pct${t<0?' neg':''}">${fU(t)}</td>${numR(r,'res')}${totC(t,'res')}</tr>`;
  }
  rows+=`<tr class="margin"><td colspan="2" style="font-style:italic;color:#475569;padding-left:22px">Margen operativo</td>${pctR(resTotalArr,ingTotalArr)}<td class="tot pct">${margin.toFixed(1)}%</td></tr>`;

  const html=`<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">
<title>Merlin Data Quality Holding — Consolidado ${year}</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
@page{size:A4 landscape;margin:1.5cm 1.8cm}
body{font-family:'Segoe UI',Arial,sans-serif;font-size:9pt;color:#111827;background:#fff}
.hdr{background:linear-gradient(135deg,#064e3b,#065f46,#047857);color:#fff;padding:20px 26px 16px;margin-bottom:16px;border-radius:4px;display:flex;justify-content:space-between;align-items:flex-start}
.hdr h1{font-size:16pt;font-weight:800;margin-bottom:3px}.hdr .sub{font-size:9.5pt;opacity:.85}
.hdr .meta{font-size:8pt;opacity:.7;margin-top:7px}.hdr .brand{text-align:right;font-size:8pt;opacity:.75}
.hdr .brand strong{font-size:12pt;font-weight:800;display:block}
.entities{margin-bottom:14px;display:flex;gap:8px}
.entity{flex:1;border:1.5px solid #e2e8f0;border-radius:7px;padding:8px 12px;background:#f8fafc}
.entity .elbl{font-size:7pt;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:.5px;margin-bottom:2px}
.entity .eval{font-size:9pt;font-weight:700;color:#1e293b}
.entity .esub{font-size:7pt;color:#94a3b8}
.kpi-row{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-bottom:14px}
.kpi{border:1.5px solid #e2e8f0;border-radius:7px;padding:9px 12px;background:#f8fafc}
.kpi .lbl{font-size:7pt;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:.5px;margin-bottom:2px}
.kpi .val{font-size:13pt;font-weight:800}.kpi .sub{font-size:7pt;color:#94a3b8;margin-top:2px}
table{width:100%;border-collapse:collapse;font-size:8pt}
thead th{background:#064e3b;color:#fff;padding:6px 8px;text-align:right;font-weight:700;font-size:7.5pt;white-space:nowrap}
thead th:first-child{text-align:left;width:180px}
tbody tr td{padding:4px 8px;text-align:right;border-bottom:1px solid #f1f5f9;white-space:nowrap}
tbody tr td:first-child{text-align:left;font-weight:500}
.hdr-ing td{background:#dbeafe;font-weight:800;font-size:8.5pt;color:#1e3a8a;border-top:2px solid #2563eb}
.hdr-gas td{background:#fee2e2;font-weight:800;font-size:8.5pt;color:#991b1b;border-top:2px solid #dc2626}
.hdr-res td{background:#f0fdf4;font-weight:800;font-size:8.5pt;color:#166534;border-top:2.5px solid #16a34a}
.hdr-res.neg td{background:#fef2f2;color:#991b1b;border-top-color:#dc2626}
.sub td{background:#f8fafc;font-size:7.5pt}.ind{padding-left:18px!important}
.b{font-weight:700}.neg{color:#dc2626}.res{font-weight:700}
.tot{font-weight:700;background:#f1f5f9!important;border-left:1px solid #cbd5e1}
.pct{font-style:italic;color:#64748b}.sep td{height:4px;background:#fff;border:none}
.margin td{background:#f8fafc;font-size:7.5pt;font-style:italic;color:#475569}
.footer{margin-top:12px;font-size:7pt;color:#94a3b8;border-top:1px solid #e2e8f0;padding-top:5px;display:flex;justify-content:space-between}
@media print{body{-webkit-print-color-adjust:exact;print-color-adjust:exact}.hdr{-webkit-print-color-adjust:exact}}
</style></head><body>
<div class="hdr">
  <div>
    <div class="sub">Estado de Resultados Consolidado — ${periodLabel} ${year}</div>
    <h1>Merlin Data Quality Holding</h1>
    <div class="meta">Moneda: USD (dólares estadounidenses) &nbsp;|&nbsp; Todas las cifras en dólares</div>
  </div>
  <div class="brand"><strong>Merlin</strong>Data Quality</div>
</div>
<div class="entities">
  <div class="entity"><div class="elbl">🇦🇷 Argentina</div><div class="eval">Ases Consulting S.A.</div><div class="esub">Buenos Aires, Argentina</div></div>
  <div class="entity"><div class="elbl">🇲🇽 México</div><div class="eval">Data Quality México SAPI de CV</div><div class="esub">México</div></div>
  <div class="entity"><div class="elbl">🇺🇸 Estados Unidos</div><div class="eval">Data Quality USA LLC</div><div class="esub">United States</div></div>
</div>
<div class="kpi-row">
  <div class="kpi"><div class="lbl">Total Ingresos</div><div class="val" style="color:#1d4ed8">${fU(ingTot)}</div><div class="sub">${periodLabel} ${year}</div></div>
  <div class="kpi"><div class="lbl">Total Gastos</div><div class="val" style="color:#dc2626">${fU(gasTot)}</div><div class="sub">${periodLabel} ${year}</div></div>
  <div class="kpi"><div class="lbl">Resultado Neto</div><div class="val" style="color:${kpiCol(resTot)}">${fU(resTot)}</div><div class="sub">${periodLabel} ${year}</div></div>
  <div class="kpi"><div class="lbl">Margen Operativo</div><div class="val" style="color:${kpiCol(margin)}">${margin.toFixed(1)}%</div><div class="sub">Resultado / Ingresos</div></div>
</div>
<table>
  <thead><tr><th>Entidad</th><th style="text-align:center">% Total</th>${thC}<th>Total</th></tr></thead>
  <tbody>${rows}</tbody>
</table>
<div class="footer">
  <span>Merlin Data Quality Holding — Documento confidencial para uso exclusivo de directivos</span>
  <span>Generado el ${today}</span>
</div>
</body></html>`;

  const w=window.open('','_blank','width=1100,height=780');
  if(w){ w.document.write(html); w.document.close(); setTimeout(()=>w.print(),400); }
  else alert('Habilitá las ventanas emergentes en el navegador para generar el PDF.');
}

// ── PDF Export ────────────────────────────────────────────────────────────────
function exportPDF(key){
  const d=DATA[key];
  if(!d||!d.details){ alert('Sin datos cargados para este período.'); return; }

  const yearKey = key.includes('2026')?'2026':'2025';
  const details = d.details||{};
  const msList  = ms();
  const mo      = LANGS[curLang].months;
  const moLong  = LANGS[curLang].months_long;
  const FCI_CODE='4.2.1/05/11';

  // Helpers
  const sum = arr => msList.reduce((a,m)=>a+(arr[m]||0),0);
  const pctStr = (v,base) => (base&&Math.abs(base)>1) ? ((v/base*100).toFixed(1)+'%') : '-';
  const fN = v => {
    const a=Math.abs(v), s=v<0?'-':'';
    return curCur==='ars' ? s+'$ '+Math.round(a).toLocaleString('es-AR')
                          : s+'USD '+Math.round(a).toLocaleString('es-AR');
  };
  const fC = v => {
    if(v===0) return '—';
    const a=Math.abs(v), s=v<0?'-':'';
    const n = a>=1000000 ? (a/1000000).toFixed(1)+'M' : a>=1000 ? (a/1000).toFixed(0)+'K' : Math.round(a).toString();
    return curCur==='ars' ? s+'$'+n : s+'$'+n;
  };

  // Section monthly arrays
  function secArr(secs, excl=new Set()){
    const arr=new Array(12).fill(0);
    for(const sec of secs)
      for(const [code,info] of Object.entries(details[sec]||{}))
        if(!excl.has(code))
          for(let m=0;m<12;m++) arr[m]+=(curCur==='ars'?(info.vals_ars?.[m]||0):(info.vals?.[m]||0));
    return arr;
  }

  let fciInfo=null;
  for(const codes of Object.values(details)){ if(codes[FCI_CODE]){fciInfo=codes[FCI_CODE];break;} }

  const ingArr = secArr(INC_SECS);
  if(fciInfo) for(let m=0;m<12;m++) ingArr[m]-=(curCur==='ars'?(fciInfo.vals_ars?.[m]||0):(fciInfo.vals?.[m]||0));
  const gasArr = secArr(gasSecs(key), new Set([FCI_CODE]));
  const resArr = ingArr.map((v,m)=>v-gasArr[m]);
  const ingTot=sum(ingArr), gasTot=sum(gasArr), resTot=sum(resArr);
  const margin=ingTot>0?(resTot/ingTot*100):0;

  // Per-section arrays
  const gasSecArrs={};
  for(const sec of gasSecs(key)){
    gasSecArrs[sec]=secArr([sec], new Set([FCI_CODE]));
  }
  const ingSecArrs={};
  for(const sec of INC_SECS){
    ingSecArrs[sec]=secArr([sec]);
  }
  if(fciInfo && ingSecArrs['00_2'])
    for(let m=0;m<12;m++) ingSecArrs['00_2'][m]-=(curCur==='ars'?(fciInfo.vals_ars?.[m]||0):(fciInfo.vals?.[m]||0));

  // Labels
  const tabTitles={arg2025:'Argentina — Estado de Resultados 2025',arg2026:'Argentina — Estado de Resultados 2026',
    mx2025:'México — Estado de Resultados 2025',mx2026:'México — Estado de Resultados 2026',
    eeuu2025:'EEUU — Estado de Resultados 2025',eeuu2026:'EEUU — Estado de Resultados 2026'};
  const flagMap={arg:'🇦🇷',mx:'🇲🇽',eeuu:'🇺🇸'};
  const countryKey=key.replace(/\d/g,'').replace(/20/g,'');
  const flag=Object.entries(flagMap).find(([k])=>key.startsWith(k))?.[1]||'';
  const periodFrom=moLong[fState.from], periodTo=moLong[fState.to];
  const periodLabel=fState.from===0&&fState.to===11?'Año completo':`${periodFrom} – ${periodTo}`;
  const curLabel=curCur==='ars'?'ARS':'USD';
  const today=new Date().toLocaleDateString('es-AR',{day:'2-digit',month:'long',year:'numeric'});

  // Table row helpers
  const thCells=msList.map(m=>`<th>${mo[m]}</th>`).join('');
  const numCells=(arr,cls='')=>msList.map(m=>{const v=arr[m]||0;return `<td class="${cls}${v<0?' neg':''}">${fC(v)}</td>`;}).join('');
  const totCell=(v,cls='')=>`<td class="tot${v<0?' neg':''} ${cls}">${fN(v)}</td>`;
  const pctCells=(numArr,denArr)=>msList.map(m=>{
    const n=numArr[m]||0,den=denArr[m]||0;
    const p=den?((n/den)*100):null;
    return `<td class="pct">${p!==null?(p.toFixed(1)+'%'):'—'}</td>`;
  }).join('');

  // Rows HTML
  let rows='';
  // ── INGRESOS ──
  rows+=`<tr class="sec-head"><td>TOTAL INGRESOS</td>${numCells(ingArr,'bold')}${totCell(ingTot,'bold')}</tr>`;
  for(const sec of INC_SECS){
    const arr=ingSecArrs[sec];
    const t=sum(arr);
    if(!t&&msList.every(m=>!(arr[m]||0))) continue;
    rows+=`<tr class="sub-sec"><td class="ind">↳ ${L('sec_'+sec)}</td>${numCells(arr)}${totCell(t)}</tr>`;
  }
  // ── GASTOS ──
  rows+=`<tr class="sec-sep"><td colspan="${2+msList.length}"></td></tr>`;
  rows+=`<tr class="sec-head gas"><td>TOTAL GASTOS OPERATIVOS</td>${numCells(gasArr,'bold')}${totCell(gasTot,'bold')}</tr>`;
  for(const sec of gasSecs(key)){
    const arr=gasSecArrs[sec];
    const t=sum(arr);
    if(!t&&msList.every(m=>!(arr[m]||0))) continue;
    rows+=`<tr class="sub-sec"><td class="ind">↳ ${L('sec_'+sec)}</td>${numCells(arr)}${totCell(t)}</tr>`;
  }
  // ── RESULTADO ──
  rows+=`<tr class="sec-sep"><td colspan="${2+msList.length}"></td></tr>`;
  rows+=`<tr class="res-row${resTot<0?' neg':''}"><td>RESULTADO NETO</td>${numCells(resArr,'res')}${totCell(resTot,'res')}</tr>`;
  rows+=`<tr class="margin-row"><td class="ind">Margen operativo</td>${pctCells(resArr,ingArr)}<td class="pct tot">${margin.toFixed(1)}%</td></tr>`;

  const kpiColor=(v,inv=false)=>v===0?'#475569':((v>0)!==inv)?'#16a34a':'#dc2626';
  const html=`<!DOCTYPE html><html lang="es"><head><meta charset="UTF-8">
<title>Reporte P&L — ${tabTitles[key]||key}</title>
<style>
*{box-sizing:border-box;margin:0;padding:0}
@page{size:A4 landscape;margin:1.5cm 1.8cm}
body{font-family:'Segoe UI',Arial,sans-serif;font-size:9pt;color:#111827;background:#fff}
.cover-header{background:linear-gradient(135deg,#1e3a8a,#2563eb,#4f86f7);color:#fff;padding:22px 28px 18px;margin-bottom:20px;border-radius:4px;display:flex;justify-content:space-between;align-items:flex-start}
.cover-header h1{font-size:17pt;font-weight:800;letter-spacing:-.3px;margin-bottom:4px}
.cover-header .sub{font-size:10pt;opacity:.85;font-weight:500}
.cover-header .meta{font-size:8pt;opacity:.7;margin-top:8px}
.brand{font-size:9pt;opacity:.75;text-align:right}
.brand strong{font-size:12pt;font-weight:800;display:block;letter-spacing:.3px}
.kpi-row{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin-bottom:18px}
.kpi{border:1.5px solid #e2e8f0;border-radius:8px;padding:10px 14px;background:#f8fafc}
.kpi .lbl{font-size:7.5pt;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:.5px;margin-bottom:3px}
.kpi .val{font-size:14pt;font-weight:800}
.kpi .sub{font-size:7.5pt;color:#94a3b8;margin-top:2px}
table{width:100%;border-collapse:collapse;font-size:8pt}
thead th{background:#1e3a8a;color:#fff;padding:6px 8px;text-align:right;font-weight:700;font-size:7.5pt;white-space:nowrap}
thead th:first-child{text-align:left;width:200px}
tbody tr td{padding:4px 8px;text-align:right;border-bottom:1px solid #f1f5f9;white-space:nowrap}
tbody tr td:first-child{text-align:left;font-weight:500}
.sec-head td{background:#dbeafe;font-weight:800;font-size:8.5pt;color:#1e3a8a;border-top:2px solid #2563eb;border-bottom:1px solid #93c5fd}
.sec-head.gas td{background:#fee2e2;color:#991b1b;border-top:2px solid #dc2626;border-bottom:1px solid #fca5a5}
.sub-sec td{background:#f8fafc;font-size:7.5pt;color:#374151}
.ind{padding-left:20px!important}
.bold{font-weight:700}
.neg{color:#dc2626}
.tot{font-weight:700;background:#f1f5f9!important;border-left:1px solid #cbd5e1}
.res-row td{background:#f0fdf4;font-weight:800;font-size:9pt;color:#166534;border-top:2.5px solid #16a34a}
.res-row.neg td{background:#fef2f2;color:#991b1b;border-top:2.5px solid #dc2626}
.res-row .neg{color:inherit}
.margin-row td{background:#f8fafc;font-style:italic;font-size:7.5pt;color:#475569}
.pct{font-style:italic;color:#64748b}
.sec-sep td{height:4px;background:#fff;border:none}
.footer{margin-top:14px;font-size:7pt;color:#94a3b8;border-top:1px solid #e2e8f0;padding-top:6px;display:flex;justify-content:space-between}
@media print{body{-webkit-print-color-adjust:exact;print-color-adjust:exact}.cover-header{-webkit-print-color-adjust:exact}}
</style></head><body>
<div class="cover-header">
  <div>
    <div class="sub">${flag} ${tabTitles[key]||key}</div>
    <h1>Estado de Resultados</h1>
    <div class="meta">Período: ${periodLabel} &nbsp;|&nbsp; Moneda: ${curLabel} &nbsp;|&nbsp; Valores en ${curCur==='ars'?'pesos argentinos':'dólares estadounidenses'}</div>
  </div>
  <div class="brand"><strong>Merlin</strong>Data Quality</div>
</div>

<div class="kpi-row">
  <div class="kpi"><div class="lbl">Total Ingresos</div><div class="val" style="color:#1d4ed8">${fN(ingTot)}</div><div class="sub">${periodLabel}</div></div>
  <div class="kpi"><div class="lbl">Total Gastos</div><div class="val" style="color:#dc2626">${fN(gasTot)}</div><div class="sub">${periodLabel}</div></div>
  <div class="kpi"><div class="lbl">Resultado Neto</div><div class="val" style="color:${kpiColor(resTot)}">${fN(resTot)}</div><div class="sub">${periodLabel}</div></div>
  <div class="kpi"><div class="lbl">Margen Operativo</div><div class="val" style="color:${kpiColor(margin)}">${margin.toFixed(1)}%</div><div class="sub">Resultado / Ingresos</div></div>
</div>

<table>
  <thead><tr><th>Concepto</th>${thCells}<th>Total</th></tr></thead>
  <tbody>${rows}</tbody>
</table>

<div class="footer">
  <span>Merlin Data Quality — Información confidencial para uso interno</span>
  <span>Generado el ${today}</span>
</div>
</body></html>`;

  const w=window.open('','_blank','width=1100,height=780');
  if(w){ w.document.write(html); w.document.close(); setTimeout(()=>w.print(),400); }
  else alert('Habilitá las ventanas emergentes en el navegador para generar el PDF.');
}

// ── Indicator grids ───────────────────────────────────────────────────────────
function buildIndicadores(){
  const tc  = DATA.rates || {};
  const ipc = DATA.ipc   || {};
  const MONTHS_ES = LANGS[curLang].months_long;

  // ── TC table ──
  const fmtTC = v => v > 0 ? '$ '+v.toLocaleString('es-AR',{minimumFractionDigits:2,maximumFractionDigits:2}) : '—';
  const fmtVar = (cur, prev) => {
    if(!prev||!cur||cur===0||prev===0) return '<td class="muted">—</td>';
    const v = (cur-prev)/prev*100;
    const cls = v>5?'vneg':v<-5?'vpos':'muted';
    return `<td class="${cls}">${v>=0?'+':''}${v.toFixed(1)}%</td>`;
  };
  const r24=tc['2024']||[], r25=tc['2025']||[], r26=tc['2026']||[];
  let tcRows='';
  for(let m=0;m<12;m++){
    const v24=r24[m]||0, v25=r25[m]||0, v26=r26[m]||0;
    tcRows+=`<tr>
      <td>${MONTHS_ES[m]}</td>
      <td>${fmtTC(v24)}</td>${fmtVar(v24,r24[m-1]||0)}
      <td>${fmtTC(v25)}</td>${fmtVar(v25,m>0?v25:r24[11]||0)}
      <td>${v26>0?fmtTC(v26):'—'}</td>${v26>0?fmtVar(v26,m>0?(r26[m-1]||0):v25):'<td class="muted">—</td>'}
    </tr>`;
  }
  // Annual devaluation row
  const dev24 = r24[11]&&r24[0] ? (r24[11]-r24[0])/r24[0]*100 : null;
  const dev25 = r25[11]&&r25[0] ? (r25[11]-r25[0])/r25[0]*100 : null;
  const last26 = r26.filter(v=>v>0).at(-1)||0;
  const dev26ytd = last26&&r25[11] ? (last26-r25[11])/r25[11]*100 : null;
  tcRows+=`<tr class="row-tot-ind">
    <td>Var. anual</td>
    <td>${r24[11]?fmtTC(r24[11]):'-'}</td><td class="${(dev24||0)>0?'vneg':'vpos'}">${dev24!==null?(dev24>=0?'+':'')+dev24.toFixed(1)+'%':'—'}</td>
    <td>${r25[11]?fmtTC(r25[11]):'-'}</td><td class="${(dev25||0)>0?'vneg':'vpos'}">${dev25!==null?(dev25>=0?'+':'')+dev25.toFixed(1)+'%':'—'}</td>
    <td>${last26?fmtTC(last26):'—'}</td><td class="${(dev26ytd||0)>0?'vneg':'vpos'}">${dev26ytd!==null?'YTD '+(dev26ytd>=0?'+':'')+dev26ytd.toFixed(1)+'%':'—'}</td>
  </tr>`;
  document.getElementById('tc-body').innerHTML = tcRows;
  document.getElementById('tc-footer').textContent =
    'Fuente: Banco Nación Argentina — Dólar billete tipo vendedor, último día hábil del mes.';

  // ── IPC table ──
  const fmtIPC = v => v > 0 ? v.toFixed(1)+'%' : '—';
  const ipcCls = v => v>5?'vneg':v>3?'muted':'vpos';
  const i24=ipc['2024']||[], i25=ipc['2025']||[], i26=ipc['2026']||[];
  let ipcRows='';
  let acum25=1, acum26=1;
  let anual24=1, anual25=1;
  i24.forEach(v=>{ if(v) anual24*=(1+v/100); });
  i25.forEach(v=>{ if(v) anual25*=(1+v/100); });
  for(let m=0;m<12;m++){
    const v24=i24[m]||0, v25=i25[m]||0, v26=i26[m]||0;
    if(v25) acum25*=(1+v25/100);
    if(v26) acum26*=(1+v26/100);
    const a25str = v25 ? (((acum25-1)*100).toFixed(1)+'%') : '—';
    const a26str = v26 ? (((acum26-1)*100).toFixed(1)+'%') : '—';
    ipcRows+=`<tr>
      <td>${MONTHS_ES[m]}</td>
      <td class="${ipcCls(v24)}">${fmtIPC(v24)}</td>
      <td class="${ipcCls(v25)}">${fmtIPC(v25)}</td>
      <td class="${ipcCls(v26)}">${fmtIPC(v26)}</td>
      <td class="muted">${a25str}</td>
      <td class="muted">${a26str}</td>
    </tr>`;
  }
  ipcRows+=`<tr class="row-tot-ind">
    <td>Anual</td>
    <td class="vneg">${anual24>1?((anual24-1)*100).toFixed(1)+'%':'—'}</td>
    <td class="vneg">${anual25>1?((anual25-1)*100).toFixed(1)+'%':'—'}</td>
    <td colspan="3" class="muted" style="text-align:left;font-style:italic">En curso</td>
  </tr>`;
  document.getElementById('ipc-body').innerHTML = ipcRows;
  document.getElementById('ipc-footer').textContent =
    'Fuente: INDEC — Índice de Precios al Consumidor (IPC) nacional, variación mensual. 2026 parcial.';

  // ── MXN/USD table ──
  const mxnRates = DATA.rates_mxn || {};
  const fmtMXN = v => v > 0 ? v.toLocaleString('es-MX',{minimumFractionDigits:2,maximumFractionDigits:2})+' MXN' : '—';
  const mx25=mxnRates['2025']||[], mx26=mxnRates['2026']||[];
  let mxnRows='';
  for(let m=0;m<12;m++){
    const v25=mx25[m]||0, v26=mx26[m]||0;
    const var25 = m>0&&mx25[m-1] ? (v25-mx25[m-1])/mx25[m-1]*100 : null;
    const var26 = m>0&&mx26[m-1] ? (v26-mx26[m-1])/mx26[m-1]*100 : (v26&&v25 ? (v26-v25)/v25*100 : null);
    const varCls = v => v===null?'muted':v>2?'vneg':v<-2?'vpos':'muted';
    const varStr = v => v===null?'—':(v>=0?'+':'')+v.toFixed(1)+'%';
    mxnRows+=`<tr>
      <td>${MONTHS_ES[m]}</td>
      <td>${fmtMXN(v25)}</td><td class="${varCls(var25)}">${varStr(var25)}</td>
      <td>${v26>0?fmtMXN(v26):'—'}</td><td class="${varCls(v26>0?var26:null)}">${v26>0?varStr(var26):'—'}</td>
    </tr>`;
  }
  // Annual row
  const devMx25 = mx25[11]&&mx25[0] ? (mx25[11]-mx25[0])/mx25[0]*100 : null;
  const lastMx26 = mx26.filter(v=>v>0).at(-1)||0;
  const devMx26ytd = lastMx26&&mx25[11] ? (lastMx26-mx25[11])/mx25[11]*100 : null;
  mxnRows+=`<tr class="row-tot-ind">
    <td>Var. anual</td>
    <td>${mx25[11]?fmtMXN(mx25[11]):'-'}</td><td class="${(devMx25||0)>0?'vneg':'vpos'}">${devMx25!==null?(devMx25>=0?'+':'')+devMx25.toFixed(1)+'%':'—'}</td>
    <td>${lastMx26?fmtMXN(lastMx26):'—'}</td><td class="${(devMx26ytd||0)>0?'vneg':'vpos'}">${devMx26ytd!==null?'YTD '+(devMx26ytd>=0?'+':'')+devMx26ytd.toFixed(1)+'%':'—'}</td>
  </tr>`;
  document.getElementById('mxn-body').innerHTML = mxnRows;
  document.getElementById('mxn-footer').textContent =
    'Fuente: Banxico — Tipo de cambio FIX, pesos mexicanos por dólar, último día hábil del mes.';
}

// ── Navigation ────────────────────────────────────────────────────────────────
function goTab(id){
  activeTab=id;
  document.querySelectorAll('[id^="tab-"]').forEach(p=>p.style.display='none');
  const p=document.getElementById('tab-'+id); if(p) p.style.display='';
  ['yr2025','yr2026'].forEach(k=>document.getElementById('yb-'+k)?.classList.toggle('active',k===id));
  document.querySelectorAll('.nav-item').forEach(e=>e.classList.remove('active'));
  const s25=id==='yr2025', s26=id==='yr2026';
  if(s25)                  goSub25(activeSub25||'arg2025');
  else if(s26)             goSub(activeSub);
  else if(id==='indicadores') buildIndicadores();
  else if(id==='consolidado25'||id==='consolidado26'){
    document.getElementById('cb-ars').style.display='none';
    document.querySelector('[data-tab="'+id+'"]')?.classList.add('active');
    buildConsolidado(id.slice(-2));
  }
}
function goSub(subId){
  activeSub=subId;
  document.getElementById('cb-ars').style.display=subId.startsWith('eeuu')?'none':'';
  document.querySelectorAll('.yr-sub').forEach(p=>p.style.display='none');
  const p=document.getElementById('sub-'+subId); if(p) p.style.display='';
  document.querySelectorAll('.nav-item').forEach(e=>e.classList.remove('active'));
  document.querySelector(`[data-tab="yr2026-${subId.replace('2026','')}"]`)?.classList.add('active');
  buildPL(subId, subId==='arg2026', subId==='arg2026');
}
function goSub25(subId){
  activeSub25=subId;
  document.getElementById('cb-ars').style.display=subId.startsWith('eeuu')?'none':'';
  document.querySelectorAll('.yr-sub').forEach(p=>p.style.display='none');
  const p=document.getElementById('sub-'+subId); if(p) p.style.display='';
  document.querySelectorAll('.nav-item').forEach(e=>e.classList.remove('active'));
  document.querySelector(`[data-tab="yr2025-${subId.replace('2025','')}"]`)?.classList.add('active');
  buildPL(subId, false, false);
}

// ── Drilldown toggle ─────────────────────────────────────────────────────────
const grpState={};
function toggleGroup(dataId, sec){
  const key=dataId+'-'+sec;
  grpState[key]=!grpState[key];
  const collapsed=grpState[key];
  document.querySelectorAll(`tr[data-grp="${key}"]`).forEach(tr=>{
    tr.style.display=collapsed?'none':'';
  });
  const tog=document.getElementById('tog-'+key);
  if(tog) tog.textContent=collapsed?'▶':'▼';
}

// ── Filters ───────────────────────────────────────────────────────────────────
function setRange(f,t){
  fState.from=f; fState.to=t;
  document.getElementById('sel-from').value=f;
  document.getElementById('sel-to').value=t;
  render();
}
function applyFilter(){
  fState.from=parseInt(document.getElementById('sel-from').value);
  fState.to  =parseInt(document.getElementById('sel-to').value);
  if(fState.from>fState.to){ fState.to=fState.from; document.getElementById('sel-to').value=fState.from; }
  render();
}
function render(){
  if(activeTab==='yr2025'){
    document.getElementById('cb-ars').style.display=activeSub25.startsWith('eeuu')?'none':'';
    buildPL(activeSub25,false,false);
  } else if(activeTab==='consolidado25') buildConsolidado('25');
  else if(activeTab==='consolidado26')   buildConsolidado('26');
  else goSub(activeSub);
}

// ── Data loading ──────────────────────────────────────────────────────────────
async function loadData(){
  try{
    const res=await fetch('data.json?t='+Date.now());
    if(!res.ok) throw new Error(res.status);
    DATA=await res.json();
    render();
  }catch(e){
    console.error(e);
    document.body.innerHTML+='<div style="position:fixed;top:60px;left:50%;transform:translateX(-50%);background:#dc2626;color:#fff;padding:12px 24px;border-radius:8px;z-index:999">Error al cargar datos. Verificá que server.py esté corriendo.</div>';
  }
}
async function refreshData(){
  const btn=document.querySelector('.btn-refresh');
  const b=document.getElementById('btn-ref');
  btn.classList.remove('ok');
  b.textContent=L('btn_refreshing');
  let ok=false;
  try{
    const r=await fetch('/refresh');
    if(!r.ok){
      const txt=await r.text();
      console.error('Refresh error '+r.status+':',txt);
      alert('Error al actualizar datos:\n'+txt);
    } else {
      await loadData();
      ok=true;
    }
  }catch(e){ console.error(e); alert('Error de conexión: '+e.message); }
  b.textContent=ok?L('btn_done'):L('btn_error');
  if(ok) btn.classList.add('ok');
  setTimeout(()=>{ b.textContent=L('btn_refresh'); btn.classList.remove('ok'); },3000);
}

window.addEventListener('DOMContentLoaded',loadData);

// ── Transaction detail modal ──────────────────────────────────────────────────
let _currentMsList=[];
let _txnsCache=null, _txnMi=null, _txnSort={col:null,dir:1}, _txnQ='', _txnYearKey='2025';
function _fmtTxn(v){
  if(curCur==='usd'){
    const rate=(DATA.rates?.[_txnYearKey]?.[_txnMi])||(_txnYearKey==='2025'?1073.5:1500);
    return fmtUSD((v||0)/rate,false);
  }
  return '$ '+Math.round(v||0).toLocaleString('es-AR');
}

function _txnRenderTable(){
  const wrap = document.getElementById('txns-table-wrap');
  if(!wrap) return;
  const entries = (_txnsCache.data[String(_txnMi)]||[]).slice();
  const q = _txnQ.trim().toLowerCase();
  const isSalary = _txnsCache.is_salary;

  // Filter
  const rows = q ? entries.filter(e=>
    isSalary ? e.name.toLowerCase().includes(q)
             : (e.date+' '+e.ref+' '+e.desc).toLowerCase().includes(q)
  ) : entries;

  // Sort
  if(_txnSort.col){
    rows.sort((a,b)=>{
      const va=a[_txnSort.col], vb=b[_txnSort.col];
      return typeof va==='string' ? va.localeCompare(vb)*_txnSort.dir : (va-vb)*_txnSort.dir;
    });
  }

  const cur=curCur==='usd'?'USD':'ARS';
  const colLabel={name:'Empleado',bruto:'Bruto',no_rem:'No Rem.',sac:'SAC',vac:'Vacaciones',total:'Total '+cur,date:'Fecha',ref:'Ref.',desc:'Descripción',amount:'Importe '+cur};
  const thStyle = (col,align='left',nowrap=false)=>{
    const active=_txnSort.col===col;
    const icon = active ? (_txnSort.dir===1?'↑':'↓') : '<span style="opacity:.3">↕</span>';
    return `<th onclick="_txnSortBy('${col}')" style="text-align:${align};padding:9px 10px;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;position:relative;color:${active?'#1e3a5f':'#64748b'};background:${active?'#e8f0fe':'#f1f5f9'};border-bottom:2px solid ${active?'#2563eb':'#e2e8f0'};cursor:pointer;user-select:none;white-space:${nowrap?'nowrap':'normal'};transition:background .1s" onmouseover="this.style.background='#dbeafe'" onmouseout="this.style.background='${active?'#e8f0fe':'#f1f5f9'}'">`+
           (align==='right' ? icon+' ' : '') +
           colLabel[col] +
           (align==='left' ? ' '+icon : '') +
           `<span class="col-resizer" onmousedown="_startResize(event,this.closest('th'))" style="position:absolute;right:0;top:0;height:100%;width:5px;cursor:col-resize;background:transparent;z-index:2" onmouseover="this.style.background='rgba(37,99,235,.25)'" onmouseout="this.style.background='transparent'"></span>`+
           '</th>';
  };

  let html='<table id="txns-tbl" style="width:max-content;min-width:100%;border-collapse:collapse;font-size:12.5px;table-layout:fixed">';

  if(isSalary){
    html+=`<thead><tr>${thStyle('name','left')}${thStyle('bruto','right',true)}${thStyle('no_rem','right',true)}${thStyle('sac','right',true)}${thStyle('vac','right',true)}${thStyle('total','right',true)}</tr></thead><tbody>`;
    let tB=0,tN=0,tS=0,tV=0,tT=0;
    rows.forEach((e,i)=>{
      tB+=e.bruto;tN+=e.no_rem;tS+=e.sac;tV+=e.vac;tT+=e.total;
      html+=`<tr style="background:${i%2?'#fafbfc':'#fff'};transition:background .1s" onmouseover="this.style.background='#eff6ff'" onmouseout="this.style.background='${i%2?'#fafbfc':'#fff'}'">
        <td style="padding:8px 10px;color:#1e293b;border-bottom:1px solid #f1f5f9;font-weight:500">${e.name}</td>
        <td style="padding:8px 10px;text-align:right;color:#374151;border-bottom:1px solid #f1f5f9">${_fmtTxn(e.bruto)}</td>
        <td style="padding:8px 10px;text-align:right;color:${e.no_rem?'#374151':'#cbd5e1'};border-bottom:1px solid #f1f5f9">${e.no_rem?_fmtTxn(e.no_rem):'—'}</td>
        <td style="padding:8px 10px;text-align:right;color:${e.sac?'#374151':'#cbd5e1'};border-bottom:1px solid #f1f5f9">${e.sac?_fmtTxn(e.sac):'—'}</td>
        <td style="padding:8px 10px;text-align:right;color:${e.vac?'#374151':'#cbd5e1'};border-bottom:1px solid #f1f5f9">${e.vac?_fmtTxn(e.vac):'—'}</td>
        <td style="padding:8px 10px;text-align:right;font-weight:700;color:#0f172a;border-bottom:1px solid #f1f5f9">${_fmtTxn(e.total)}</td>
      </tr>`;
    });
    if(!rows.length) html+=`<tr><td colspan="6" style="padding:24px;text-align:center;color:#94a3b8;font-style:italic">Sin resultados</td></tr>`;
    html+=`<tr style="background:#1e3a5f">
      <td style="padding:9px 10px;font-weight:700;color:#fff;font-size:11px;text-transform:uppercase;letter-spacing:.5px">TOTAL (${rows.length} empleados)</td>
      <td style="padding:9px 10px;text-align:right;font-weight:700;color:#fff">${_fmtTxn(tB)}</td>
      <td style="padding:9px 10px;text-align:right;font-weight:700;color:${tN?'#fff':'#64748b'}">${tN?_fmtTxn(tN):'—'}</td>
      <td style="padding:9px 10px;text-align:right;font-weight:700;color:${tS?'#fff':'#64748b'}">${tS?_fmtTxn(tS):'—'}</td>
      <td style="padding:9px 10px;text-align:right;font-weight:700;color:${tV?'#fff':'#64748b'}">${tV?_fmtTxn(tV):'—'}</td>
      <td style="padding:9px 10px;text-align:right;font-weight:700;color:#93c5fd">${_fmtTxn(tT)}</td>
    </tr></tbody>`;
  } else {
    html+=`<thead><tr>${thStyle('date','left',true)}${thStyle('ref','left',true)}${thStyle('desc','left')}${thStyle('amount','right',true)}</tr></thead><tbody>`;
    let tot=0;
    rows.forEach((e,i)=>{
      tot+=e.amount;
      html+=`<tr style="background:${i%2?'#fafbfc':'#fff'};transition:background .1s" onmouseover="this.style.background='#eff6ff'" onmouseout="this.style.background='${i%2?'#fafbfc':'#fff'}'">
        <td style="padding:8px 10px;color:#64748b;white-space:nowrap;border-bottom:1px solid #f1f5f9;font-size:11.5px">${e.date}</td>
        <td style="padding:8px 10px;color:#94a3b8;white-space:nowrap;border-bottom:1px solid #f1f5f9;font-size:11.5px">${e.ref}</td>
        <td style="padding:8px 10px;color:#1e293b;border-bottom:1px solid #f1f5f9;font-weight:500">${e.desc}</td>
        <td style="padding:8px 10px;text-align:right;font-weight:600;color:#0f172a;border-bottom:1px solid #f1f5f9;white-space:nowrap">${_fmtTxn(e.amount)}</td>
      </tr>`;
    });
    if(!rows.length) html+=`<tr><td colspan="4" style="padding:24px;text-align:center;color:#94a3b8;font-style:italic">Sin resultados</td></tr>`;
    html+=`<tr style="background:#1e3a5f">
      <td colspan="3" style="padding:9px 10px;font-weight:700;color:#fff;font-size:11px;text-transform:uppercase;letter-spacing:.5px">TOTAL (${rows.length} movimientos)</td>
      <td style="padding:9px 10px;text-align:right;font-weight:700;color:#93c5fd;white-space:nowrap">${_fmtTxn(tot)}</td>
    </tr></tbody>`;
  }
  html+='</table>';
  wrap.innerHTML=html;
}

function _txnSortBy(col){
  _txnSort = _txnSort.col===col ? {col,dir:_txnSort.dir*-1} : {col,dir:1};
  _txnRenderTable();
}

function renderTxnMonth(mi){
  _txnMi=mi; _txnSort={col:null,dir:1};
  document.querySelectorAll('.txn-tab').forEach(t=>{
    const on=Number(t.dataset.mi)===mi;
    t.style.color=on?'#2563eb':'#6b7280';
    t.style.borderBottom=on?'2px solid #2563eb':'2px solid transparent';
    t.style.fontWeight=on?'700':'500';
    t.style.background=on?'#eff6ff':'';
  });
  const entries=_txnsCache.data[String(mi)]||[];
  const body=document.getElementById('txns-body');
  if(!entries.length){body.innerHTML='<div style="color:#94a3b8;padding:40px;text-align:center">Sin movimientos</div>';return;}
  body.innerHTML=`
    <div style="padding:0 0 12px;display:flex;align-items:center;gap:8px">
      <div style="position:relative;flex:1;max-width:320px">
        <span style="position:absolute;left:9px;top:50%;transform:translateY(-50%);color:#94a3b8;font-size:13px;pointer-events:none">🔍</span>
        <input id="txns-search" placeholder="Filtrar..." oninput="_txnQ=this.value;_txnRenderTable()"
          style="width:100%;padding:7px 10px 7px 30px;border:1px solid #e2e8f0;border-radius:7px;font-size:12px;font-family:inherit;color:#0f172a;outline:none;background:#f8fafc"
          onfocus="this.style.borderColor='#2563eb';this.style.background='#fff'"
          onblur="this.style.borderColor='#e2e8f0';this.style.background='#f8fafc'">
      </div>
      <div id="txns-count" style="font-size:11px;color:#94a3b8"></div>
    </div>
    <div id="txns-table-wrap" style="overflow-x:auto;border:1px solid #e2e8f0;border-radius:8px"></div>`;
  _txnQ='';
  _txnRenderTable();
}

function _startResize(e, th){
  e.preventDefault(); e.stopPropagation();
  const startX=e.pageX, startW=th.offsetWidth;
  th.style.width=startW+'px';
  const move=e=>{ th.style.width=Math.max(40,startW+e.pageX-startX)+'px'; };
  const up=()=>{ document.removeEventListener('mousemove',move); document.removeEventListener('mouseup',up); };
  document.addEventListener('mousemove',move);
  document.addEventListener('mouseup',up);
}

// ── Modal drag & resize ───────────────────────────────────────────────────────
let _mdrag={on:false,ox:0,oy:0}, _mrsz={on:false,ox:0,oy:0,w:0,h:0};
function _txnDragStart(e){
  if(e.button!==0) return;
  const box=document.getElementById('txns-box');
  _mdrag={on:true,ox:e.clientX-box.offsetLeft,oy:e.clientY-box.offsetTop};
  e.preventDefault();
}
function _txnResizeStart(e){
  if(e.button!==0) return;
  e.stopPropagation();
  const box=document.getElementById('txns-box');
  _mrsz={on:true,ox:e.clientX,oy:e.clientY,w:box.offsetWidth,h:box.offsetHeight};
  e.preventDefault();
}
document.addEventListener('mousemove',e=>{
  if(_mdrag.on){
    const box=document.getElementById('txns-box');
    const maxL=window.innerWidth-box.offsetWidth;
    box.style.left=Math.max(0,Math.min(maxL,e.clientX-_mdrag.ox))+'px';
    box.style.top=Math.max(0,Math.min(window.innerHeight-60,e.clientY-_mdrag.oy))+'px';
  } else if(_mrsz.on){
    const box=document.getElementById('txns-box');
    box.style.width=Math.max(440,_mrsz.w+(e.clientX-_mrsz.ox))+'px';
    box.style.height=Math.max(280,_mrsz.h+(e.clientY-_mrsz.oy))+'px';
  }
});
document.addEventListener('mouseup',()=>{_mdrag.on=false;_mrsz.on=false;});

async function showTxns(code, name, yearKey){
  _txnYearKey=yearKey;
  const modal=document.getElementById('txns-modal');
  // Center and size the box
  const box=document.getElementById('txns-box');
  const vw=window.innerWidth, vh=window.innerHeight;
  const w=Math.min(940,Math.round(vw*0.9)), h=Math.min(Math.round(vh*0.82),720);
  box.style.width=w+'px'; box.style.height=h+'px';
  box.style.left=Math.round((vw-w)/2)+'px'; box.style.top=Math.round((vh-h)/2)+'px';
  document.getElementById('txns-title').textContent=name;
  document.getElementById('txns-sub').textContent=code+' · '+yearKey;
  document.getElementById('txns-tabs').innerHTML='';
  document.getElementById('txns-body').innerHTML=
    '<div style="color:#94a3b8;padding:48px;text-align:center;font-size:13px">Cargando movimientos...</div>';
  modal.style.display='block';
  try{
    const resp=await fetch(`/txns?year=${yearKey}&account=${encodeURIComponent(code)}&from=${fState.from}&to=${fState.to}`);
    _txnsCache=await resp.json();
    if(!_txnsCache.ok){document.getElementById('txns-body').innerHTML='<div style="color:#dc2626;padding:20px">Error al cargar los datos</div>';return;}
    const visSet=new Set(_currentMsList.length?_currentMsList:ms());
    const months=Object.keys(_txnsCache.data).map(Number).filter(m=>visSet.has(m)).sort((a,b)=>a-b);
    if(!months.length){document.getElementById('txns-body').innerHTML='<div style="color:#94a3b8;padding:48px;text-align:center">Sin movimientos en el período</div>';return;}
    document.getElementById('txns-tabs').innerHTML=months.map(mi=>
      `<button class="txn-tab" data-mi="${mi}" onclick="renderTxnMonth(${mi})"
        style="background:none;border:none;border-bottom:2px solid transparent;padding:9px 16px;font-size:12.5px;font-weight:500;color:#6b7280;cursor:pointer;white-space:nowrap;transition:all .12s;border-radius:0"
      >${LANGS[curLang].months[mi]}</button>`
    ).join('');
    renderTxnMonth(months[0]);
    // Annual total bar
    const isSal=_txnsCache.is_salary;
    let annTot=0, annCnt=0;
    months.forEach(mi=>{
      const ents=_txnsCache.data[String(mi)]||[];
      ents.forEach(e=>{annTot+=isSal?e.total:e.amount;});
      annCnt+=ents.length;
    });
    const bar=document.getElementById('txns-annual-bar');
    const valEl=document.getElementById('txns-annual-val');
    const cntEl=document.getElementById('txns-annual-cnt');
    if(bar){
      bar.style.display='flex';
      if(valEl) valEl.textContent=_fmtTxn(annTot);
      if(cntEl) cntEl.textContent=annCnt+' movimientos';
    }
  }catch(err){
    document.getElementById('txns-body').innerHTML=`<div style="color:#dc2626;padding:20px">Error: ${err.message}</div>`;
  }
}
function closeTxns(){
  document.getElementById('txns-modal').style.display='none';
  const bar=document.getElementById('txns-annual-bar');
  if(bar) bar.style.display='none';
  const valEl=document.getElementById('txns-annual-val');
  const cntEl=document.getElementById('txns-annual-cnt');
  if(valEl) valEl.textContent='';
  if(cntEl) cntEl.textContent='';
}
document.addEventListener('keydown',e=>{if(e.key==='Escape')closeTxns();});

// ── Audit filter ───────────────────────────────────────────────────────────────
const _auditSel=new Set();

function buildAuditList(q){
  q=(typeof q==='string'?q:(document.getElementById('audit-search')?.value||'')).trim().toLowerCase();
  const dataId=activeTab==='yr2025'?activeSub25:activeSub;
  const d=DATA[dataId];
  const container=document.getElementById('audit-list');
  if(!container) return;
  if(!d){container.innerHTML='<div class="audit-empty">Cargando datos...</div>';return;}
  const details=d.details||{};
  const all=[];
  for(const sec of [...INC_SECS,...gasSecs(dataId)]){
    for(const [code,info] of Object.entries(details[sec]||{})){
      if(!q||code.toLowerCase().includes(q)||info.name.toLowerCase().includes(q))
        all.push({code,name:info.name,sec});
    }
  }
  all.sort((a,b)=>a.code.localeCompare(b.code));
  const cnt=document.getElementById('audit-res-count');
  if(cnt) cnt.textContent=q?(all.length+' resultado'+(all.length===1?'':'s')):'';
  if(!all.length){
    container.innerHTML='<div class="audit-empty">Sin resultados</div>';
    return;
  }
  container.innerHTML=all.map(({code,name})=>{
    const on=_auditSel.has(code);
    return `<label class="audit-item${on?' audit-item-on':''}">
      <input type="checkbox" ${on?'checked':''} onchange="toggleAudit('${code}')" style="flex-shrink:0;accent-color:#2563eb;margin-top:2px">
      <span><span class="audit-name">${name}</span><span class="audit-code">${code}</span></span>
    </label>`;
  }).join('');
}

function toggleAudit(code){
  if(_auditSel.has(code)) _auditSel.delete(code);
  else _auditSel.add(code);
  buildAuditList();
  applyAuditFilter();
}

function applyAuditFilter(){
  const hasSel=_auditSel.size>0;
  // Update badge and clear button
  const badge=document.getElementById('audit-badge');
  const clearBtn=document.getElementById('audit-clear-btn');
  if(badge){badge.textContent=_auditSel.size;badge.style.display=hasSel?'inline-flex':'none';}
  if(clearBtn) clearBtn.style.display=hasSel?'':'none';

  document.querySelectorAll('.row-acc').forEach(tr=>{
    if(!hasSel){
      // Restore normal group-collapse display
      tr.style.display=grpState[tr.dataset.grp]?'none':'';
      tr.classList.remove('audit-hl');
    } else {
      const sel=_auditSel.has(tr.dataset.code);
      tr.style.display=sel?'':'none';
      tr.classList.toggle('audit-hl',sel);
      // Auto-expand the group so the row is reachable
      if(sel&&grpState[tr.dataset.grp]){
        grpState[tr.dataset.grp]=false;
        const tog=document.getElementById('tog-'+tr.dataset.grp);
        if(tog) tog.textContent='▼';
      }
    }
  });
}

function clearAudit(){
  _auditSel.clear();
  const s=document.getElementById('audit-search');
  if(s) s.value='';
  buildAuditList();
  applyAuditFilter();
}
</script>

<!-- Transaction detail modal — draggable + resizable -->
<div id="txns-modal" style="display:none;position:fixed;inset:0;z-index:200;background:rgba(15,23,42,.55)">
  <div id="txns-box" style="position:fixed;background:#fff;border-radius:14px;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 32px 80px rgba(0,0,0,.32);min-width:440px;min-height:280px">
    <!-- Header — drag zone -->
    <div id="txns-hdr" onmousedown="_txnDragStart(event)"
      style="padding:14px 18px 12px;border-bottom:1px solid #e2e8f0;display:flex;align-items:center;justify-content:space-between;gap:16px;flex-shrink:0;background:linear-gradient(135deg,#f8fafc 0%,#eff6ff 100%);cursor:move;user-select:none">
      <div style="min-width:0">
        <div id="txns-title" style="font-size:15px;font-weight:800;color:#0f172a;letter-spacing:-.2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"></div>
        <div id="txns-sub" style="font-size:11px;color:#64748b;margin-top:3px;font-weight:500"></div>
      </div>
      <div id="txns-annual-bar" style="display:none;flex-direction:column;align-items:flex-end;flex-shrink:0;padding:6px 14px;background:rgba(30,58,95,.07);border-radius:10px;border:1px solid #bfdbfe">
        <span style="font-size:9.5px;font-weight:700;color:#2563eb;text-transform:uppercase;letter-spacing:.9px">Total Anual</span>
        <span id="txns-annual-val" style="font-size:15px;font-weight:800;color:#1e3a5f;line-height:1.3"></span>
        <span id="txns-annual-cnt" style="font-size:9px;color:#64748b;margin-top:1px"></span>
      </div>
      <button onclick="closeTxns()" style="background:#f1f5f9;border:none;font-size:16px;line-height:1;cursor:pointer;color:#64748b;padding:6px 9px;border-radius:7px;flex-shrink:0;transition:all .12s" onmouseover="this.style.background='#e2e8f0'" onmouseout="this.style.background='#f1f5f9'">&times;</button>
    </div>
    <!-- Month tabs -->
    <div id="txns-tabs" style="display:flex;border-bottom:1px solid #e2e8f0;padding:0 12px;flex-shrink:0;overflow-x:auto;background:#fff"></div>
    <!-- Body -->
    <div id="txns-body" style="flex:1;overflow-y:auto;padding:14px 18px;background:#fff;min-height:0"></div>
    <!-- Resize handle -->
    <div onmousedown="_txnResizeStart(event)" title="Arrastrar para redimensionar"
      style="position:absolute;right:0;bottom:0;width:22px;height:22px;cursor:se-resize;z-index:10;display:flex;align-items:flex-end;justify-content:flex-end;padding:5px;opacity:.3;transition:opacity .15s"
      onmouseover="this.style.opacity='1'" onmouseout="this.style.opacity='.3'">
      <svg width="10" height="10" viewBox="0 0 10 10" fill="none">
        <path d="M1 9.5L9.5 1M4.5 9.5L9.5 4.5M8 9.5L9.5 8" stroke="#475569" stroke-width="1.8" stroke-linecap="round"/>
      </svg>
    </div>
  </div>
</div>
<!-- ── Chat AI Widget ── -->
<button id="chat-fab" onclick="chatToggle()" title="Preguntarle a la IA sobre los datos">
  <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
    <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>
    <path d="M8 10h8M8 14h5" opacity=".6"/>
  </svg>
</button>

<div id="chat-panel">
  <div id="chat-hd">
    <div class="chat-hd-l">
      <div class="chat-hd-icon">✨</div>
      <div>
        <div class="chat-hd-name">Merlin AI</div>
        <div class="chat-hd-ctx" id="chat-ctx-label">Analista financiero</div>
      </div>
    </div>
    <div style="display:flex;align-items:center;gap:6px">
      <button onclick="chatChangeModel()" title="Cambiar modelo" style="background:rgba(255,255,255,.15);border:none;color:#fff;border-radius:6px;padding:4px 8px;font-size:11px;cursor:pointer">⚙</button>
      <button id="chat-close" onclick="chatToggle()">×</button>
    </div>
  </div>
  <div id="chat-msgs"></div>
  <div id="chat-ia">
    <input id="chat-inp" type="text" placeholder="Ej: ¿Por qué crecen los gastos en Marzo?" onkeydown="if(event.key==='Enter'&&!event.shiftKey){event.preventDefault();chatSend()}">
    <button id="chat-go" onclick="chatSend()">➤</button>
  </div>
</div>

<script>
// ── Chat AI ────────────────────────────────────────────────────────────────
const _chat = { open:false, loading:false, welcomed:false };

function _chatCtx(){
  const tab = (typeof curTab !== 'undefined' ? curTab : 'arg2025') || 'arg2025';
  const m   = tab.match(/^(arg|mx|eeuu)(\d{4})$/);
  const cmap = {arg:'AR', mx:'MX', eeuu:'US'};
  const nmap = {AR:'Argentina', MX:'México', US:'EEUU'};
  const country = m ? (cmap[m[1]]||'AR') : 'AR';
  const year    = m ? parseInt(m[2]) : 2025;
  return {country, year, label:`${nmap[country]||country} ${year}`};
}

async function chatToggle(){
  _chat.open = !_chat.open;
  document.getElementById('chat-panel').classList.toggle('open', _chat.open);
  if(!_chat.open) return;
  const ctx = _chatCtx();
  document.getElementById('chat-ctx-label').textContent = `Contexto: ${ctx.label}`;
  if(!_chat.welcomed){
    _chat.welcomed = true;
    try{
      const r = await fetch('/api/config');
      const st = await r.json();
      if(!st.configured){ _chatShowSetup(st); return; }
    } catch(e){ /* continúa igual */ }
    _chatWelcome(ctx);
  }
  setTimeout(()=>document.getElementById('chat-inp').focus(), 80);
}

function _chatWelcome(ctx){
  _chatAddMsg('ai',
    `Hola! Soy el analista AI de Merlin — corro 100% local, tus datos nunca salen de tu máquina.\n\nPuedo responder preguntas sobre ${ctx.label}.\n\nEjemplos:\n• ¿Por qué crecen los gastos en Marzo?\n• ¿Cuáles son las cuentas con mayor variación?\n• ¿Cómo estamos vs presupuesto?`
  );
  // Pre-calentar el modelo en background para que la primera respuesta sea más rápida
  fetch('/api/ai/warmup').catch(()=>{});
  setTimeout(()=>document.getElementById('chat-inp').focus(), 80);
}

function _chatShowSetup(status){
  const box = document.getElementById('chat-msgs');
  const div = document.createElement('div');
  div.className = 'cmsg cmsg-ai';
  div.id = 'chat-setup-card';

  const running = status && status.running;
  const models  = (status && status.models) || [];

  if(!running){
    // Ollama no instalado / no corriendo
    div.innerHTML =
      `<strong>🏠 Configurar AI Local</strong><br><br>`+
      `Usamos <strong>Ollama</strong> para procesar tus datos 100% en tu máquina sin enviarlos a ningún servidor externo.<br><br>`+
      `<strong>Pasos:</strong><br>`+
      `1. Descargá e instalá <strong>Ollama</strong> desde <em>ollama.com</em><br>`+
      `2. Abrí una terminal y ejecutá:<br>`+
      `<code style="display:block;background:#f1f5f9;padding:6px 10px;border-radius:5px;margin:6px 0;font-size:12px;user-select:all">ollama pull llama3.2</code>`+
      `3. Hacé click en <em>Verificar conexión</em><br><br>`+
      `<button onclick="_chatCheckOllama()" style="${_btnStyle('#2563eb')}">🔄 Verificar conexión</button>`+
      `<hr style="margin:12px 0;border:none;border-top:1px solid #e2e8f0">`+
      `<details><summary style="cursor:pointer;font-size:12px;color:#64748b">Usar Anthropic Cloud en su lugar</summary>`+
      `<div style="margin-top:8px">`+
      `<input id="chat-key-inp" type="password" placeholder="sk-ant-api03-…" style="${_inputStyle()}">`+
      `<button onclick="_chatSaveAnthropicKey()" style="${_btnStyle('#7c3aed')}">Conectar con Anthropic</button>`+
      `</div></details>`;
  } else if(models.length === 0){
    // Ollama corre pero no hay modelos
    div.innerHTML =
      `<strong>✓ Ollama detectado</strong><br><br>`+
      `No hay modelos instalados todavía. Ejecutá en una terminal:<br>`+
      `<code style="display:block;background:#f1f5f9;padding:6px 10px;border-radius:5px;margin:6px 0;font-size:12px;user-select:all">ollama pull llama3.2</code>`+
      `Modelos recomendados:<br>`+
      `<code style="display:block;background:#f1f5f9;padding:6px 10px;border-radius:5px;margin:6px 0;font-size:12px;user-select:all">ollama pull mistral</code>`+
      `<button onclick="_chatCheckOllama()" style="${_btnStyle('#2563eb')}">🔄 Ya lo instalé, verificar</button>`;
  } else {
    // Ollama corre con modelos disponibles
    const fast = ['qwen2.5:0.5b','qwen2.5:1.5b','phi3.5:mini'];
    const opts = models.map(m=>{
      const tag = fast.includes(m) ? ' ⚡' : '';
      return `<button onclick="_chatSelectModel('${m}')" style="${_btnStyle('#1e293b','12px','6px 12px')}">${m}${tag}</button>`;
    }).join(' ');
    div.innerHTML =
      `<strong>✓ Ollama listo</strong><br><br>`+
      `Elegí el modelo a usar:<br><br>`+
      `<div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px">${opts}</div>`+
      `<span style="font-size:11px;color:#64748b">⚡ = recomendado para CPU (rápido)<br>`+
      `Si tenés timeout, instalá el más rápido:<br>`+
      `<code style="display:block;background:#f1f5f9;padding:5px 8px;border-radius:4px;margin:5px 0;user-select:all">ollama pull qwen2.5:0.5b</code></span>`;
  }

  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
}

function _btnStyle(bg, fs='13px', pad='8px 16px'){
  return `background:${bg};color:#fff;border:none;border-radius:7px;padding:${pad};font-size:${fs};cursor:pointer;margin-top:6px;width:100%`;
}
function _inputStyle(){
  return 'width:100%;border:1px solid #cbd5e1;border-radius:6px;padding:8px 10px;font-size:12px;outline:none;margin:6px 0;box-sizing:border-box';
}

async function _chatCheckOllama(){
  try{
    const r  = await fetch('/api/ai/models');
    const st = await r.json();
    document.getElementById('chat-setup-card').remove();
    _chat.welcomed = false;
    _chatShowSetup({running: st.running, models: st.models});
    _chat.welcomed = true;
  } catch(e){ _chatAddMsg('ai','Error al verificar Ollama: '+e.message); }
}

async function _chatSelectModel(model){
  try{
    const r = await fetch('/api/config',{method:'POST',headers:{'Content-Type':'application/json'},
                          body:JSON.stringify({ollama_model:model})});
    const d = await r.json();
    if(d.ok){
      document.getElementById('chat-setup-card').remove();
      _chatWelcome(_chatCtx());
    }
  } catch(e){ _chatAddMsg('ai','Error al guardar modelo: '+e.message); }
}

async function _chatSaveAnthropicKey(){
  const key = (document.getElementById('chat-key-inp')||{}).value||'';
  if(!key.trim()) return;
  try{
    const r = await fetch('/api/config',{method:'POST',headers:{'Content-Type':'application/json'},
                          body:JSON.stringify({anthropic_api_key:key.trim()})});
    const d = await r.json();
    document.getElementById('chat-setup-card').remove();
    if(d.ok) _chatWelcome(_chatCtx());
    else _chatAddMsg('ai','Error: '+(d.error||'No se pudo guardar.'));
  } catch(e){ _chatAddMsg('ai','Error: '+e.message); }
}

async function chatChangeModel(){
  // Limpiar mensajes y volver a la pantalla de selección de modelo
  document.getElementById('chat-msgs').innerHTML = '';
  _chat.welcomed = false;
  try{
    const r  = await fetch('/api/config');
    const st = await r.json();
    _chatShowSetup(st);
    _chat.welcomed = true;
  } catch(e){
    _chatAddMsg('ai','Error al obtener configuración: '+e.message);
  }
}

async function chatSend(){
  if(_chat.loading) return;
  const inp = document.getElementById('chat-inp');
  const q   = inp.value.trim();
  if(!q) return;
  inp.value = '';

  const ctx = _chatCtx();
  document.getElementById('chat-ctx-label').textContent = `Contexto: ${ctx.label}`;
  _chatAddMsg('user', q);

  const box   = document.getElementById('chat-msgs');
  const aiEl  = _chatAddMsg('ai','');
  _chat.loading = true;
  document.getElementById('chat-go').disabled = true;
  const t0 = Date.now();

  // Indicador de espera progresivo
  let _elapsed = 0;
  const _waitMsgs = [
    [0,  'Pensando…'],
    [8,  'Procesando los datos…'],
    [20, 'Cargando modelo en memoria (primera vez tarda ~1 min)…'],
    [45, 'Casi listo, generando respuesta…'],
    [90, 'Todavía procesando — los modelos locales son más lentos en CPU…'],
  ];
  let dotTimer = setInterval(()=>{
    _elapsed++;
    const msg = _waitMsgs.slice().reverse().find(([t])=>_elapsed>=t);
    if(msg && !aiEl.textContent.length || _waitMsgs.some(([t])=>t===_elapsed)){
      aiEl.textContent = msg[1];
    }
  }, 1000);

  try{
    const r = await fetch('/api/chat',{
      method:'POST', headers:{'Content-Type':'application/json'},
      body: JSON.stringify({question:q, country:ctx.country, year:ctx.year})
    });

    const ct = r.headers.get('Content-Type')||'';

    if(ct.includes('text/event-stream')){
      // ── Streaming Ollama ───────────────────────────────────────────────
      const reader  = r.body.getReader();
      const decoder = new TextDecoder();
      let buf = '';

      while(true){
        const {done, value} = await reader.read();
        if(done) break;
        buf += decoder.decode(value, {stream:true});
        const lines = buf.split('\n');
        buf = lines.pop();

        for(const line of lines){
          if(!line.startsWith('data: ')) continue;
          let d;
          try{ d = JSON.parse(line.slice(6)); } catch(e){ continue; }

          if(d.token){
            if(dotTimer){ clearInterval(dotTimer); dotTimer=null; aiEl.textContent=''; }
            aiEl.textContent += d.token;
            box.scrollTop = box.scrollHeight;
          }
          if(d.error){
            clearInterval(dotTimer); dotTimer = null;
            aiEl.textContent = 'Error Ollama: ' + d.error;
          }
          if(d.done) break;
        }
      }

    } else {
      // ── JSON (Anthropic / fallback) ────────────────────────────────────
      const d = await r.json();
      clearInterval(dotTimer); dotTimer = null;
      aiEl.textContent = '';

      if(d.answer === '__NO_CONFIG__'){
        aiEl.remove();
        _chat.welcomed = false;
        const st = await (await fetch('/api/config')).json();
        _chatShowSetup(st);
        _chat.welcomed = true;
      } else {
        aiEl.textContent = d.answer || d.error || 'Sin respuesta.';
      }
    }

    // Tiempo de respuesta
    if(aiEl.isConnected && aiEl.textContent){
      const s = Math.round((Date.now()-t0)/1000);
      if(s >= 3){
        const ti = document.createElement('span');
        ti.style.cssText = 'font-size:10px;color:#94a3b8;display:block;margin-top:5px';
        ti.textContent = `⏱ ${s}s`;
        aiEl.appendChild(ti);
      }
    }

  } catch(e){
    if(dotTimer) clearInterval(dotTimer);
    aiEl.textContent = 'Error: '+e.message;
  }

  if(dotTimer) clearInterval(dotTimer);
  _chat.loading = false;
  document.getElementById('chat-go').disabled = false;
  box.scrollTop = box.scrollHeight;
}

function _chatAddMsg(role, text, isLoading=false){
  const box = document.getElementById('chat-msgs');
  const div = document.createElement('div');
  div.className = `cmsg cmsg-${role}${isLoading?' cmsg-loading':''}`;
  div.textContent = text;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
  return div;
}
</script>
</body></html>
"""

for k, title, has_ppto, has_yoy, yoy_lbl in [
    ('arg2025',  '🇦🇷 Argentina 2025 — Real',                False, False, ''),
    ('mx2025',   '🇲🇽 México 2025 — Real',                   False, False, ''),
    ('eeuu2025', '🇺🇸 EEUU 2025 — Real',                     False, False, ''),
    ('arg2026',  '🇦🇷 Argentina 2026 — Real vs Presupuesto', True,  True,  '2025'),
    ('mx2026',   '🇲🇽 México 2026 — Presupuesto',            False, False, ''),
    ('eeuu2026', '🇺🇸 EEUU 2026 — Presupuesto',              False, False, ''),
]:
    html = html.replace(f'__TAB_{k}__', layout_country(k, title, has_ppto, has_yoy, yoy_lbl))

with open(OUT, 'w', encoding='utf-8') as f:
    f.write(html)
print("Dashboard P&L generado:", OUT)
