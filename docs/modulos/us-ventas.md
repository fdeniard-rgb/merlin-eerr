# Módulo: Ventas EE.UU.

**Ruta**: `/merlin-eerr/us-ventas`  
**Archivo**: `dashboard/us_ventas.html`

---

## Descripción

ABM (Alta, Baja, Modificación) de ventas de licencias de Data Quality USA LLC. Dado que la entidad no produce estados de resultados mensuales, las ventas se ingresan manualmente a partir de las facturas emitidas. Estos datos alimentan directamente el consolidado 2026 de la sección USA.

---

## Funcionalidades

### KPI cards
- **Total año**: suma de todas las ventas del año seleccionado
- **Meses con datos**: cantidad de meses que tienen al menos una venta
- **Promedio mensual**: total / meses con datos

### Resumen mensual
- 12 pills clickeables (Enero — Diciembre)
- Pills en verde cuando tienen al menos un registro
- Clic en pill → filtra la tabla al mes seleccionado
- Muestra monto total y cantidad de registros por mes

### Tabla de ventas
- Columnas: Mes | Invoice # | Cliente | Descripción | Monto USD | Fecha carga | Acciones
- Buscador (filtra por cliente, descripción o número de invoice)
- Fila de totales al pie con suma del período filtrado
- Botones Editar (✏) y Eliminar (✕) por fila (solo admins)

### Modal de alta/edición
- Campos: Año | Mes | Cliente | Descripción / Tipo de licencia | Monto USD | Invoice #
- Validación: monto obligatorio y mayor a 0
- Guardar: `POST /api/us/sales/save`
- Cancelar o clic fuera del modal cierra sin guardar

---

## Datos actuales (2026)

| Invoice # | Mes | Cliente | Descripción | Monto USD |
|-----------|-----|---------|-------------|-----------|
| 000000122 | Enero | DINET SA | Licencia Merlin - Pay As You Go | $208.41 |
| 000000123 | Febrero | DINET SA | Licencia Merlin - Pay As You Go | $198.95 |
| 000000124 | Marzo | DINET SA | Licencia Merlin - Pay As You Go | $168.96 |
| 000000125 | Abril | DINET SA | Licencia Merlin - Pay As You Go | $54.98 |
| **Total** | | | | **$631.30** |

---

## Integración con el consolidado P&L

Los datos de esta tabla alimentan la sección "EEUU 2026" del Estado de Resultados y del Consolidado:

```python
# server.py — build_data()

def _build_us26_ing():
    """Lee us_license_sales y retorna array de 12 meses (USD)"""
    rows = con.execute(
        'SELECT month, SUM(amount_usd) FROM us_license_sales WHERE year=2026 GROUP BY month'
    ).fetchall()
    arr = [0.0] * 12
    for r in rows:
        arr[r['month'] - 1] = r['total'] or 0.0
    return arr

# eeuu2026 en build_country_entry usa _build_us26_ing() como ingresos reales
```

Después de agregar nuevas ventas, llamar `/api/refresh` para que el consolidado se actualice.

---

## API

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/us/sales?year=2026` | User | Lista todas las ventas del año |
| POST | `/api/us/sales/save` | Admin | Crea o actualiza una venta |
| POST | `/api/us/sales/delete` | Admin | Elimina una venta |

### Body de save

```json
{
  "id": null,            // null = crear, número = editar
  "year": 2026,
  "month": 5,            // 1-12
  "client": "DINET SA",
  "description": "Licencia Merlin - Pay As You Go | Período: 01/05/2026-31/05/2026",
  "amount_usd": 185.00,
  "invoice_number": "000000126"
}
```

---

## Carga desde facturas PDF

Las facturas están en `datos/EEUU/INVOICES/`. El sistema no las parsea automáticamente; los datos se cargan manualmente o via script:

```python
# Script de carga manual (ejemplo)
import sys; sys.path.insert(0, 'dashboard')
import db

con = db.connect()
con.execute(
    "INSERT INTO us_license_sales (year, month, client, description, amount_usd, invoice_number) "
    "VALUES (?, ?, ?, ?, ?, ?)",
    (2026, 5, 'DINET SA', 'Licencia Merlin - Pay As You Go | Período: 01/05/2026-31/05/2026', 185.00, '000000126')
)
con.commit()
```

---

## Permisos

| Acción | Mínimo requerido |
|--------|-----------------|
| Ver ventas | `user` |
| Agregar / Editar / Eliminar ventas | `admin` |

---

## Tabla en BD

```sql
CREATE TABLE us_license_sales (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    year           INTEGER NOT NULL,
    month          INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
    client         TEXT    NOT NULL DEFAULT '',
    description    TEXT    NOT NULL DEFAULT '',
    amount_usd     REAL    NOT NULL DEFAULT 0,
    invoice_number TEXT    NOT NULL DEFAULT '',
    created_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    updated_at     TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```
