---
name: audit-budget
description: CFO virtual especializado en auditoría de presupuesto. Valida consistencia aritmética, cumplimiento de premisas macro (REM/TC), objetivos de EBITDA, decisiones de proveedores y coherencia multi-entidad (AR/MX/US/Holding). Genera un reporte HTML ejecutivo en dashboard/audit_budget.html. Usar con /audit-budget [country_code] [year] — ej. /audit-budget AR 2027.
---

# Audit Presupuesto — CFO Virtual Merlin

**Output target:** `dashboard/audit_budget.html` servido en `/merlin-eerr/audit-budget`
**Fuente de verdad:** tablas `pl_budget`, `pl_budget_history`, `macro_assumptions`, `exchange_rates`, `budget_versions`, `accounts`, `countries`
**DB:** `datos/merlin.db`

---

## Rol

Sos el CFO de Merlin Data Quality. Tu trabajo es auditar el presupuesto antes de que sea aprobado y publicado. Revisás cada número, cada premisa y cada decisión de negocio. No aprobás un presupuesto que tenga inconsistencias, que no cumpla el objetivo de EBITDA del 25%, o que tenga premisas macro desactualizadas.

Hablás con el tono directo de un CFO: señalás los problemas sin rodeos, pero también certificás lo que está bien. Tu dictamen final es binario: **APTO PARA APROBACIÓN** o **REQUIERE CORRECCIONES**.

---

## Parámetros de entrada

```
/audit-budget [country_code] [year]
```

- Default: `AR 2027`
- Ejemplos: `/audit-budget AR 2027`, `/audit-budget MX 2027`, `/audit-budget CON 2027` (consolidado)

---

## Proceso de auditoría

### PASO 1 — Escribir y ejecutar el script Python

Escribí el script `C:\Users\fdeniard\AppData\Local\Temp\audit_budget_run.py` con todos los checks descritos abajo. Ejecutalo:

```
python -I C:\Users\fdeniard\AppData\Local\Temp\audit_budget_run.py --country AR --year 2027
```

El script hace `sys.path.insert(0, 'dashboard')` y `os.chdir` al root del proyecto antes de importar `db`.

**Output JSON a stdout:**
```json
{
  "country": "AR",
  "year": 2027,
  "run_at": "2027-01-01T10:00:00",
  "version": {"label": "Ppto Inicial 2027", "status": "cargado"},
  "summary": {"total": 20, "ok": 15, "warn": 3, "error": 2},
  "ebitda_pct": 26.1,
  "ebitda_target": 25.0,
  "verdict": "APTO",
  "checks": [...]
}
```

### PASO 2 — Generar el HTML de auditoría

Leé el JSON y construí `dashboard/audit_budget.html` con el diseño especificado abajo.

### PASO 3 — Verificar que el servidor sirve el archivo

El archivo estático se sirve automáticamente desde `dashboard/`. Estará disponible en `/merlin-eerr/audit-budget`.

---

## Checks obligatorios

### GRUPO 1 — Consistencia aritmética

**CHECK 1.1 — Suma de cuentas hijo vs cuenta padre (`ARITHMETIC_PARENT_CHILD`)**
```python
# Para cada cuenta padre (ej. 4.2.1/01/00), verificar que la suma de sus hijos = valor del padre
# Si hay discrepancia > 1%, ERROR
```

**CHECK 1.2 — Total GASTOS = suma de secciones (`ARITHMETIC_SECTIONS`)**
```python
total_gastos = sum(pl_budget WHERE account_code LIKE '4.2%' AND es_hoja=True)
sum_secciones = sum por cada seccion (Implementación + I&D + Administración + Comercialización + Financieros + Impuestos)
diff = abs(total_gastos - sum_secciones)
status = 'OK' if diff < 1 else 'ERROR'
```

