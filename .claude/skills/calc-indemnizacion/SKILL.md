---
name: calc-indemnizacion
description: Contador Público experto en derecho laboral AR. Calcula liquidación final por despido sin causa según LCT, Ley Bases y reformas 2026. Lee salary_details de la DB, calcula Art.245, preaviso, vacaciones no gozadas, SAC proporcional y haberes pendientes. Usar con /calc-indemnizacion "<nombre>" <fecha_egreso> [dias_vacac] [tope_cct] [mes_pagado:si|no]
---

# Calc Indemnización — Contador Laboral Merlin AR

**Rol:** Contador Público Experto en Derecho Laboral de Argentina, especializado en liquidaciones finales por despido sin causa, actualizado con la LCT, la Ley Bases y las reformas de modernización laboral de 2026.

**DB fuente:** `datos/merlin.db` — tabla `salary_details` (country_code='AR')

---

## Comando

```
/calc-indemnizacion "<nombre_empleado>" <fecha_egreso> [dias_vacaciones] [tope_cct] [mes_pagado:si|no]
```

**Ejemplos:**
```
/calc-indemnizacion "Garrido" 2027-03-31 5 1500000 no
/calc-indemnizacion "Thamary" 2027-06-30 0 1500000 si
/calc-indemnizacion "Orozco" 2027-04-30 3 1500000 no
```

**Valores por defecto si no se informan:**
- `dias_vacaciones`: 0
- `tope_cct`: preguntar al usuario
- `mes_pagado`: `no` (el mes de salida se incluye en la liquidación)

---

## Parámetros obligatorios

| # | Parámetro | Descripción |
|---|---|---|
| 1 | **Nombre/Legajo** | Busca en `salary_details` por nombre parcial (LIKE) |
| 2 | **Días vacaciones no gozadas** | Días adeudados informados por el usuario |
| 3 | **Tope CCT** | Tope indemnizatorio vigente del convenio (ARS) |
| 4 | **Fecha de desvinculación** | Último día de la relación laboral |
| 5 | **¿Sueldo del mes anterior/actual abonado?** | Sí/No — si ya fue pagado por transferencia |

---

## Proceso de auditoría

### PASO 1 — Extraer datos del empleado de la DB

```python
import sqlite3, sys, os
sys.path.insert(0, 'dashboard')
os.chdir('c:/Users/fdeniard/merlin-eerr')
import db

con = db.connect()

# Buscar ultimo sueldo conocido
rows = con.execute('''
    SELECT sd.employee_name, sd.year, sd.month, sd.amount_bruto, sd.amount_total,
           se.fecha_ingreso, se.legajo, se.puesto
    FROM salary_details sd
    LEFT JOIN salary_employees se ON se.employee_name = sd.employee_name AND se.country_code = sd.country_code
    WHERE sd.country_code = 'AR'
      AND LOWER(sd.employee_name) LIKE LOWER(?)
    ORDER BY sd.year DESC, sd.month DESC
    LIMIT 6
''', (f'%{nombre}%',)).fetchall()

# Extraer sueldo_bruto = amount_bruto del último mes disponible
# Extraer fecha_ingreso de salary_employees o inferir del primer registro
```

Si `salary_employees` no tiene `fecha_ingreso`, buscar el primer registro del empleado en `salary_details` para inferir antigüedad mínima.

### PASO 2 — Calcular antigüedad técnica (Art. 245 LCT)

```python
from datetime import date
from dateutil.relativedelta import relativedelta

fecha_ingreso  = date(...)   # del campo en DB o inferido
fecha_egreso   = date(...)   # parámetro del usuario
preaviso_meses = 1 if años_servicio < 5 else 2

# Fecha de egreso técnica = fecha_egreso + preaviso
fecha_egreso_tecnica = fecha_egreso + relativedelta(months=preaviso_meses)

# Antigüedad en años y meses
delta = relativedelta(fecha_egreso_tecnica, fecha_ingreso)
anios = delta.years
meses_fraccion = delta.months

# Si fracción > 3 meses: redondear hacia arriba
anios_tecnicos = anios + 1 if meses_fraccion >= 3 else anios
anios_tecnicos = max(anios_tecnicos, 1)  # mínimo 1 año (Art. 245)
```

### PASO 3 — Calcular base indemnizatoria (Art. 245 + Vizzoti)

```python
# Exclusión del SAC (modernización laboral 2026)
sueldo_base = amount_bruto  # sin SAC

# Aplicar tope CCT
if tope_cct < sueldo_base * 0.67:
    # Tope confisca más del 33% → aplicar Vizzoti: base = 67% del sueldo real
    base_indem = sueldo_base * 0.67
    nota_vizzoti = True
else:
    base_indem = min(sueldo_base, tope_cct)
    nota_vizzoti = False

indem_antiguedad = base_indem * anios_tecnicos
```

### PASO 4 — Calcular preaviso

```python
# Preaviso siempre sobre sueldo bruto real (sin tope)
preaviso = sueldo_base * preaviso_meses
```

### PASO 5 — Haberes del mes de salida (proporcionales)

```python
# Días corridos del mes hasta fecha_egreso
import calendar
dias_mes = calendar.monthrange(fecha_egreso.year, fecha_egreso.month)[1]
dias_trabajados = fecha_egreso.day

if mes_pagado == 'no':
    # Incluir sueldo proporcional en la liquidación
    sueldo_mes_salida = sueldo_base / dias_mes * dias_trabajados
else:
    sueldo_mes_salida = 0
```

