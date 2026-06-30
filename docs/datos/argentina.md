# Datos Argentina

---

## Fuentes de datos

| Archivo | Contenido | Frecuencia |
|---------|-----------|-----------|
| `datos/AR/MM-YYYY-BP.pdf` | Balance de Prueba mensual | Mensual |
| `datos/AR/MM-YYYY-Mayores.pdf` | Libro Mayor mensual | Mensual |
| `datos/AR/Detalle Sueldos.xlsx` | Nómina detallada por empleado | Mensual (nueva hoja) |
| `datos/AR/PPTO-2026-AR.xlsx` | Presupuesto 2026 | Una vez (o al revisarlo) |

---

## Balance de Prueba (BP)

### Nombre de archivo
```
01-2026-BP.pdf   (Enero 2026)
02-2026-BP.pdf   (Febrero 2026)
...
12-2026-BP.pdf   (Diciembre 2026)
```

### Función de parsing
```python
# server.py
extract_pdf(path: str) -> dict
```

### Qué extrae

El BP es un balance de saldos por cuenta contable. El parser busca patrones como:

```
4.1.1/01/01   Ventas Licencias Cloud          1.234.567,89
4.2.1/01/01   Remuneraciones y sueldos        (987.654,32)   ← paréntesis = negativo
```

Retorna:
```python
{
  'ingresos': 1234567.89,    # Suma de cuentas de ingreso (ARS)
  'gastos': 987654.32,       # Suma de cuentas de gasto (ARS)
  'res': 246913.57,          # Resultado
  'areas': [                 # 6 áreas de gasto: Impl, I&D, Admin, Comercial, Finan, Impuestos
    {'label': 'Implementación', 'real': 45000.0, 'ppto': 44000.0},
    ...
  ],
  'det': {                   # Detalle por sección y cuenta
    '00_1': {
      '4.1.1/01/01': {'name': 'Ventas Licencias Cloud', 'val': 1234567.89}
    },
    '01': {
      '4.2.1/01/01': {'name': 'Remuneraciones y sueldos', 'val': 987654.32}
    }
  }
}
```

### Manejo de números

El parser `parse_num(s)` maneja los formatos del sistema contable:
- `1.234.567,89` → `1234567.89` (miles con punto, decimales con coma)
- `(123,45)` → `-123.45` (negativo entre paréntesis)
- `1234567.89` → `1234567.89` (formato anglosajón)

### Conversión ARS → USD

```python
usd = ars / RATES_2026[month - 1]
```

Donde `RATES_2026` en `server.py` son los TC BNA de cierre de cada mes.

---

## Libro Mayor (Mayores)

### Nombre de archivo
```
01-2026-Mayores.pdf
02-2026-Mayores.pdf
...
```

### Funciones de parsing

```python
# Leer saldo final de una cuenta
parse_mayores_account(path, account_code, exclude_keywords=[]) -> float

# Leer todos los asientos de una cuenta
parse_mayores_transactions(path, account_code) -> list[dict]
```

### Estructura de un Mayor

```
CUENTA: 4.1.1/01/01 - Ventas Licencias Cloud
---------------------------------------------------
FECHA       REF           DESCRIPCIÓN          IMPORTE
15/01/2026  FV-2026-001  DINET SA             208.41
28/01/2026  FV-2026-002  CLIENTE B            450.00
                                    SALDO:   658.41
```

### Uso

Los Mayores se usan para:
1. **Transacciones detalladas**: el drill-down en EERR muestra asientos del mayor
2. **Complementos de sueldos**: `synccomplementos` busca pagos a proveedores en Mayores
3. **Validación cruzada**: comparar saldos BP vs Mayores

---

## Detalle Sueldos (Excel)

### Nombre de archivo
```
datos/AR/Detalle Sueldos.xlsx
```

### Estructura

**Sheets**: Un sheet por mes/año. Nombre del sheet: `"Enero 2025"`, `"Febrero 2025"`, ..., `"Enero 2026"`, etc.

**Estructura de cada sheet**:

| Fila | Columna | Contenido |
|------|---------|-----------|
| Variable | A | Código de cuenta (ej: `4.2.1/01/01`) |
| Variable | B | Nombre del empleado |
| Variable | C | Área (`ADM`, `COM`, `DES`, `SOP`) |
| Variable | D | Sueldo bruto (ARS) |
| Variable | E | No remunerativo 1 |
| Variable | F | SAC / Bono / Vacaciones |
| Variable | G | No remunerativo 2 |

El total por empleado se calcula como la suma de columnas D+E+F+G.

### Parser

```python
# dashboard/salary_parser.py

def parse_ar_excel(filepath: str) -> list[dict]:
    """
    Lee todos los sheets del Excel.
    Retorna lista de dicts con:
    {account_code, year, month, employee_name, area,
     amount_bruto, amount_no_rem, amount_sac, amount_vac, amount_total}
    """

def load_into_db(con: sqlite3.Connection, records: list) -> int:
    """
    1. DELETE salary_details WHERE year=? AND month=? AND country_code='AR'
    2. INSERT INTO salary_details (...)
    Retorna cantidad de registros insertados.
    """

def load_all(con: sqlite3.Connection) -> int:
    """Wrapper: parse_ar_excel + load_into_db"""
```

### Mantenimiento mensual

Cuando llega un nuevo mes:
1. Abrir `Detalle Sueldos.xlsx`
2. Crear un nuevo sheet con el nombre `"Mayo 2026"` (o el mes correspondiente)
3. Copiar la estructura del mes anterior
4. Actualizar los valores de ese mes
5. Llamar `POST /api/salaries/load` desde el módulo Salarios
   o ejecutar `python load_db.py --salaries`

---

## Presupuesto (Excel)

### Nombre de archivo
```
datos/AR/PPTO-2026-AR.xlsx
```

### Sheet
`"AR 2026"`

### Estructura de columnas (base 0)

El Excel tiene una columna por mes, y dentro de cada mes hay múltiples columnas. Los valores de presupuesto USD están en:

```python
AR_PPTO_USD_COLS = [7, 11, 15, 19, 23, 27, 32, 36, 40, 44, 48, 52]
# Índice: 0=Ene, 1=Feb, ..., 11=Dic
```

El TC presupuestado (para convertir de ARS a USD en el presupuesto) está en:
```python
AR_PPTO_TC_COLS = [6, 10, 14, 18, 22, 26, 31, 35, 39, 43, 47, 51]
AR_PPTO_TC_ROW  = 4   # Fila 4 del sheet (base 0)
```

### Parser

```python
# server.py
parse_ppto_excel(path: str) -> dict
# Retorna: {ingresos[12], gastos[12], areas[6], rates_2026[12], det{}}
```

Si el Excel cambia de estructura (nuevas columnas, nuevo layout), actualizar los arrays de índices en `server.py`.

---

## Flujo completo Argentina

```
datos/AR/05-2026-BP.pdf
        │
        ▼
extract_pdf()
        │
        ▼
{ingresos ARS, gastos ARS, det{}}
        │
        ▼ / RATES_2026[4]  (TC Mayo)
        │
        ▼
{ingresos USD, gastos USD}
        │
        ▼
build_country_entry('Argentina 2026', ...)
        │
        ▼
data.json['arg2026']
        │
        ▼
index.html  ←  /api/budget_data?country=AR&budget_year=2026
```