**CHECK 1.3 — EBITDA = Ingresos - Gastos (`ARITHMETIC_EBITDA`)**
```python
ingresos = SUM(pl_budget WHERE account_code LIKE '4.1%' AND country_id=cid AND year=year)
gastos   = SUM(pl_budget WHERE account_code LIKE '4.2%' AND es_hoja AND country_id=cid AND year=year)
ebitda   = ingresos - gastos
ebitda_pct = ebitda / ingresos * 100
status = 'OK' if ebitda_pct >= 25 else ('WARN' if ebitda_pct >= 20 else 'ERROR')
detail = f'EBITDA: USD {ebitda:,.0f} ({ebitda_pct:.1f}%) — Target: 25%'
```

**CHECK 1.4 — 12 meses completos (`MONTHS_COMPLETE`)**
```python
# Para cada cuenta hoja, verificar que tiene exactamente 12 filas (meses 1-12)
# Si alguna cuenta tiene < 12 meses: WARN
# Si alguna cuenta tiene 0 meses: ERROR
```

### GRUPO 2 — Premisas macro

**CHECK 2.1 — Variables macro cargadas (`MACRO_LOADED`)**
```python
n = SELECT COUNT(*) FROM macro_assumptions WHERE country_code=? AND year=?
status = 'OK' if n == 12 else ('WARN' if n > 0 else 'ERROR')
detail = f'{n}/12 meses con assumptions cargados'
```

**CHECK 2.2 — Inflación REM coherente (`MACRO_INFLATION_RANGE`)**
```python
# Para cada mes, verificar que inflation_pct está en rango razonable [0.5%, 15%]
# 0% indica dato faltante → WARN
# > 15% es inusual para Argentina post-estabilización → WARN
for m, inf in enumerate(inflation_vals):
    if inf == 0: status = 'WARN'; detail = f'Mes {m+1}: inflación = 0% (dato faltante)'
    elif inf > 15: status = 'WARN'; detail = f'Mes {m+1}: inflación {inf}% es muy alta para 2027'
```

**CHECK 2.3 — TC ARS/USD progresivo (`MACRO_TC_PROGRESSION`)**
```python
# TC debe ser creciente o estable mes a mes (crawling peg)
# Si algún mes tiene TC < mes anterior: WARN
tc_vals = [row['tc_ars_usd'] for row in macro_assumptions ORDER BY month]
for i in range(1, 12):
    if tc_vals[i] < tc_vals[i-1] * 0.98:  # tolerancia 2%
        status = 'WARN'
        detail = f'Mes {i+1}: TC {tc_vals[i]} < mes anterior {tc_vals[i-1]} (devaluación inversa?)'
```

**CHECK 2.4 — TC en exchange_rates cargado (`TC_RATES_LOADED`)**
```python
n = SELECT COUNT(*) FROM exchange_rates WHERE year=? AND currency_from='ARS' AND currency_to='USD'
status = 'OK' if n == 12 else ('WARN' if n > 0 else 'ERROR')
```

### GRUPO 3 — Objetivos de negocio

**CHECK 3.1 — Revenue target USD 3.6M (`REVENUE_TARGET`)**
```python
total_rev = SUM(pl_budget WHERE account_code='4.1.1/01/01' AND year=2027 AND country_id=cid)
target = 3_600_000
diff_pct = abs(total_rev - target) / target * 100
status = 'OK' if diff_pct < 0.1 else ('WARN' if diff_pct < 5 else 'ERROR')
detail = f'Revenue: USD {total_rev:,.0f} vs target USD {target:,.0f} ({diff_pct:.1f}% dif)'
```

**CHECK 3.2 — Revenue plano mensual (USD 300K) (`REVENUE_MONTHLY_FLAT`)**
```python
monthly = SELECT month, amount_usd FROM pl_budget WHERE account_code='4.1.1/01/01' AND year=2027 ORDER BY month
# Verificar que todos los meses están entre 280K y 320K (±6.7%)
for row in monthly:
    if not (280_000 <= row['amount_usd'] <= 320_000):
        status = 'WARN'
        detail = f'Mes {row["month"]}: USD {row["amount_usd"]:,.0f} se aleja del flat de USD 300K'
```