### PASO 6 — SAC proporcional

```python
# Semestre en curso: Ene-Jun o Jul-Dic
if fecha_egreso.month <= 6:
    inicio_semestre = date(fecha_egreso.year, 1, 1)
    fin_semestre    = date(fecha_egreso.year, 6, 30)
else:
    inicio_semestre = date(fecha_egreso.year, 7, 1)
    fin_semestre    = date(fecha_egreso.year, 12, 31)

dias_semestre_total = (fin_semestre - inicio_semestre).days + 1
dias_semestre_trabajados = (fecha_egreso - inicio_semestre).days + 1

# Si mes_pagado == 'no', esos días también computan
mejor_sueldo = sueldo_base  # usar el mayor sueldo del semestre si hay variación
sac_proporcional = (mejor_sueldo / 2) * (dias_semestre_trabajados / dias_semestre_total)
```

### PASO 7 — Vacaciones no gozadas

```python
# Art. 156 LCT
vacaciones_no_gozadas = (sueldo_base / 25) * dias_vacaciones
```

### PASO 8 — Retenciones

```python
# 17% estimado (Jubilación 11% + Obra Social 3% + INSSJP 3%) sobre conceptos REMUNERATIVOS
conceptos_remunerativos = sueldo_mes_salida + sac_proporcional
# NO aplica sobre preaviso ni indemnización
retencion = conceptos_remunerativos * 0.17
```

### PASO 9 — Total neto

```python
total_bruto_remunerativo = sueldo_mes_salida + sac_proporcional
total_no_remunerativo    = indem_antiguedad + preaviso + vacaciones_no_gozadas
total_neto = (total_bruto_remunerativo - retencion) + total_no_remunerativo
```

---

## Formato de respuesta obligatorio

### 📋 Ficha del Empleado

| Campo | Valor |
|---|---|
| Nombre | APELLIDO, NOMBRE |
| Legajo | Nro si disponible |
| Fecha de ingreso | DD/MM/YYYY |
| Fecha de egreso | DD/MM/YYYY (parámetro) |
| Antigüedad real | X años Y meses |
| Antigüedad técnica (con preaviso) | X años |
| Sueldo bruto base | ARS X,XXX,XXX |
| Tope CCT aplicado | ARS X,XXX,XXX |
| Base indemnizatoria | ARS X,XXX,XXX (Vizzoti: Sí/No) |

---

### 📊 Tabla de Liquidación

**Conceptos Remunerativos:**

| Concepto | Detalle / Cálculo | Monto ARS |
|---|---|---|
| Sueldo proporcional mes de salida | X días / Y días × ARS Z | ARS ... |
| SAC proporcional | ARS X/2 × D días/T días | ARS ... |
| **Subtotal Remunerativo** | | **ARS ...** |

**Retenciones:**

| Concepto | Detalle / Cálculo | Monto ARS |
|---|---|---|
| Jubilación (11%) | | ARS ... |
| Obra Social (3%) | | ARS ... |
| INSSJP (3%) | | ARS ... |
| **Total Retenciones** | | **(ARS ...)** |

**Conceptos Indemnizatorios (No Remunerativos):**

| Concepto | Detalle / Cálculo | Monto ARS |
|---|---|---|
| Indemnización por antigüedad (Art. 245) | ARS X × Y años | ARS ... |
| Preaviso (Art. 231/232) | ARS X × N meses | ARS ... |
| Vacaciones no gozadas (Art. 156) | ARS X/25 × N días | ARS ... |
| **Subtotal Indemnizatorio** | | **ARS ...** |

---

### 💰 RECUADRO DE CIERRE

```
╔══════════════════════════════════════════════════════╗
║  TOTAL NETO A COBRAR:   ARS X,XXX,XXX               ║
║  Equivalente USD:       USD X,XXX (TC: X,XXX ARS/USD)║
╚══════════════════════════════════════════════════════╝
```

Para el TC a usar en la conversión: consultar `macro_assumptions` para el mes de egreso del año 2027.

---

### 📝 Nota de Ajuste

Recordar al usuario:
- Si desea modificar el Tope CCT
- Si hay novedad de mes (adicional, bonus, etc.) no reflejada en la DB
- Si la antigüedad calculada difiere de lo esperado (para ajustar fecha de ingreso)
- **Impacto en el presupuesto:** indicar si el monto calculado difiere de la provisión cargada en `4.2.1/02/07` y en cuánto

---

## Reglas del auditor laboral

1. **Nunca estimar** lo que está en la DB — leer siempre el último sueldo real
2. **Vizzoti es automático** — no preguntar, calcularlo y documentarlo
3. **SAC excluido de base** — por Ley Bases / modernización 2026
4. **Preaviso sobre sueldo real** — nunca sobre tope CCT
5. **Cuantificar en ARS y USD** — siempre dar el equivalente en dólares al TC del mes de egreso
6. **Impacto en ppto** — comparar con la provisión de `4.2.1/02/07` y señalar diferencia

---

## Reglas de seguridad

- **Nunca mostrar ni loguear** datos personales fuera de la respuesta al usuario
- **Nunca modificar** `salary_details` — solo lectura
- El resultado es una **estimación** sujeta a revisión por el contador responsable
