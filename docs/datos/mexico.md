# Datos México

---

## Fuente de datos

| Archivo | Contenido | Frecuencia |
|---------|-----------|-----------|
| `datos/MX/DQMX-MM-YYYY.pdf` | Balanza de Comprobación mensual | Mensual |
| `datos/MX/PPTO-2026-MX.xlsx` | Presupuesto 2026 | Una vez |

**Entidad**: Data Quality SAPI de CV  
**Moneda local**: MXN (pesos mexicanos)  
**Conversión**: MXN → USD usando Banxico FIX (fin de mes)

---

## Balanza de Comprobación

### Nombre de archivo
```
DQMX-01-2026.pdf   (Enero 2026)
DQMX-02-2026.pdf   (Febrero 2026)
...
DQMX-12-2026.pdf   (Diciembre 2026)
```

### Qué es la Balanza de Comprobación

Es un reporte contable que muestra los **saldos acumulados** (no los del mes) de cada cuenta al cierre del período. Para obtener el movimiento mensual se calcula la diferencia entre el mes actual y el mes anterior.

### Función de parsing

```python
# server.py
parse_mx_balanza(path: str) -> dict
# Retorna: {código: {desc: str, saldo_fin: float}}
```

Ejemplo de salida:
```python
{
  '401': {'desc': 'INGRESOS POR SERVICIOS', 'saldo_fin': 1234567.89},
  '501': {'desc': 'COSTO DE VENTAS',         'saldo_fin':  876543.21},
}
```

### Construcción del P&L mensual

```python
# server.py
build_mx_year_data(year: int) -> dict
```

Este proceso:
1. Lee la balanza de cada mes (1 a 12)
2. Para cada cuenta, calcula el delta = `saldo_mes_actual - saldo_mes_anterior`
3. El delta es el movimiento real de ese mes
4. Mapea los códigos MX a las cuentas del P&L

```python
# Lógica de delta
saldo_dic_2025 = parse_mx_balanza(DQMX-12-2025.pdf)[código]['saldo_fin']
saldo_ene_2026 = parse_mx_balanza(DQMX-01-2026.pdf)[código]['saldo_fin']
delta_ene_2026 = saldo_ene_2026 - saldo_dic_2025
```

Para el primer mes del año, el mes base es diciembre del año anterior.

### Mapeo de cuentas MX → P&L

Los códigos de la balanza mexicana se mapean a las secciones del P&L interno:

```python
MX_INC = {  # Cuentas de ingreso
    '401': '00_1',   # Ingresos por servicios
    '402': '00_1',   # Ingresos por licencias
}

MX_GAS = {  # Cuentas de gasto
    '501': '01',     # Costo de ventas
    '601': '03',     # Gastos de administración
    '602': '04',     # Gastos financieros
}
```

### Conversión MXN → USD

```python
usd = mxn / RATES_MXN_USD_2026[month - 1]
```

Tasas Banxico FIX (definidas en `server.py`):
```python
RATES_MXN_USD_2026 = [
    20.45,  # Enero
    20.56,  # Febrero
    20.75,  # Marzo
    17.47,  # Abril (actualizado con Banxico FIX)
    21.00,  # Mayo (estimado)
    ...
]
```

> Los valores estimados se reemplazan con los valores reales de Banxico cuando cierran los meses.  
> Fuente: https://www.banxico.org.mx/tipcamb (tipo de cambio FIX, fin de mes)

---

## Presupuesto México (Excel)

### Nombre de archivo
```
datos/MX/PPTO-2026-MX.xlsx
```

### Sheet
`"MX 2026"`

### Estructura de columnas

```python
MX_PPTO_COLS = [5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27]
# Índice: 0=Ene, 1=Feb, ..., 11=Dic
# Fila 7 = Ingresos, Fila 8 = Gastos
```

Los valores están en MXN. La conversión a USD usa `RATES_MXN_USD_2026`.

---

## Actualización mensual

1. Recibir `DQMX-MM-YYYY.pdf` de contabilidad México
2. Guardar en `datos/MX/`
3. Actualizar `RATES_MXN_USD_2026[mes-1]` en `server.py` con el valor Banxico FIX
4. Llamar `/api/refresh`

---

## Estructura en data.json

```json
{
  "mx2026": {
    "label": "México 2026",
    "ingresos": {
      "real": [5000, 5200, ...],        // USD por mes
      "real_mxn": [102250, 107000, ...], // MXN por mes
      "ppto": [4800, 4900, ...]
    },
    "gastos": {...},
    "resultado": {...},
    "details": {
      "00_1": {
        "mx_401": {
          "name": "Ingresos por Servicios",
          "name_en": "Service Revenue",
          "vals_mxn": [...],
          "vals": [...]
        }
      }
    }
  }
}
```

---

## Consideraciones importantes

### Saldos acumulados (YTD)

La balanza de comprobación mexicana es **acumulada**. Si en el reporte de Marzo 2026 la cuenta 401 muestra $1,500,000 MXN, eso es el total de Enero + Febrero + Marzo. El movimiento de Marzo es $1,500,000 - $1,000,000 (saldo de Febrero) = $500,000.

Esto es diferente al BP argentino, que muestra el movimiento del mes.

### Primer mes del año

Para calcular el delta de Enero, se necesita el saldo de Diciembre del año anterior. Si `DQMX-12-2025.pdf` no existe, el delta de Enero 2026 se toma como el saldo total (sin base anterior).

### Signos contables

En México los ingresos pueden aparecer con signo negativo en la balanza (según el sistema contable). El parser aplica la inversión de signo necesaria para presentarlos positivos en el P&L.
