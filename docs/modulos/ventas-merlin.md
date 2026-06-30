# Módulo: Ventas Merlin

**Ruta**: `/merlin-eerr/ventas-merlin`  
**Archivo**: `dashboard/ventas_merlin.html`  
**Actualizado**: 2026-06-09

---

## Descripción

Panel de análisis comercial de Merlin Data Quality. Consolida las ventas de todos los clientes activos e históricos, permite administrar el catálogo de clientes e industrias, y ofrece múltiples vistas analíticas: KPIs, heatmap, retención, recurrencia y reporte multi-año en PDF.

A diferencia del módulo de Ventas USA (entrada manual por factura), este módulo trabaja con la entidad `merlin_sales` que centraliza ventas de las tres entidades del grupo (AR / MX / US) bajo una taxonomía unificada.

---

## Tabs y funcionalidades

### 1. Resumen

Vista ejecutiva del año seleccionado.

**KPI cards**

| KPI | Descripción |
|-----|-------------|
| Total YTD | Ingresos acumulados del año en USD |
| MRR | Monthly Recurring Revenue (último mes con datos) |
| ARR | MRR × 12 |
| Clientes activos | Clientes con al menos una venta en el año |
| Crecimiento MoM | Variación % respecto al mes anterior |

**Gráficos**

- **Tendencia mensual**: Barras comparando año actual vs. año anterior
- **Participación por cliente**: Donut con los 10 principales y "Otros"
- **Por industria**: Barras horizontales (usando colores de `merlin_industries`)
- **Por producto**: Desglose por `product_type` (licencia, implementación, licencia_payg, etc.)
- **Por entidad**: Desglose AR / MX / US

---

### 2. Clientes

Vista de todos los clientes del sistema, con métricas del año seleccionado superpuestas.

**Importante**: la lista de clientes es independiente del año. Siempre muestra los 63+ clientes registrados, independientemente de si tuvieron ventas en el año activo. Los clientes sin ventas en el año seleccionado se muestran con fila atenuada y valores "—".

#### Filtros

| Filtro | Tipo | Descripción |
|--------|------|-------------|
| Industria | Select | Filtra por código de industria |
| Segmento | Select | Enterprise / Mid-Market / SMB |
| País | Select | AR / MX / US |
| Nombre | Text | Búsqueda libre |

Los filtros actúan sobre la tabla **y** sobre el heatmap simultáneamente.

#### Tabla de clientes

Columnas: `#` · Cliente · País · Industria · Segmento · Ventas USD · % Total · Meses activos · Ticket promedio · Primer mes · Activo

- Clientes con ventas en el año: fila normal con datos completos
- Clientes sin ventas en el año: fila atenuada, "(inactivo)" junto al nombre, celdas de métricas con "—"
- Pie: `N clientes (M con ventas en YYYY)`
- Botones Editar (✏) y Eliminar (✕) disponibles para admins

#### Mapa de calor (heatmap)

Grilla cliente × mes mostrando el monto USD de cada celda con escala de color:

- Blanco → amarillo → naranja → rojo (intensidad = monto)
- Valores negativos (NC/NCM) en rojo
- Fila de totales al pie recalculada según los filtros activos
- El heatmap se actualiza en tiempo real al aplicar cualquier filtro

#### Detalle de Ventas por Año

Tabla multi-año en la misma pestaña. Carga datos de 2022 a 2026 en paralelo (5 requests simultáneos) y muestra:

| Columna | Descripción |
|---------|-------------|
| # | Número de fila |
| Cliente | Nombre del cliente |
| Industria | Nombre de la industria |
| YYYY USD | Total vendido en el año (USD) |
| YYYY % | Participación sobre el total de ese año |
| Total | Suma de todos los años |

- Ordenado por Total descendente
- Porcentajes como enteros (ej.: `16%`, no `16.0%`)
- El Total de cada año aparece en la fila de pie
- Botón **Exportar PDF** genera el mismo formato como documento descargable

---

### 3. Recurrencia

Análisis de retención y cohorts.

| Sección | Descripción |
|---------|-------------|
| Tasa de retención | % de clientes del año anterior que volvieron a comprar |
| % Recurrente | % del MRR proveniente de clientes recurrentes |
| Evolución MRR | Gráfico de tendencia de ingresos recurrentes mes a mes |
| Nuevos vs. retenidos vs. churned | Clasificación mensual de clientes |
| Análisis de churn | Clientes que dejaron de comprar con último mes registrado |

