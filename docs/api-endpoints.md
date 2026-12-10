# API Endpoints

Todos los endpoints requieren sesión autenticada salvo los de autenticación. En DEV_MODE, la sesión se crea automáticamente como `superadmin`.

**Base URL**: `https://localhost:8765`

---

## Autenticación

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/login` | Pública | Página de login con botón Google |
| GET | `/auth/status` | Pública | `{"configured": true/false}` — indica si OAuth está configurado |
| GET | `/auth/start` | Pública | Redirige a Google OAuth. Query: `?next=/merlin-eerr` |
| GET | `/auth/callback` | Pública | Callback OAuth. Query: `?code=...&state=...` |
| GET | `/mfa/setup` | Preauth | Página de configuración MFA (primera vez) |
| GET | `/mfa/verify` | Preauth | Página de verificación TOTP |
| GET | `/mfa/setup/qr` | Preauth | `{"secret": "...", "uri": "otpauth://...", "email": "..."}` |
| POST | `/mfa/setup/confirm` | Preauth | Body: `{"secret": "...", "code": "123456"}` → crea sesión |
| POST | `/mfa/verify/confirm` | Preauth | Body: `{"code": "123456"}` → crea sesión |
| GET | `/logout` | User | Limpia cookies y redirige a `/login` |

---

## Páginas HTML

| Método | Ruta | Auth | Página servida |
|--------|------|------|---------------|
| GET | `/` | User | Redirige a `/merlin-eerr` |
| GET | `/merlin-eerr` | User | `merlin.html` — pantalla principal |
| GET | `/merlin-eerr/eerr` | User | `index.html` — Estado de Resultados |
| GET | `/merlin-eerr/presupuesto` | User | `presupuesto.html` — Presupuesto |
| GET | `/merlin-eerr/salarios` | User | `salary.html` — Salarios |
| GET | `/merlin-eerr/us-ventas` | User | `us_ventas.html` — Ventas USA |
| GET | `/merlin-eerr/ventas-merlin` | User | `ventas_merlin.html` — Ventas Merlin (analytics multi-cliente) |
| GET | `/merlin-eerr/devengo` | User | `devengo_merlin.html` — Ventas Devengadas |
| GET | `/merlin-eerr/latam-market` | User | `latam_market.html` — LATAM Market Intelligence |
| GET | `/merlin-eerr/teaser` | Admin | `teaser_general.html` — Investment Teaser |
| GET | `/merlin-eerr/valuation` | Admin | `valuation.html` — Calculadora de valoración |
| GET | `/merlin-eerr/admin` | User | `users.html` — Administración |

---

## Usuario y sesión

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/users/me` | User | `{"id", "email", "name", "role", "picture", "permissions": {...}}` |
| GET | `/api/me` | User | Alias de `/api/users/me` |
| GET | `/api/users` | Superadmin | Lista todos los usuarios |
| POST | `/api/users/add` | Superadmin | Crea usuario. Body: `{"email", "name", "role"}` |
| POST | `/api/users/update` | Superadmin | Actualiza. Body: `{"id", "email", "name"}` |
| POST | `/api/users/role` | Superadmin | Cambia rol. Body: `{"id", "role": "user"/"admin"/"superadmin"}` |
| POST | `/api/users/toggle` | Superadmin | Activa/desactiva. Body: `{"id", "active": true/false}` |
| GET | `/api/permissions` | Superadmin | Matriz de permisos por rol |
| POST | `/api/permissions/save` | Superadmin | Guarda matriz. Body: `{"admin": {"pl_ar": {"view": true, "edit": false}, ...}}` |

---

