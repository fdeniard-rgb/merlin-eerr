# 📊 Plan de Implementación — Dashboard EERR 2025

## Análisis del Archivo Fuente

**Archivo:** `EERR.xlsx` → Hoja: `2025`  
**Dimensiones:** 67 filas × 61 columnas  
**Empresa:** ASES CONSULTING SA (Merlin Data Quality)

### Estructura de Datos Detectada

| Fila | Cuenta | Categoría |
|------|--------|-----------|
| 6 | `4.1.0/00/00` | INGRESOS totales |
| 7 | `4.1.1/01/01` | Ventas Licencia Merlin Cloud (ARG) |
| 8 | `4.1.2/04/00` | Ganancias por LEC |
| 10 | `4.2.0/00/00` | GASTOS ORDINARIOS (total) |
| 11 | `4.2.1/01/00` | GASTOS DE IMPLEMENTACIÓN |
| 18 | `4.2.1/02/00` | GASTOS DE I&D |
| 25 | `4.2.1/03/00` | GASTOS DE ADMINISTRACIÓN |
| 42 | `4.2.1/04/00` | GASTOS DE COMERCIALIZACIÓN |
| 50 | `4.2.1/05/00` | GASTOS FINANCIEROS |
| 55 | `4.2.1/07/00` | IMPUESTOS |
| 61 | — | RESULTADO DEL MES (Resultado Neto) |

**Columnas por mes** (Enero → Diciembre):  
Cada mes tiene 4 sub-columnas → `Real Pesos / Real USD / Ppto Pesos / Ppto USD`

**Tipo de cambio oficial** embebido en fila 4 (varía por mes, rango: 1073–1480 ARS/USD)

---

## 1. KPIs — Métricas Clave (Tarjetas en el Header)

Se usarán los valores **Total Real YTD** (columna 55–56 de la hoja):

| # | KPI | Fuente | Valor USD aprox. |
|---|-----|--------|-----------------|
| 1 | 💰 **Ingresos Totales 2025** | Fila 6, col "Total Real YTD USD" | USD 3.260.131 |
| 2 | 💸 **Gastos Ordinarios 2025** | Fila 10, col "Total Real YTD USD" | USD 2.348.210 |
| 3 | 📈 **Resultado Neto 2025** | Fila 61, col "Total Real YTD USD" | USD 911.921 |
| 4 | 📊 **Margen Operativo** | Resultado / Ingresos | ~27,97% |
| (+) | 🎯 **Ejecución vs Presupuesto** | Real YTD / Ppto 2025 | ~91,5% cumplimiento |

---

## 2. Gráficos Dinámicos

### 2.1 Gráfico de Barras Agrupadas — Ingresos vs Gastos por Mes
- **Tipo:** Barras agrupadas (Chart.js `bar`)
- **Eje X:** Mes (Ene → Dic)  
- **Series:**
  - 🟢 Ingresos Reales (USD)
  - 🔴 Gastos Ordinarios (USD)
  - 🔵 Resultado Neto (USD)
- **Modo:** Selector Real vs Presupuesto (toggle)

### 2.2 Gráfico de Líneas — Evolución del Resultado Mensual
- **Tipo:** Línea con área (`line` + `fill`)
- **Eje X:** Mes  
- **Serie:** Resultado del Mes Real vs Presupuesto  
- **Highlight:** Meses positivos en verde, negativos en rojo

### 2.3 Gráfico de Dona — Composición de Gastos YTD
- **Tipo:** Doughnut (Chart.js)
- **Segmentos:**
  - Implementación (~14,6%)
  - I&D (~56,9%)
  - Administración (~11,4%)
  - Comercialización (~15,1%)
  - Financieros + Impuestos (~1,9%)

### 2.4 Gráfico de Barras Horizontales — Real vs Presupuesto por Área
- **Tipo:** Barras horizontales apiladas
- **Muestra desviación** positiva/negativa vs presupuesto por categoría

---

## 3. Filtros Interactivos

| Filtro | Tipo UI | Opciones |
|--------|---------|---------|
| **Moneda** | Toggle button | ARS (Pesos) / USD (Dólares) |
| **Período** | Slider / Multi-select | Enero → Diciembre (todos o rango) |
| **Categoría de Gasto** | Checkboxes | Implementación / I&D / Administración / Comercialización / Financieros |
| **Vista Comparativa** | Toggle | Real YTD vs Presupuesto 2025 |

---

## 4. Diseño Visual

