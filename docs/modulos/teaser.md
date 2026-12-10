# Módulo: Investment Teaser / Valuation

**Rutas**:  
- `/merlin-eerr/teaser` → `dashboard/teaser_general.html`  
- `/merlin-eerr/valuation` → `dashboard/valuation.html`  
**Actualizado**: 2026-11-19

---

## Descripción

Módulo de presentación de Merlin Data Quality para inversores y procesos de M&A. Genera un Investment Teaser interactivo con las métricas financieras clave, proyecciones de crecimiento y el equity story de la compañía.

El archivo `docs/Merlin_Investment_Teaser_2026.pptx` es la versión offline del mismo contenido.

---

## `teaser_general.html` — Investment Teaser Principal

Documento ejecutivo estilo banca de inversión con las siguientes secciones:

| Sección | Contenido |
|---------|-----------|
| Portada | Nombre, tagline, fecha, disclaimer de confidencialidad |
| Resumen ejecutivo | 3-5 bullets con la propuesta de valor |
| Métricas financieras | Ingresos YTD, EBITDA, ARR, MRR, clientes activos |
| P&L histórico | 2022–2026 en USD con tendencia |
| Proyecciones | 5 años con supuestos de CAGR |
| Clientes | Portfolio de clientes por industria y segmento |
| Equipo | Organigrama de liderazgo |
| LATAM expansion | Oportunidad de mercado por país |
| Valoración | Múltiplos ARR/EBITDA de comparables |

### Uso del skill `build-investment-teaser`

```bash
# Auditar sección específica
/build-investment-teaser financials

# Actualizar con cifras del mes
/build-investment-teaser refresh

# Auditoría completa del teaser
/build-investment-teaser audit
```

El skill sigue el estándar de banca de inversión (Goldman Sachs / JP Morgan format):
- Colores: azul marino #1e3a5f, blanco, gris claro
- Tipografía: Montserrat / sans-serif limpio
- KPIs siempre expresados en USD
- Disclaimer de confidencialidad en todas las páginas

---

## `valuation.html` — Calculadora de Valoración

Herramienta interactiva para calcular rangos de valoración de Merlin basados en múltiplos de mercado SaaS LATAM.

**Métodos de valoración**:

| Método | Input principal | Descripción |
|--------|----------------|-------------|
| ARR Multiple | ARR actual | Múltiplo de ingresos recurrentes anuales (típico: 3x–8x ARR para SaaS LATAM) |
| Revenue Multiple | Ingresos totales | Múltiplo sobre ingresos brutos |
| EBITDA Multiple | EBITDA | Múltiplo de EBITDA (relevante si EBITDA > 0) |
| DCF | Flujo libre de caja proyectado | Valor presente neto a 5 años |

**Comparables de referencia**: empresas SaaS B2B de Data Quality / Compliance en LATAM.

---

## Configuración de proyecciones

Las proyecciones financieras para el teaser se configuran en `datos/config.json`:

```json
{
  "teaser": {
    "baseline_clients_2026": 74,
    "cagr_revenue_pct": 35,
    "cagr_clients_pct": 28,
    "ebitda_margin_target_pct": 22,
    "projection_years": 5,
    "currency": "USD",
    "disclaimer": "Este documento es confidencial..."
  }
}
```

---

## Permisos

| Acción | Mínimo requerido |
|--------|-----------------|
| Ver teaser y valuation | `admin` |
| Editar proyecciones | `admin` |
| Regenerar teaser con `/build-investment-teaser` | `superadmin` |