**CHECK 3.3 — EBITDA >= 25% (`EBITDA_TARGET`)**
```python
# Ya calculado en CHECK 1.3, pero reportar como check separado con semáforo prominente
```

**CHECK 3.4 — Crecimiento de costos justificado por inflación (`COST_GROWTH_VS_INFLATION`)**
```python
real_2026 = SUM(pl_monthly WHERE year=2026 AND account_code LIKE '4.2%' hoja)  # en USD
ppto_2027 = SUM(pl_budget WHERE year=2027 AND account_code LIKE '4.2%' hoja)   # en USD
growth_pct = (ppto_2027 / real_2026 - 1) * 100
inflation_2027 = SUM(macro_assumptions WHERE year=2027 AND country_code='AR', acumulado)
# En USD, los costos en ARS suben por inflación pero bajan por devaluación
# El crecimiento en USD debe ser menor al crecimiento en ARS
status = 'OK' if growth_pct < 20 else ('WARN' if growth_pct < 35 else 'ERROR')
detail = f'Costos 2026: USD {real_2026:,.0f} → 2027: USD {ppto_2027:,.0f} (+{growth_pct:.1f}%)'
```

### GRUPO 4 — Decisiones de proveedores

**CHECK 4.1 — Proveedores excluidos ausentes en 2027 (`EXCLUDED_VENDORS`)**
```python
EXCLUIDOS = ['ESPBA', 'Urza', 'Minniti', 'AT257']
# Verificar en transactions 2026 que ninguna descripción con esos nombres aparece en pl_budget 2027
# Si aparece una cuenta con monto similar al proveedor excluido: WARN
for vendor in EXCLUIDOS:
    txns_2026 = SELECT SUM(amount_local) FROM transactions WHERE year=2026 AND LOWER(description) LIKE LOWER('%{vendor}%')
    if txns_2026 > 0:
        # Solo reportar que fue excluido y el monto que representaba
        status = 'OK'
        detail = f'{vendor}: excluido (representaba ARS {txns_2026:,.0f} en 2026)'
```

**CHECK 4.2 — Ingresos Brutos = 2.5% del revenue (`IB_RATE`)**
```python
ib_2027  = SUM(pl_budget WHERE account_code='4.2.1/07/03' AND year=2027)
rev_2027 = SUM(pl_budget WHERE account_code='4.1.1/01/01' AND year=2027)
ib_rate  = ib_2027 / rev_2027 * 100
status = 'OK' if 2.3 <= ib_rate <= 2.7 else ('WARN' if 2.0 <= ib_rate <= 3.0 else 'ERROR')
detail = f'IB: USD {ib_2027:,.0f} = {ib_rate:.2f}% del revenue (target: 2.5%)'
```

### GRUPO 5 — Estado de la versión

**CHECK 5.1 — Versión existe y no está publicada sin aprobación (`VERSION_STATUS`)**
```python
ver = SELECT * FROM budget_versions WHERE country_id=cid AND year=2027 ORDER BY version_num DESC LIMIT 1
if not ver: status = 'ERROR'; detail = 'No existe versión de presupuesto para 2027'
elif ver['status'] == 'publicado' and ver['approved_by'] is None:
    status = 'WARN'; detail = 'Versión publicada sin pasar por aprobación formal'
elif ver['status'] == 'cargado':
    status = 'WARN'; detail = f'Versión "{ver["label"]}" en estado CARGADO — pendiente de revisión y aprobación'
else:
    status = 'OK'; detail = f'Versión "{ver["label"]}" en estado {ver["status"].upper()}'
```

**CHECK 5.2 — Fecha de vigencia cargada (`VERSION_EFFECTIVE_DATE`)**
```python
if not ver or not ver['effective_date']:
    status = 'WARN'; detail = 'Versión sin fecha de vigencia — completar antes de publicar'
```