## Estado de datos

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/data-status` | User | `{"total_loads": N, "last_load": "2026-05-28T..."}` |
| GET | `/api/security/files` | Superadmin | `{"files": [{filepath, sha256, verified_ok}], "db_hash": "..."}` |
| POST | `/api/security/verify` | Superadmin | Reverifica todos los hashes SHA-256 |
| GET | `/api/audit-log` | Superadmin | Lista auditoría. Query: `?limit=200&offset=0&user=&table=&action=` |

---

## Datos financieros (P&L y presupuesto)

### Refresh y caché

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/refresh` | User | Reparsea todos los PDFs/Excel, regenera `data.json`, sincroniza BD |
| GET | `/api/refresh` | User | Alias de `/refresh` |

### P&L con presupuesto

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/budget_data` | User | P&L + presupuesto por país. Query: `?country=AR&budget_year=2026&real_year=2025` |

**Respuesta `/api/budget_data`:**
```json
{
  "country": "AR",
  "sections": [
    {
      "code": "00_1",
      "name": "Ingresos ordinarios",
      "type": "income",
      "accounts": [
        {
          "code": "4.1.1/01/01",
          "name": "Ventas Licencias Cloud",
          "vals_real": [10000, 12000, ...],
          "vals_budget": [11000, 11000, ...]
        }
      ]
    }
  ],
  "rates_real": [1073.5, ...],
  "rates_budget": [1100, ...],
  "ipc_real": [2.3, ...],
  "ipc_budget": [2.5, ...]
}
```

### Consolidado

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/cons_budget` | User | P&L consolidado AR+MX+US. Query: `?budget_year=2026&real_year=2025` |

### Presupuesto

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/budget` | User | Presupuesto por país. Query: `?country=AR&year=2026` |
| POST | `/api/budget/batch` | Admin | Guarda múltiples valores. Body: `{"items": [{"country", "code", "year", "month", "value"}]}` |

### Tipos de cambio e IPC

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| POST | `/api/rates/save` | Admin | Guarda TC o IPC. Body: `{"type": "tc"/"ipc", "country": "AR"/"MX", "year": 2026, "items": [{"month": 1, "value": 1060.0}]}` |

---

## Consolidación

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/cons_map` | User | Lista mapeo de cuentas consolidado |
| GET | `/api/cons_map/accounts` | User | Cuentas disponibles por país |
| GET | `/api/cons_map/prefill` | Admin | Reconstruye mapeo usando cuentas AR como base |
| POST | `/api/cons_map/save` | Admin | Crea/actualiza entrada. Body: `{"id?", "cons_code", "cons_name", "ar_code", "mx_code", "us_code", "cons_type", "sort_order"}` |
| POST | `/api/cons_map/delete` | Admin | Elimina entrada. Body: `{"id"}` |
| GET | `/api/cons_groups` | User | Lista grupos de consolidación |
| POST | `/api/cons_groups/save` | Admin | Crea/actualiza grupo. Body: `{"id?", "name", "cons_type": "income"/"expense"}` |
| POST | `/api/cons_groups/delete` | Admin | Elimina grupo. Body: `{"id"}` |
| POST | `/api/cons_groups/reorder` | Admin | Mueve orden. Body: `{"id", "direction": -1/1}` |

---

## Salarios y áreas

### Períodos y datos mensuales

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/salaries/periods` | User | `{"periods": [{"year": 2026, "month": 4}]}` |
| GET | `/api/salaries/monthly` | User | Datos de nómina agregados. Query: `?year=2026&month_from=1&month_to=4` |

**Respuesta `/api/salaries/monthly`:**
```json
{
  "year": 2026,
  "month_from": 1,
  "month_to": 4,
  "by_area": [
    {
      "area": "ADM",
      "area_name": "Administración",
      "headcount": 5,
      "total_bruto": 3500000,
      "total_no_rem": 450000,
      "total_sac": 120000,
      "total_complemento": 200000,
      "total": 4270000
    }
  ],
  "employees": [
    {
      "employee_name": "Juan Perez",
      "area": "ADM",
      "amount_bruto": 500000,
      "amount_no_rem": 50000,
      "amount_sac": 20000,
      "amount_vac": 0,
      "amount_total": 570000,
      "amount_complemento": 30000
    }
  ],
  "totals": {
    "bruto": 5000000,
    "no_rem": 600000,
    "sac": 150000,
    "complemento": 250000,
    "total": 6000000,
    "headcount": 20
  },
  "exchange_rate": 1065.5
}
```

### Carga y operaciones

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/salaries/history` | User | Histórico por mes y área |
| POST | `/api/salaries/load` | Superadmin | Recarga desde `Detalle Sueldos.xlsx` |
| POST | `/api/salaries/synccomplementos` | Admin | Busca complementos en transacciones. Body: `{"country_code": "AR"}` |
| POST | `/api/salaries/setcomplemento` | Admin | Asigna complemento manual. Body: `{"employee_name", "area", "year", "month_from", "month_to", "amount"}` |

