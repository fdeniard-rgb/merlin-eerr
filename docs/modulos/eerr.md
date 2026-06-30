# Módulo: Estado de Resultados (EERR)

**Ruta**: `/merlin-eerr/eerr`  
**Archivo**: `dashboard/index.html` (~3277 líneas)

---

## Descripción

Pantalla principal de análisis financiero. Muestra el P&L mensual de las tres entidades del grupo (Argentina, México, EE.UU.) para los años 2025 y 2026, con comparación real vs. presupuesto.

---

## Funcionalidades

### Selector de vista
- **País**: Argentina · México · EE.UU. · Consolidado (Holding)
- **Año**: 2025 · 2026
- **Moneda**: ARS (solo AR) · USD (todas)

### Tabla de P&L
- Filas = cuentas contables agrupadas por sección (Ingresos, Gastos operativos, etc.)
- Columnas = 12 meses + Total anual
- Dos sub-columnas por mes: **Real** y **Presupuesto**
- Color coding: ingresos en verde, gastos en rojo, resultado en azul

### KPI bar (encabezado)
- Ingresos reales acumulados (YTD)
- Gastos reales acumulados (YTD)
- Resultado real (YTD)
- Variación % vs presupuesto

### Gráfico de evolución
- Líneas mensuales: Ingresos real vs. Presupuesto, Gastos real vs. Presupuesto
- Tipo: Chart.js área/línea

### Gráfico de áreas (Argentina)
- Donut con distribución de gastos por área: Implementación, I&D, Administración, Comercial, Financiero, Impuestos

### Insights automáticos
- Generados por `generate_insights()` en `server.py`
- Variaciones MoM (mes sobre mes), máximos y mínimos, comparación vs. presupuesto
- Mostrados como chips de color (verde/rojo/azul)

### Chat IA
- Botón "Preguntar" en la barra superior
- Envía pregunta + contexto financiero del país/año seleccionado al LLM
- Respuesta en streaming (SSE)

### Drill-down de transacciones
- Clic en celda → abre modal con asientos contables del mayor (solo AR)
- Endpoint: `GET /txns?year=...&account=...&from=...&to=...`

---

## Fuente de datos

Todos los datos vienen del archivo `dashboard/data.json`, que se genera con `/api/refresh`.

```javascript
// Carga inicial
const data = await fetch('/api/budget_data?country=AR&budget_year=2026&real_year=2025')
```

### Estructura de data.json para EERR

```json
{
  "arg2026": {
    "label": "Argentina 2026",
    "ingresos": {
      "real": [10000, 12000, ...],      // USD por mes
      "real_ars": [10600000, ...],      // ARS por mes
      "ppto": [11000, 11000, ...]
    },
    "gastos": { "real": [...], "ppto": [...] },
    "resultado": { "real": [...], "ppto": [...] },
    "details": {
      "00_1": {
        "4.1.1/01/01": {
          "name": "Ventas Licencias Cloud",
          "name_en": "Cloud License Sales",
          "vals": [10000, 12000, ...],   // USD
          "vals_ars": [10600000, ...]    // ARS
        }
      }
    },
    "areas": {
      "labels": ["Implementación", "I&D", ...],
      "ppto": [45000, 32000, ...],
      "real": [47000, 33000, ...]
    }
  }
}
```

---

## Cálculo de conversiones de moneda

### Argentina
```
USD = ARS / RATES_2026[mes]
```
Donde `RATES_2026[mes]` es el TC BNA del mes (definido en `server.py`).

### México
```
USD = MXN / RATES_MXN_USD_2026[mes]
```
Donde `RATES_MXN_USD_2026[mes]` es el TC Banxico FIX del mes.

### EE.UU.
Los datos ya están en USD; no hay conversión.

---

## Vista Consolidada (Holding)

Combina AR + MX + US en una sola tabla usando el mapeo definido en `cons_account_map`.

Fuente: `GET /api/cons_budget?budget_year=2026&real_year=2025`

El consolidado:
- Agrupa cuentas de los 3 países usando `cons_account_map`
- Elimina operaciones intercompany si `is_interco=1`
- Expresado en USD

---

## Permisos

| Acción | Mínimo requerido |
|--------|-----------------|
| Ver P&L Argentina | `pl_ar.view` o `superadmin` |
| Ver P&L México | `pl_mx.view` o `superadmin` |
| Ver P&L EE.UU. | `pl_us.view` o `superadmin` |
| Ver Consolidado | `pl_holding.view` o `superadmin` |
| Ver transacciones (mayores) | `user` |
| Chat IA | `user` |

Los módulos que el usuario no tiene permiso para ver no aparecen como botones en el selector.

---

## Secciones del P&L Argentina

| Código | Nombre | Tipo |
|--------|--------|------|
| `00_1` | Ingresos ordinarios | income |
| `01` | Costo de ventas | expense |
| `02` | Gastos de comercialización | expense |
| `03` | Gastos de administración | expense |
| `04` | Gastos financieros | expense |
| `05` | Otros ingresos/egresos | income/expense |
| `06` | Impuestos | expense |
| `07` | Resultado neto | (calculado) |
