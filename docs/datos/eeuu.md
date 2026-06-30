# Datos Estados Unidos

---

## Entidad

**Data Quality USA LLC**  
EIN: 30-1364548  
Domicilio: 20900 NE 30th Avenue, Suite 200, Aventura, Florida 33180  
Moneda: USD (sin conversión)

---

## Fuentes de datos

| Archivo | Contenido | Frecuencia | Año |
|---------|-----------|-----------|-----|
| `datos/EEUU/DATA QUALITY USA-2025.pdf` | P&L anual 2025 | Anual | 2025 |
| `datos/EEUU/PPTO-2026-EEUU.xlsx` | Presupuesto 2026 | Una vez | 2026 |
| `datos/EEUU/INVOICES/*.pdf` | Facturas individuales | Por factura | 2026 |
| Base de datos `us_license_sales` | Ventas ingresadas manualmente | Continuo | 2026 |

---

## P&L Anual 2025 (PDF)

### Nombre de archivo
```
datos/EEUU/DATA QUALITY USA-2025.pdf
```

### Función de parsing

```python
# server.py
parse_us_pl(path: str) -> dict
# Retorna: {cuenta: {2024: amt, 2025: amt}}
```

### Distribución en 12 meses

Como el PDF es un P&L anual (no mensualizado), los valores se distribuyen de forma lineal:

```python
# server.py
build_us_year_data(year: int) -> dict

# Para 2025:
ing_anual_usd = parse_us_pl(path)['revenue'][2025]
ing_mensual = [ing_anual_usd / 12] * 12   # Distribución lineal
```

Esta es una aproximación; si hay información mensual disponible, se puede reemplazar con datos reales.

### Estructura en data.json

```json
{
  "eeuu2025": {
    "label": "EE.UU. 2025",
    "ingresos": {
      "real": [X, X, X, X, X, X, X, X, X, X, X, X],   // mismo valor por 12 meses
      "ppto": [...]
    },
    "gastos": {...},
    "resultado": {...}
  }
}
```

---

## Ventas 2026 (Manual + Facturas)

Para 2026, Data Quality USA LLC no tiene P&L mensual. Los ingresos se registran manualmente a medida que se emiten las facturas.

### Facturas disponibles

| Invoice # | Fecha emisión | Período servicio | Cliente | Monto USD |
|-----------|--------------|-----------------|---------|-----------|
| 000000122 | 19/02/2026 | 01/01/2026 - 31/01/2026 | DINET SA | $208.41 |
| 000000123 | 13/03/2026 | 01/02/2026 - 28/02/2026 | DINET SA | $198.95 |
| 000000124 | 09/04/2026 | 01/03/2026 - 31/03/2026 | DINET SA | $168.96 |
| 000000125 | 26/05/2026 | 01/04/2026 - 30/04/2026 | DINET SA | $54.98 |

**Total cargado**: $631.30 USD (Enero–Abril 2026)

### Tabla en BD

```sql
SELECT * FROM us_license_sales WHERE year=2026 ORDER BY month;
```

### Carga de nuevas facturas

**Opción A — Via UI** (`/merlin-eerr/us-ventas`):
1. Clic en "+ Nueva venta"
2. Completar: Año, Mes, Cliente, Descripción, Monto USD, Invoice #
3. Guardar

**Opción B — Script Python**:
```python
import sys; sys.path.insert(0, 'dashboard')
import db

con = db.connect()
con.execute(
    "INSERT INTO us_license_sales (year, month, client, description, amount_usd, invoice_number) "
    "VALUES (?, ?, ?, ?, ?, ?)",
    (2026, 5, 'DINET SA',
     'Licencia Merlin - Pay As You Go | Período: 01/05/2026-31/05/2026',
     185.00, '000000126')
)
con.commit()
print("Venta cargada")
```

Después de cargar: ejecutar `/api/refresh` para que el consolidado se actualice.

---

## Presupuesto 2026 (Excel)

### Nombre de archivo
```
datos/EEUU/PPTO-2026-EEUU.xlsx
```

### Sheet
`"EEUU 2026"`

### Estructura de columnas

```python
# server.py
EEUU_PPTO_COLS = [8, 14, 20, 26, 32, 38, 44, 50, 56, 62, 68, 74]
# Cada 6 columnas, empezando en columna 8 (base 0)
# Fila 7 = Ingresos, Fila 9 = Gastos
```

---

## Integración con build_data()

```python
# server.py — build_data()

# Función que lee las ventas desde BD
def _build_us26_ing() -> list[float]:
    """Retorna array de 12 valores USD (uno por mes)"""
    rows = con.execute(
        'SELECT month, SUM(amount_usd) AS total '
        'FROM us_license_sales WHERE year=2026 GROUP BY month'
    ).fetchall()
    arr = [0.0] * 12
    for r in rows:
        arr[r['month'] - 1] = r['total'] or 0.0
    return arr

# eeuu2026 usa los datos reales de la BD
'eeuu2026': build_country_entry(
    'EEUU 2026', us_flag, us_color,
    _build_us26_ing(),    # ← Ingresos reales desde us_license_sales
    [0.0] * 12,           # ← Gastos reales (sin datos disponibles)
    ppto_eeuu['ingresos'],
    ppto_eeuu['gastos'],
    _build_us26_det(),    # ← Detalle para drill-down
    [1.0] * 12            # ← TC = 1 (ya está en USD)
)
```

---

## Gastos USA 2026

Actualmente los gastos de USA 2026 son `[0.0] * 12` porque no hay información mensual disponible. Si en el futuro se cuenta con estados de resultados mensuales, se debe:

1. Agregar el archivo PDF o Excel a `datos/EEUU/`
2. Crear una función de parsing equivalente a `parse_us_pl()`
3. Actualizar `_build_us26_gas()` en `server.py`
4. Conectarla en `build_data()` para el `eeuu2026` entry

---

## Consideraciones

- **Tipo de cambio**: USA ya opera en USD, no hay conversión. El `rates` array en `build_country_entry` es `[1.0] * 12`
- **Ingresos = Facturado**: Los montos registrados son los de las facturas emitidas (criterio de devengado)
- **Clientes**: Actualmente 100% DINET SA (Perú). En el futuro pueden agregarse otros clientes
- **Producto**: Licencia Merlin - Pay As You Go (cargo mensual por uso de la plataforma)