### Áreas

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/areas` | User | Lista áreas con employee_count. Query: `?country=AR` |
| POST | `/api/areas/save` | Admin | Crea/actualiza área. Body: `{"code", "name", "color", "old_code?", "parent_code?", "sort_order", "is_direction", "country_code"}` |
| POST | `/api/areas/delete` | Admin | Elimina área. Body: `{"code", "country_code"}` |

### Empleados

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/employees/list` | User | Lista empleados con historial |
| POST | `/api/employees/create` | Admin | Crea empleado |
| POST | `/api/employees/update` | Admin | Cambia área (desde mes específico) |
| POST | `/api/employees/delete` | Admin | Elimina empleado de la nómina |
| POST | `/api/employees/setstatus` | Admin | Activa/desactiva. Body: `{"employee_name", "is_active": 1/0, "country_code"}` |
| POST | `/api/employees/setprovider` | Admin | Asigna proveedor complemento. Body: `{"employee_name", "proveedor_complemento", "country_code"}` |

### Organigrama

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/org` | User | Organigrama completo. Query: `?country=AR` |

---

## Merlin Sales — Analytics comercial

### Analytics

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/merlin/analytics` | User | Analytics completo del año. Query: `?year=2026&entity=AR` (entity vacío = todos) |

**Respuesta `/api/merlin/analytics`:**
```json
{
  "kpis": {
    "total_ytd": 695840,
    "mrr": 115200,
    "arr": 1382400,
    "active_clients": 23,
    "mom_growth": 12.5
  },
  "monthly": [{"month": 1, "total": 98000, "prior_year": 75000}],
  "by_client": [
    {
      "client_id": 5,
      "client_name": "CLARO ARGENTINA",
      "industry": "telecom",
      "total": 125000,
      "pct": 17.97,
      "months_active": 4,
      "avg_ticket": 31250,
      "first_month": 1,
      "last_month": 4,
      "sales_count": 4
    }
  ],
  "by_industry": [{"industry": "telecom", "total": 210000, "pct": 30.18}],
  "by_product":  [{"product_type": "licencia", "total": 520000, "pct": 74.7}],
  "by_entity":   [{"entity": "AR", "total": 695840, "pct": 100.0}],
  "heatmap":     {"5": [98000, 102000, 115000, 125000, 0, 0, 0, 0, 0, 0, 0, 0]},
  "concentration": {"top1": 17.97, "top3": 45.2, "top5": 62.8},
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

### Clientes

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/merlin/clients` | User | Lista todos los clientes con is_active |
| POST | `/api/merlin/clients/save` | Admin | Crea/actualiza cliente. Body: `{"id?", "name", "country_code", "industry", "segment", "is_active", "notes"}` |
| POST | `/api/merlin/clients/delete` | Admin | Elimina cliente. Body: `{"id"}`. Falla con 409 si tiene ventas. |