---

### 4. Ventas

Log de transacciones individuales con filtros.

**Filtros**: Año · Mes · Cliente · Entidad · Tipo de producto · Solo recurrentes

**Tabla**: Fecha · Factura # · Entidad · Cliente · Tipo · Moneda · Monto local · Monto USD · Recurrente · Acciones

**Botón "Nueva venta"** (admins): Abre modal con campos:

| Campo | Tipo | Descripción |
|-------|------|-------------|
| Año | Number | Año de la venta |
| Mes | Select | 1–12 |
| Fecha de factura | Date | Fecha de emisión |
| Entidad | Select | AR / MX / US |
| Cliente | Select | De `merlin_clients` |
| Tipo de producto | Select | licencia, implementacion, licencia_payg, etc. |
| Moneda | Select | ARS / MXN / USD |
| Monto local | Number | En la moneda de la factura |
| Monto USD | Number | Convertido a USD |
| Factura # | Text | Número de comprobante |
| ¿Recurrente? | Checkbox | Flag de ingreso recurrente |

---

### 5. Industrias

ABM del catálogo de industrias. Solo visible para admins.

**Tabla de industrias**

Columnas: Código · Nombre ES · Nombre EN · Color · Clientes · Estado · Acciones

**Crear / Editar industria** (modal):