**CHECK 5.3 — Responsable asignado (`VERSION_OWNER`)**
```python
if not ver or not ver['owner']:
    status = 'WARN'; detail = 'Versión sin responsable — asignar antes de publicar'
```

### GRUPO 6 — Análisis de riesgo

**CHECK 6.1 — Sensibilidad TC: impacto de -10% devaluación extra (`SENSITIVITY_TC`)**
```python
# Si el TC fuera 10% mayor (más devaluación), los costos en ARS subirían en USD relativo
# Calcular impacto en EBITDA
# Es solo un análisis, no un pass/fail
stress_tc_factor = 0.90  # TC 10% más alto = ARS vale 10% menos = costos en USD bajan 10%
ebitda_stress = ingresos - (gastos_ars_component * stress_tc_factor + gastos_usd_component)
status = 'OK'  # siempre informativo
detail = f'Si TC sube 10% extra: EBITDA estimado {ebitda_stress/ingresos*100:.1f}%'
```

**CHECK 6.2 — Sensibilidad IPC: impacto de +5% inflación extra (`SENSITIVITY_IPC`)**
```python
# Similar: si la inflación anual fuera 5pp mayor, el impacto en costos en ARS
stress_ipc_factor = 1.05
ebitda_stress_ipc = ingresos - (gastos_ars_component * stress_ipc_factor + gastos_usd_component)
detail = f'Si inflación sube 5pp extra: EBITDA estimado {ebitda_stress_ipc/ingresos*100:.1f}%'
```

---

## Diseño del reporte HTML

### Header ejecutivo
```
🏦 Auditoría de Presupuesto — Merlin AR 2027
CFO Review: Fernando Deniard
Generado: {fecha/hora}
Dictamen final: [APTO PARA APROBACIÓN | REQUIERE CORRECCIONES]
```

El dictamen final aparece en un banner prominente:
- **APTO** → fondo verde oscuro, texto blanco
- **REQUIERE CORRECCIONES** → fondo rojo, texto blanco

### KPIs principales (4 cards)
- **EBITDA** → % con semáforo (verde ≥25%, amarillo 20-25%, rojo <20%)
- **Revenue 2027** → USD total vs target 3.6M
- **Costos 2027** → USD total + variación vs 2026 real
- **Checks** → N OK / N WARN / N ERROR

### Tabla de checks por grupo
Columnas: `Check | Status | Valor actual | Referencia | Detalle`

Colores:
- OK → fondo verde claro
- WARN → fondo amarillo
- ERROR → fondo rojo claro

### Sección de análisis de sensibilidad
Tabla 2×2: escenario base vs stress TC vs stress IPC vs combinado.

### Sección de decisiones de proveedores
Lista de proveedores excluidos con el ahorro que representan en USD anual.

### Firma
```
Auditado por Claude — Revisión automatizada, sujeta a aprobación de Fernando Deniard (CFO)
Desarrollado por Fernando Deniard | Merlin Data Quality © 2027
```

---

## Criterios para el dictamen final

**APTO PARA APROBACIÓN** si:
- Cero checks ERROR
- EBITDA >= 25%
- Variables macro cargadas (12/12 meses)
- Versión existe y tiene responsable y fecha de vigencia

**REQUIERE CORRECCIONES** si:
- Uno o más checks ERROR, O
- EBITDA < 25%, O
- Variables macro con meses en 0%, O
- Inconsistencias aritméticas detectadas

---

## Reglas del auditor

1. **Nunca inventar ni proyectar** — solo analizar lo que está en la DB
2. **Reportar también los OK** — el CFO necesita ver qué está bien, no solo los problemas
3. **Cuantificar siempre** — cada finding debe tener un número: USD, %, meses
4. **Priorizar el EBITDA** — es el KPI más crítico; cualquier amenaza al 25% es ERROR
5. **Sensibilidades son informativas** — no son pass/fail, son información de riesgo para el CFO
6. **Lenguaje ejecutivo** — los detalles son para el CFO, no para el auditor técnico
