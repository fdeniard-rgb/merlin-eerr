# Módulo: Ventas Devengadas

**Ruta**: `/merlin-eerr/devengo`  
**Archivo**: `dashboard/devengo_merlin.html`  
**Tabla BD**: `merlin_devengo`  
**Actualizado**: 2026-11-19

---

## Descripción

Módulo de seguimiento de ingresos devengados. Parsea automáticamente los PDFs de facturas de los directorio `datos/AR/INVOICES/` y `datos/EEUU/INVOICES/` y distribuye el ingreso en los meses que abarca el período de servicio facturado.

La diferencia clave con `merlin_sales`: mientras ventas registra el ingreso cuando se **emite la factura**, devengo distribuye el ingreso en los meses en que se **presta el servicio** (ej: una factura por servicio enero–marzo 2026 genera 3 entradas de un tercio cada una).

---

## Tabla `merlin_devengo`

```sql
CREATE TABLE merlin_devengo (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_number      TEXT    NOT NULL,
    invoice_date        TEXT,                           -- ISO 8601
    entity              TEXT    NOT NULL DEFAULT 'AR',  -- 'AR', 'MX', 'US'
    client_id           INTEGER REFERENCES merlin_clients(id),
    client_name_raw     TEXT,                           -- nombre tal como aparece en el PDF
    description         TEXT,
    currency            TEXT    NOT NULL DEFAULT 'ARS',
    amount_invoice      REAL    NOT NULL DEFAULT 0,     -- monto total de la factura
    period_from         TEXT,                           -- primer mes del servicio (YYYY-MM-01)
    period_to           TEXT,                           -- último mes del servicio (YYYY-MM-28/30/31)
    period_months       INTEGER NOT NULL DEFAULT 1,     -- cantidad de meses del período
    year                INTEGER NOT NULL,               -- año del mes devengado
    month               INTEGER NOT NULL,               -- mes devengado (1–12)
    amount_monthly_local REAL   NOT NULL DEFAULT 0,     -- amount_invoice / period_months
    amount_monthly_usd  REAL    NOT NULL DEFAULT 0,
    source_file         TEXT,                           -- nombre del PDF origen
    loaded_at           TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    UNIQUE(invoice_number, year, month)
);
```

---

## Función de carga

```python
# server.py
def sync_devengo_from_invoices(invoices_dir):
    """Parse invoice PDFs from invoices_dir and populate merlin_devengo.
    
    Idempotente: filas existentes (invoice_number, year, month) no se sobreescriben.
    """
```

**Lógica**:
1. Escanea recursivamente todos los `.pdf` del directorio
2. Omite NC y ND (Notas de Crédito/Débito)
3. Para cada factura parseada:
   - Extrae número de factura, fecha, cliente, período, monto
   - Calcula cuántos meses abarca el período (`period_months`)
   - Genera una fila por mes: `amount_invoice / period_months`
   - Convierte a USD con el TC del mes (`exchange_rates`)
   - Hace UPSERT en `merlin_devengo`

---

## Endpoints

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/merlin-eerr/devengo` | User | Sirve `devengo_merlin.html` |
| GET | `/api/devengo` | User | Analytics de devengo del año. Query: `?year=2026` |
| POST | `/api/devengo/upload` | Admin | Sube un PDF de factura y ejecuta `sync_devengo_from_invoices` |
| POST | `/api/merlin/clients/save` | Admin | (compartido) Crea/actualiza cliente en `merlin_clients` |

### Respuesta `/api/devengo?year=2026`

```json
{
  "year": 2026,
  "monthly": [
    {"month": 1, "total_usd": 85000, "total_ars": 90100000},
    {"month": 2, "total_usd": 88000}
  ],
  "by_client": [
    {
      "client_id": 5,
      "client_name": "CLARO ARGENTINA",
      "industry": "telecom",
      "segment": "Enterprise",
      "monthly": [10000, 10000, 10000, 10000, 0, 0, 0, 0, 0, 0, 0, 0],
      "total": 40000,
      "invoices": ["INV-001", "INV-002"]
    }
  ],
  "totals": {
    "usd": 695840,
    "ars": 820000000
  }
}
```

---

## Diferencia clave vs `merlin_sales`

| Concepto | `merlin_sales` (Ventas) | `merlin_devengo` (Devengo) |
|----------|------------------------|---------------------------|
| Criterio | Fecha de factura | Período de servicio |
| Granularidad | 1 fila por factura | 1 fila por mes del período |
| Uso | Matching con BP/EERR | Proyección real de ingresos devengados |
| Origen | Manual + parsing | Solo parsing de PDFs |

---

## Carga de PDFs vía UI

Desde la pantalla de Devengo:

1. Clic en **"Subir facturas"**
2. Seleccionar uno o varios PDFs
3. El servidor parsea y hace UPSERT (idempotente: reimportar el mismo PDF no duplica datos)
4. La grilla se refresca automáticamente

Los PDFs deben tener texto seleccionable (no imágenes escaneadas).

---

## Módulo de upload de BP y Mayores (EERR)

También desde el módulo EERR (`index.html`), admins pueden subir PDFs de Balance de Prueba y Libro Mayor directamente desde la UI:

### Endpoint: `POST /api/eerr/upload-bp`

Sube un Balance de Prueba mensual. Auth: `admin`.

**Body (multipart/form-data)**:
- `file`: el PDF
- `country`: `AR` (por ahora solo Argentina)
- `year`: año (ej. `2026`)
- `month`: mes (ej. `8`)

**Comportamiento**:
1. Parsea el PDF con el mismo parser de `build_data()` para Argentina
2. Borra de `pl_monthly` solo las filas con `source_file LIKE 'upload_%' OR 'mayores_%'` para ese país/año/mes (preserva el bulk histórico `arg2024`, `arg2025`, etc.)
3. Inserta las filas nuevas con `source_file = 'upload_YYYY_MM'`

### Endpoint: `POST /api/eerr/upload-mayores`

Sube un Libro Mayor mensual. Auth: `admin`.

**Body (multipart/form-data)**:
- `file`: el PDF
- `country`: `AR`
- `year`: año
- `month`: mes

**Comportamiento**:
1. Parsea el PDF de Mayores con `parse_mayores_transactions()`
2. Para la cuenta `4.1.1/01/01`: borra las filas de ese mes con `source_file LIKE 'mayores_%'` y las reinserta con `source_file = 'mayores_YYYY_MM'`
3. Aplica ETL de redistribución de Honorarios I&D (ESPBA SA): divide 50/50 entre Admin y Comercialización
