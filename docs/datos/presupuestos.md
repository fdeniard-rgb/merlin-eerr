# Presupuestos — Estructura y Parsing

---

## Archivos de presupuesto

| Archivo | País | Sheet |
|---------|------|-------|
| `datos/AR/PPTO-2026-AR.xlsx` | Argentina | `"AR 2026"` |
| `datos/MX/PPTO-2026-MX.xlsx` | México | `"MX 2026"` |
| `datos/EEUU/PPTO-2026-EEUU.xlsx` | EE.UU. | `"EEUU 2026"` |
| `datos/PPTO.xlsx` | Consolidado (legacy) | varios |

---

## Presupuesto Argentina (`PPTO-2026-AR.xlsx`)

### Estructura del sheet "AR 2026"

El sheet tiene una columna por mes con múltiples sub-columnas (Escenario, TC, Qty, Precio, USD). La distribución de columnas es:

```
Columnas relevantes (índice base 0):

Fila 4 = Tipo de cambio presupuestado (ARS/USD)
TC cols: [6, 10, 14, 18, 22, 26, 31, 35, 39, 43, 47, 51]
         Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic

Valores presupuesto en USD:
USD cols: [7, 11, 15, 19, 23, 27, 32, 36, 40, 44, 48, 52]
          Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic
```

### Áreas de gasto (6 áreas)

El Excel tiene filas específicas para cada área. Las áreas y sus filas en el sheet:

```python
# server.py
AR_AREA_ROWS = {
    'Implementación': <fila_impl>,
    'I&D':            <fila_id>,
    'Administración': <fila_admin>,
    'Comercial':      <fila_com>,
    'Financiero':     <fila_finan>,
    'Impuestos':      <fila_imp>,
}
```

### Función de parsing

```python
# server.py
def parse_ppto_excel(path: str) -> dict:
    """
    Lee PPTO-2026-AR.xlsx.
    
    Retorna:
    {
        'ingresos': [12 valores USD],
        'gastos':   [12 valores USD],
        'areas': [
            {'label': 'Implementación', 'ppto': [12 valores]},
            {'label': 'I&D',            'ppto': [12 valores]},
            ...
        ],
        'rates_2026': [12 TC presupuestados],   # ← usado como fallback de TC
        'det': {
            '00_1': {'4.1.1/00/00': {'name': '...', 'val': X}},
            '01': ...
        }
    }
    """
```

### TC presupuestado vs. TC real

El Excel de presupuesto incluye el tipo de cambio proyectado (fila 4). Este TC se usa para:
1. Validar consistencia con el presupuesto original
2. Fallback cuando no hay TC real disponible para un mes futuro

```python
RATE_2026_FALLBACK = 1500.0  # TC de último recurso si no hay dato ni en Excel ni en server.py
```

---

## Presupuesto México (`PPTO-2026-MX.xlsx`)

### Estructura del sheet "MX 2026"

```
Columnas de valores MXN (índice base 0):
[5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27]
Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic

Fila 7 = Ingresos totales
Fila 8 = Gastos totales
```

### Función de parsing

```python
def parse_ppto_mx_excel(path: str) -> dict:
    """
    Retorna:
    {
        'ingresos': [12 valores USD],   # MXN / RATES_MXN_USD_2026
        'gastos':   [12 valores USD],
    }
    """
```

---

## Presupuesto EE.UU. (`PPTO-2026-EEUU.xlsx`)

### Estructura del sheet "EEUU 2026"

```
Columnas de valores USD (índice base 0):
[8, 14, 20, 26, 32, 38, 44, 50, 56, 62, 68, 74]
Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic
(cada 6 columnas)

Fila 7 = Ingresos
Fila 9 = Gastos
```

---

## Jerarquía de fuentes del presupuesto

```
Orden de prioridad (mayor a menor):

1. Base de datos (pl_budget)
   ↑ Se edita desde presupuesto.html
   ↑ Persiste entre refreshes
   
2. Excel de presupuesto (PPTO-2026-*.xlsx)
   ↑ Usado como valor inicial
   ↑ Se carga al hacer /api/refresh
   ↑ Solo si no hay valor en BD para ese mes/cuenta
```

**Implicación práctica**: Si se edita un valor en la UI, queda en BD y "gana" al Excel. Si se quiere revertir a los valores del Excel para una cuenta, hay que eliminar las filas de `pl_budget` para esa cuenta/mes.

---

## Actualizar el presupuesto

### Opción A — Desde la UI
1. Ir a `/merlin-eerr/presupuesto`
2. Editar las celdas directamente
3. Los cambios se guardan automáticamente en `pl_budget`

### Opción B — Actualizar el Excel y recargar
1. Editar el archivo Excel correspondiente
2. Llamar `/api/refresh`
3. Los nuevos valores del Excel sobrescriben los de BD solo para las celdas **que no fueron editadas manualmente** en la UI

> En la práctica, si se hicieron cambios manuales en la UI, es más seguro editarlos ahí mismo antes que modificar el Excel.

---

## Batch update via API

Para cargar muchos valores de presupuesto de golpe:

```bash
curl -sk -X POST https://localhost:8765/api/budget/batch \
  -H "Content-Type: application/json" \
  -d '{
    "items": [
      {"country": "AR", "code": "4.1.1/01/01", "year": 2026, "month": 5, "value": 12000},
      {"country": "AR", "code": "4.1.1/01/01", "year": 2026, "month": 6, "value": 13000},
      {"country": "MX", "code": "mx_401",       "year": 2026, "month": 5, "value": 5000}
    ]
  }'
```