### Industrias

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/merlin/industries` | User | Catálogo de industrias ordenado por `name_es` |
| POST | `/api/merlin/industries/save` | Admin | Crea/actualiza. Body: `{"id?", "code", "name_es", "name_en", "color", "is_active"}` |
| POST | `/api/merlin/industries/delete` | Admin | Elimina. Body: `{"id"}`. Falla con 409 si hay clientes usando esa industria. |

### Ventas

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/merlin/sales` | User | Lista ventas. Query: `?year=2026&month=4&entity=AR` |
| POST | `/api/merlin/sales/save` | Admin | Crea/actualiza venta. Body: `{"id?", "year", "month", "invoice_date", "entity", "client_id", "product_type", "description", "currency", "amount_local", "amount_usd", "invoice_number", "is_recurring"}` |
| POST | `/api/merlin/sales/delete` | Admin | Elimina venta. Body: `{"id"}` |

---

## USA — Ventas de licencias

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/us/sales` | User | Lista ventas. Query: `?year=2026` |
| POST | `/api/us/sales/save` | Admin | Crea/edita venta. Body: `{"id?", "year", "month", "client", "description", "amount_usd", "invoice_number"}` |
| POST | `/api/us/sales/delete` | Admin | Elimina venta. Body: `{"id"}` |

**Respuesta `/api/us/sales`:**
```json
{
  "entries": [
    {
      "id": 1,
      "year": 2026,
      "month": 1,
      "client": "DINET SA",
      "description": "Licencia Merlin - Pay As You Go | Período: 01/01/2026-31/01/2026",
      "amount_usd": 208.41,
      "invoice_number": "000000122",
      "created_at": "2026-05-28T17:48:28",
      "updated_at": "2026-05-28T17:48:28"
    }
  ],
  "monthly": {
    "1": {"total": 208.41, "count": 1},
    "2": {"total": 198.95, "count": 1}
  },
  "year_total": 631.30,
  "months_with_data": 4
}
```

---

## Transacciones (Mayores)

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/txns` | User | Asientos contables de una cuenta. Query: `?year=2025&account=4.1.1/01/01&from=0&to=11` |

---

## Administración de BD

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/admin/tables` | Admin | Lista tablas con cantidad de filas |
| GET | `/api/admin/schema` | Admin | Estructura de una tabla. Query: `?table=pl_monthly` |
| GET | `/api/admin/data` | Admin | Datos de una tabla con paginación. Query: `?table=X&page=0&limit=50&q=búsqueda` |
| POST | `/api/admin/insert` | Admin | Inserta fila. Body: `{"table": "X", "data": {"col": "val"}}` |
| POST | `/api/admin/update` | Admin | Actualiza fila. Body: `{"table", "pk_col", "pk_val", "data": {}}` |
| POST | `/api/admin/delete` | Admin | Elimina fila. Body: `{"table", "pk_col", "pk_val"}` |

Las tablas accesibles son un conjunto predefinido en `ADMIN_ALL` (no todas las tablas del sistema para evitar acceso a sessions/users desde este panel).

---

## IA / Chat

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/config` | User | Estado del modelo IA configurado |
| POST | `/api/config` | Admin | Guarda configuración. Body: `{"ollama_model": "llama3.2", "ollama_url": "http://..."}` o `{"anthropic_api_key": "sk-..."}` |
| GET | `/api/ai/warmup` | User | Pre-carga el modelo LLM en memoria (async, no bloquea) |
| GET | `/api/ai/models` | User | Lista modelos disponibles en Ollama |
| POST | `/api/chat` | User | Chat con contexto financiero. Body: `{"question": "...", "country": "AR", "year": 2026}`. Responde con **Server-Sent Events** (streaming) |

**Formato SSE del chat:**
```
data: {"token": "Los "}
data: {"token": "ingresos "}
data: {"token": "de Argentina..."}
data: {"done": true}
```

---

## P&L — Upload de PDFs vía UI

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| POST | `/api/eerr/upload-bp` | Admin | Sube un PDF de Balance de Prueba mensual. Body: `multipart/form-data` con `file`, `country`, `year`, `month` |
| POST | `/api/eerr/upload-mayores` | Admin | Sube un PDF de Libro Mayor mensual. Body: `multipart/form-data` con `file`, `country`, `year`, `month` |