### Tema: **Dark Mode Premium**
- **Paleta:**
  - Background: `#0a0f1e` (navy profundo)
  - Surface: `#111827` / `#1f2937`
  - Accent verde: `#10b981` (ingresos/positivo)
  - Accent rojo: `#ef4444` (gastos/negativo)
  - Accent azul: `#3b82f6` (presupuesto)
  - Accent púrpura: `#8b5cf6` (comparativo)
  - Texto: `#f9fafb` / `#d1d5db`
  - Bordes: `rgba(255,255,255,0.08)`

- **Tipografía:** `Inter` (Google Fonts) — weights 400, 500, 600, 700

- **Efectos:**
  - Glassmorphism en tarjetas KPI (`backdrop-filter: blur`)
  - Gradientes sutiles en headers
  - Hover effects con transiciones 300ms
  - Tooltips customizados en gráficos
  - Animaciones de entrada en KPIs (count-up effect)

### Layout Responsive
```
┌─────────────────────────────────────────────────┐
│  HEADER: Logo + Título + Selector Moneda/Período │
├─────────┬─────────┬─────────┬───────────────────┤
│  KPI 1  │  KPI 2  │  KPI 3  │       KPI 4       │
├─────────┴─────────┴─────────┴───────────────────┤
│        Gráfico Barras: Ingresos vs Gastos        │  ← 60% ancho
├──────────────────────────┬──────────────────────┤
│  Gráfico Líneas: Result. │   Dona: Composición  │
├──────────────────────────┴──────────────────────┤
│      Barras Horizontales: Real vs Presupuesto    │
├─────────────────────────────────────────────────┤
│  FOOTER: Datos al: Dic 2025 | TC Oficial         │
└─────────────────────────────────────────────────┘
```

---

## 5. Stack Tecnológico

| Componente | Tecnología | Versión |
|-----------|-----------|---------|
| Markup | **HTML5** semántico | — |
| Estilos | **Tailwind CSS** (CDN) + CSS custom | 3.x |
| Gráficos | **Chart.js** (CDN) | 4.x |
| Fuentes | **Google Fonts** — Inter | — |
| Datos | **Hardcoded JSON** extraído del XLS | — |
| Animaciones | **CSS keyframes** + **JS count-up** | — |

> ⚠️ Todo en un único archivo `index.html` autocontenido (sin dependencias de build).

---

## 6. Archivos a Generar

```
ANTIGRAVITY-NOTEBOOKLM/
└── dashboard/
    └── index.html          ← Dashboard completo (single-file)
```

---

## 7. Datos Clave Embebidos (extraídos del EERR.xlsx hoja 2025)

### Ingresos por Mes (USD Real):
```
Ene: 233.267 | Feb: 134.149 | Mar: 206.799 | Abr: 159.472
May: 192.323 | Jun: 500.212 | Jul: 240.563 | Ago: 306.329
Sep: 341.901 | Oct: 265.455 | Nov: 280.635 | Dic: 405.262
TOTAL YTD: 3.260.131 USD
```

### Gastos Ordinarios por Mes (USD Real):
```
Ene: 187.632 | Feb: 174.526 | Mar: 269.396 | Abr: 204.277
May: 164.440 | Jun: 226.951 | Jul: 131.114 | Ago: 174.501
Sep: 189.039 | Oct: 183.864 | Nov: 181.197 | Dic: 250.718
TOTAL YTD: 2.348.210 USD
```

### Resultado Mensual (USD Real):
```
Ene: 45.635 | Feb: -40.377 | Mar: -62.597 | Abr: -44.805
May: 27.883 | Jun: 273.261 | Jul: 109.450 | Ago: 131.828
Sep: 152.862 | Oct: 81.592 | Nov: 99.437 | Dic: *154.544
TOTAL YTD: 911.921 USD
*Dic proyectado
```

### Composición de Gastos YTD (USD Real):
```
Implementación:    342.639 USD (14,6%)
I&D:             1.337.193 USD (56,9%)
Administración:    267.734 USD (11,4%)
Comercialización:  355.240 USD (15,1%)
Financieros:      -24.041 USD (negativo — ganancia cambiaria)
Impuestos:         69.444 USD (2,0%)
```

---

## 8. Criterios de Aceptación

- [ ] Dashboard carga en menos de 2 segundos
- [ ] Todos los KPIs son correctos vs datos fuente
- [ ] Filtros actualizan todos los gráficos en tiempo real
- [ ] Tooltips muestran valores en ARS y USD simultáneamente
- [ ] Diseño es "scannable" en menos de 10 segundos
- [ ] Responsive: funciona en pantallas ≥ 768px
- [ ] No requiere servidor — abre directamente en browser con `file://`

---

*Plan generado el 24/02/2026 — Pendiente aprobación para proceder con la implementación.*