| Campo | Descripción |
|-------|-------------|
| Código | Identificador único (slug). Ej: `fintech`, `banking` |
| Nombre ES | Nombre en español |
| Nombre EN | Nombre en inglés |
| Color | Color hex (#RRGGBB) — se aplica en gráficos |
| Estado | Activa / Inactiva |

**Eliminar**: Bloqueado si algún cliente usa la industria. Retorna `409 Conflict` con mensaje.

**Industrias predefinidas**

| Código | ES | EN | Color |
|--------|----|----|-------|
| automotive | Automotriz | Automotive | #f97316 |
| banking | Banca | Banking | #3b82f6 |
| fintech | Fintech | Fintech | #8b5cf6 |
| health | Salud | Health | #10b981 |
| healthcare | Salud / Healthcare | Healthcare | #059669 |
| insurance | Seguros | Insurance | #06b6d4 |
| media | Medios | Media | #f59e0b |
| other | Otros | Other | #94a3b8 |
| retail | Retail | Retail | #ec4899 |
| telecom | Telecomunicaciones | Telecom | #6366f1 |
| utilities | Utilities | Utilities | #84cc16 |

---

## Reglas de negocio

### Conversión ARS → USD

Las ventas de entidad `AR` se convierten usando el TC del mes correspondiente de la tabla `exchange_rates`. Si no hay TC para ese mes, se aplica el fallback hardcodeado en `server.py`.

Para 2026, en ausencia de TC oficial, se usa **1 500 ARS/USD** como referencia interna.

### Notas de Crédito (NC / NCM)

Las facturas y sus NC siguen esta regla contable:

- **Misma cuenta-mes**: NC cancela la FC → ambas se omiten del reporte (monto neto = 0)
- **Mes diferente (cross-month NCM)**: Se registra la NC como entrada negativa en el mes en que aparece la NC, **no** en el mes de la factura original

Esto garantiza que el total del módulo Ventas coincida con el Estado de Resultados (EERR) cuando se filtra por entidad `AR`.

### Filtro de entidad

El selector **Entidad** (AR / MX / US / todos) en la barra de filtros afecta:
- Los KPIs del tab Resumen
- El heatmap
- El Detalle de Ventas por Año
- El PDF exportado

El filtro por defecto es `AR` para mantener consistencia con el EERR.

---

## Reporte PDF multi-año

**Formato**: Landscape A4 (297 × 210 mm)  
**Generado con**: jsPDF + jsPDF-AutoTable (CDN)

**Estructura**

```
┌─────────────────────────────────────────────────────────────┐
│ Reporte de Clientes — Ingresos por Año            [header]  │
│ Ventas Merlin Data Quality                                   │
│ Generado: 09/06/2026 | 63 clientes                          │
│ Totales empresa: 2022: $0 | 2023: $0 | 2024: $0 | ...       │
├───┬──────────────┬───────────┬────────┬────────┬─────────────┤
│ # │ Cliente      │ Industria │  2022  │  2023  │    Total    │
│   │              │           │USD │ % │USD │ % │             │
├───┼──────────────┼───────────┼────────┼────────┼─────────────┤
│ 1 │ Cliente A    │ Fintech   │    $0  │   0%   │  $350,000   │
│ 2 │ Cliente B    │ Banking   │    —   │   —    │  $280,000   │
├───┼──────────────┼───────────┼────────┼────────┼─────────────┤
│   │ TOTAL        │           │  $xxx  │  xx%   │  $xxx,xxx   │
└───┴──────────────┴───────────┴────────┴────────┴─────────────┘
```

**Columnas**

| Col | Ancho | Descripción |
|-----|-------|-------------|
| # | 8 mm | Número de fila |
| Cliente | 48 mm | Nombre del cliente |
| Industria | 22 mm | Nombre en español |
| YYYY USD | 17 mm × 5 | Monto del año |
| YYYY % | 10 mm × 5 | % sobre total del año (entero) |
| Total | 22 mm | Suma de todos los años |

**Lógica del PDF**

1. Reutiliza `_myData` si ya está cargado (sin re-fetch)
2. Si `_myData` es null, hace 5 requests en paralelo con `Promise.all()`
3. Respeta los filtros activos (industria, segmento, país, nombre)
4. Excluye clientes sin ventas en ningún año
5. Ordena por Total descendente

---

## Flujo de datos en el frontend

```
init()
  ├── loadAnalytics(year)          → /api/merlin/analytics?year=Y&entity=E
  ├── loadClients()                → /api/merlin/clients
  ├── loadIndustries()             → /api/merlin/industries
  └── loadMultiYearData()          → Promise.all x5 años

setYear(y) / onEntityFilterChange()
  └── loadAnalytics(y)
      └── renderAll(data)
          ├── renderKPIs()
          ├── renderCharts()
          ├── applyClientFilter()
          │   ├── renderClientTable()
          │   ├── renderHeatmapFiltered()
          │   └── renderMultiYearGrid()
          ├── renderRecurrence()
          └── renderSalesList()

applyClientFilter()
  ├── Merges clients_list (todos) con by_client (año activo)
  ├── Aplica filtros: industria, segmento, país, nombre
  ├── Actualiza _filteredClients
  └── Renderiza tabla + heatmap + grid

exportClientsPDF()
  ├── Usa _myData si disponible (sin re-fetch)
  ├── Construye rows con yv[], yp[], total
  ├── Ordena por total desc
  └── Genera PDF landscape A4
```

---

## API

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/merlin/analytics` | User | Analytics completo del año. Query: `?year=2026&entity=AR` |
| GET | `/api/merlin/clients` | User | Todos los clientes con is_active |
| GET | `/api/merlin/industries` | User | Catálogo de industrias ordenado por nombre_es |
| GET | `/api/merlin/sales` | User | Transacciones con filtros de año/mes |
| POST | `/api/merlin/clients/save` | Admin | Crea/actualiza cliente |
| POST | `/api/merlin/clients/delete` | Admin | Elimina cliente (requiere sin ventas) |
| POST | `/api/merlin/industries/save` | Admin | Crea/actualiza industria |
| POST | `/api/merlin/industries/delete` | Admin | Elimina industria (bloquea si hay clientes) |
| POST | `/api/merlin/sales/save` | Admin | Crea/actualiza venta |
| POST | `/api/merlin/sales/delete` | Admin | Elimina venta |

### Respuesta de `/api/merlin/analytics`

```json
{
  "kpis": {
    "total_ytd": 695840,
    "mrr": 115200,
    "arr": 1382400,
    "active_clients": 23,
    "mom_growth": 12.5
  },
  "monthly": [
    {"month": 1, "total": 98000, "prior_year": 75000},
    {"month": 2, "total": 102000, "prior_year": 81000}
  ],
  "by_client": [
    {
      "client_id": 5,
      "client_name": "CLARO ARGENTINA",
      "total": 125000,
      "pct": 17.97,
      "months_active": 4,
      "avg_ticket": 31250,
      "first_month": 1,
      "last_month": 4,
      "sales_count": 4
    }
  ],
  "by_industry": [
    {"industry": "telecom", "total": 210000, "pct": 30.18}
  ],
  "by_product": [
    {"product_type": "licencia", "total": 520000, "pct": 74.7}
  ],
  "by_entity": [
    {"entity": "AR", "total": 695840, "pct": 100.0}
  ],
  "heatmap": {
    "5": [98000, 102000, 115000, 125000, 0, 0, 0, 0, 0, 0, 0, 0]
  },
  "concentration": {
    "top1": 17.97,
    "top3": 45.2,
    "top5": 62.8
  },
  "recurrence": {
    "retention_rate": 78.5,
    "mrr_pct": 82.3,
    "new_clients": 3,
    "retained_clients": 18,
    "churned_clients": 2
  },
  "clients_list": [
    {"id": 5, "name": "CLARO ARGENTINA", "industry": "telecom", "segment": "Enterprise", "country_code": "AR", "is_active": 1}
  ]
}
```

---

## Tablas en BD

### `merlin_clients`

```sql
CREATE TABLE merlin_clients (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT NOT NULL UNIQUE,
    country_code TEXT NOT NULL DEFAULT 'AR',
    industry     TEXT NOT NULL DEFAULT 'other',
    segment      TEXT NOT NULL DEFAULT '',
    is_active    INTEGER NOT NULL DEFAULT 1,
    notes        TEXT,
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```

### `merlin_sales`

```sql
CREATE TABLE merlin_sales (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    year           INTEGER NOT NULL,
    month          INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    invoice_date   TEXT,
    entity         TEXT NOT NULL DEFAULT 'AR',   -- 'AR', 'MX', 'US'
    client_id      INTEGER NOT NULL REFERENCES merlin_clients(id),
    product_type   TEXT NOT NULL DEFAULT 'licencia',
    description    TEXT,
    currency       TEXT NOT NULL DEFAULT 'ARS',  -- 'ARS', 'MXN', 'USD'
    amount_local   REAL NOT NULL DEFAULT 0,
    amount_usd     REAL NOT NULL DEFAULT 0,
    invoice_number TEXT,
    is_recurring   INTEGER NOT NULL DEFAULT 0,   -- 1 = ingreso recurrente
    created_at     TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
CREATE INDEX idx_merlin_sales_period ON merlin_sales(year, month);
CREATE INDEX idx_merlin_sales_client ON merlin_sales(client_id);
```

### `merlin_industries`

```sql
CREATE TABLE merlin_industries (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    code       TEXT NOT NULL UNIQUE,
    name_es    TEXT NOT NULL,
    name_en    TEXT NOT NULL DEFAULT '',
    color      TEXT NOT NULL DEFAULT '#94a3b8',
    is_active  INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```

---

## Permisos

| Acción | Mínimo requerido |
|--------|-----------------|
| Ver analytics, clientes, ventas | `user` |
| Crear / editar / eliminar clientes | `admin` |
| Crear / editar / eliminar ventas | `admin` |
| Gestionar industrias | `admin` |
| Exportar PDF | `user` |

---

## Variables globales relevantes (JS)

```javascript
const _MY_YEARS = [2022, 2023, 2024, 2025, 2026];   // Años para el grid y PDF multi-año
let _myData = null;      // Cache de analytics por año: {2026: {map: {id: total}, total: 695840}}
let _filteredClients = []; // Lista de clientes actualmente visible (post-filtros)
let _data = null;        // Respuesta de /api/merlin/analytics del año activo
let _year = 2026;        // Año seleccionado
let IND_LABEL = {};      // {code: name_es} — poblado desde merlin_industries
let IND_COLOR = {};      // {code: hex} — poblado desde merlin_industries
```

---

## Notas técnicas

- Los gráficos usan **Chart.js 4.4.0** (CDN)
- El PDF usa **jsPDF 2.5.1 + jsPDF-AutoTable 3.8.2** (CDN)
- El heatmap se reconstruye con `_renderHeatmapCore()` que recibe la lista filtrada; no se llama `renderHeatmap(d)` desde `renderAll()` para evitar sobreescribir el estado de filtrado
- `loadMultiYearData()` se ejecuta una sola vez en `init()` y se re-ejecuta si cambia el filtro de entidad; el resultado queda en `_myData` para que `exportClientsPDF()` lo reutilice sin re-fetch