**Comportamiento de upload BP**:  
Parsea el PDF, borra solo filas con `source_file LIKE 'upload_%' OR 'mayores_%'` para ese país/año/mes (preserva el bulk histórico `arg2024`, `arg2025`, etc.), inserta nuevas filas con `source_file = 'upload_YYYY_MM'`.

**Comportamiento de upload Mayores**:  
Parsea el PDF de Mayores, actualiza la cuenta `4.1.1/01/01` con `source_file = 'mayores_YYYY_MM'`. Aplica ETL de redistribución de Honorarios I&D (ESPBA SA).

---

## P&L — Orden y reclasificación de cuentas

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/api/pl-order` | User | Retorna el orden/sección de cuentas personalizado. `{"pl_order": {...}}` |
| POST | `/api/pl-order/save` | User | Guarda el orden. Body: `{"pl_order": {"arg2026": {"4.1.2/01/00": {"sec": "03", "pos": 1000000000}}}}` |

La estructura `pl_order` permite reclasificar cualquier cuenta a otra sección (ej: mover Utilidad Venta Bienes de `Otros Ingresos` a `Administración`). Se persiste en `datos/config.json`.

---

## Ventas Devengadas

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/merlin-eerr/devengo` | User | Sirve `devengo_merlin.html` |
| GET | `/api/devengo` | User | Analytics de devengo del año. Query: `?year=2026` |
| POST | `/api/devengo/upload` | Admin | Sube PDF(s) de facturas y ejecuta sync idempotente en `merlin_devengo` |

---

## LATAM Market Intelligence

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/merlin-eerr/latam-market` | User | Sirve `latam_market.html` |
| GET | `/api/latam/market` | User | Datos de oportunidad de mercado. Query: `?country=ar` |
| GET | `/api/latam/competitors` | User | Datos de competidores. Query: `?country=ar` |
| GET | `/api/latam/partners` | User | Datos de partners. Query: `?country=ar` |
| POST | `/api/latam/market/save` | Admin | Crea/actualiza oportunidad de mercado |
| POST | `/api/latam/competitors/save` | Admin | Crea/actualiza competidor |
| POST | `/api/latam/partners/save` | Admin | Crea/actualiza partner |

---

## Investment Teaser / Valuation

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/merlin-eerr/teaser` | Admin | Sirve `teaser_general.html` |
| GET | `/merlin-eerr/valuation` | Admin | Sirve `valuation.html` |

---

## Redirects (URLs legacy)

| Ruta antigua | Redirige a |
|-------------|-----------|
| `/presupuesto` | `/merlin-eerr/presupuesto` (301) |
| `/dashboard/presupuesto.html` | `/merlin-eerr/presupuesto` (301) |
| `/dashboard/index.html` | `/merlin-eerr/eerr` (301) |
| `/dashboard/users.html` | `/merlin-eerr/admin` (301) |
| `/merlin-eerr/organigrama` | `/merlin-eerr/salarios` (302) |

---

## Códigos de respuesta HTTP

| Código | Cuándo |
|--------|--------|
| `200` | Éxito |
| `301` | Redirect permanente (URLs legacy) |
| `302` | Redirect temporal (login, post-auth) |
| `400` | Error en parámetros / body inválido |
| `401` | No autenticado o sesión expirada |
| `403` | Autenticado pero sin permisos suficientes |
| `404` | Ruta no encontrada |
| `500` | Error interno del servidor |

---

## Niveles de autorización requeridos

| Nivel | Descripción |
|-------|-------------|
| `Pública` | Sin sesión requerida |
| `Preauth` | Cookie `merlin_preauth` válida (post-OAuth, pre-MFA) |
| `User` | Cualquier usuario autenticado (`user`, `admin`, `superadmin`) |
| `Admin` | Rol `admin` o `superadmin` |
| `Superadmin` | Solo `superadmin` |
