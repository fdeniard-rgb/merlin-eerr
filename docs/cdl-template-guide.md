# Guía de Template: Construir CDL desde Merlin

**Proyecto origen**: Merlin Data Quality (`merlin-eerr`)  
**Proyecto destino**: CDL — Distribuidora de Consumo Masivo  
**Autor**: Fernando Deniard  
**Fecha**: 2026-11-19

---

## Qué es esta guía

Esta guía explica cómo replicar la arquitectura de Merlin para construir un nuevo sistema de gestión para **CDL (distribuidora de consumo masivo)** desde cero, conservando el stack tecnológico y los patrones de código ya probados.

---

## Qué se reutiliza tal cual (copiar sin modificar)

| Componente | Archivo(s) | Notas |
|------------|-----------|-------|
| Servidor HTTP Python | `dashboard/server.py` (esqueleto ~primeras 50 líneas) | Puerto, SSL, routing básico |
| Autenticación | `dashboard/auth.py` + `dashboard/auth_config.py` + `dashboard/crypto.py` | Cambiar dominio de Google |
| BD layer | `dashboard/db.py` | Schema y funciones upsert |
| Login / MFA UI | `dashboard/login.html` + `dashboard/mfa_setup.html` + `dashboard/mfa_verify.html` | Solo cambiar branding |
| Admin de usuarios | `dashboard/users.html` | 100% reutilizable |
| Loader inicial | `load_db.py` | Adaptar `COUNTRY_MAP` |
| Lanzador Windows | `INICIAR_DASHBOARD.bat` | Cambiar nombre |
| Certificados TLS | `datos/certs/` (proceso de generación) | Regenerar para CDL |

---

## Qué adaptar

### 1. Dominio de Google OAuth

En `dashboard/auth.py`, cambiar:

```python
# Merlin
ALLOWED_DOMAIN = 'merlindataquality.com'
SUPERADMIN_EMAIL = 'fdeniard@merlindataquality.com'

# CDL
ALLOWED_DOMAIN = 'cdl.com.ar'       # ← dominio de CDL
SUPERADMIN_EMAIL = 'fdeniard@cdl.com.ar'
```

En `dashboard/auth_config.py`:

```python
GOOGLE_CLIENT_ID     = "NUEVO-CLIENT-ID.apps.googleusercontent.com"
GOOGLE_CLIENT_SECRET = "NUEVO-SECRET"
GOOGLE_REDIRECT_URI  = "https://localhost:8765/auth/callback"
```

### 2. Rutas del proyecto

En `server.py`, cambiar el prefijo de ruta:

```python
# Merlin
'/merlin-eerr'   →   '/cdl'

# Ej:
elif self.path == '/cdl':
    self._html('home.html')
elif self.path == '/cdl/eerr':
    self._html('index.html')
elif self.path == '/cdl/ventas':
    self._html('ventas.html')
```

### 3. Nombre de la app (cosmético)

Buscar y reemplazar en todos los HTML:
- `"MDQ"` → `"CDL"`
- `"Merlin"` → `"CDL"`
- `"merlindataquality.com"` → `"cdl.com.ar"`

---

## Schema de BD para CDL

La base de datos de CDL necesita un modelo diferente al de Merlin (que es P&L multi-entidad). A continuación, el esquema recomendado para una distribuidora:

### Tablas que se reutilizan sin cambios

```sql
-- Países / zonas operativas
countries (id, code, name, currency)

-- Usuarios y seguridad
users (id, email, name, role, mfa_secret, ...)
sessions (token, user_id, expires_at)
role_permissions (role, resource, can_view, can_edit)
audit_log (ts, user_email, action, table_name, ...)

-- Exchange rates (si manejan USD)
exchange_rates (currency_from, year, month, rate, source)
```

### Tablas nuevas para CDL

```sql
-- Zonas de distribución / sucursales
CREATE TABLE zonas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL UNIQUE,   -- 'NORTE', 'SUR', 'GBA', etc.
    name        TEXT NOT NULL,
    region      TEXT,
    is_active   INTEGER NOT NULL DEFAULT 1
);

-- Vendedores / preventistas
CREATE TABLE vendedores (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT NOT NULL UNIQUE,
    name        TEXT NOT NULL,
    zona_id     INTEGER REFERENCES zonas(id),
    is_active   INTEGER NOT NULL DEFAULT 1,
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

-- Categorías de productos
CREATE TABLE categorias (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    code    TEXT NOT NULL UNIQUE,   -- 'LACTEOS', 'BEBIDAS', 'LIMPIEZA', ...
    name    TEXT NOT NULL,
    color   TEXT NOT NULL DEFAULT '#94a3b8'
);

-- Productos / SKUs
CREATE TABLE productos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    sku          TEXT NOT NULL UNIQUE,
    name         TEXT NOT NULL,
    categoria_id INTEGER REFERENCES categorias(id),
    marca        TEXT,
    unidad       TEXT NOT NULL DEFAULT 'unidad',  -- 'unidad', 'caja', 'kg', etc.
    precio_lista REAL NOT NULL DEFAULT 0,         -- precio actual en ARS
    is_active    INTEGER NOT NULL DEFAULT 1,
    updated_at   TEXT
);

-- Clientes (puntos de venta)
CREATE TABLE clientes_cdl (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    code         TEXT NOT NULL UNIQUE,   -- código de cliente
    name         TEXT NOT NULL,
    tipo         TEXT NOT NULL DEFAULT 'minorista',  -- 'supermercado', 'mayorista', 'minorista'
    zona_id      INTEGER REFERENCES zonas(id),
    vendedor_id  INTEGER REFERENCES vendedores(id),
    cuit         TEXT,
    direccion    TEXT,
    localidad    TEXT,
    provincia    TEXT,
    is_active    INTEGER NOT NULL DEFAULT 1,
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

-- Pedidos de venta
CREATE TABLE pedidos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    numero_pedido   TEXT NOT NULL UNIQUE,
    fecha_pedido    TEXT NOT NULL,       -- ISO 8601
    fecha_entrega   TEXT,
    cliente_id      INTEGER NOT NULL REFERENCES clientes_cdl(id),
    vendedor_id     INTEGER REFERENCES vendedores(id),
    zona_id         INTEGER REFERENCES zonas(id),
    estado          TEXT NOT NULL DEFAULT 'pendiente',  -- 'pendiente','entregado','cancelado'
    monto_total_ars REAL NOT NULL DEFAULT 0,
    monto_total_usd REAL,
    year            INTEGER NOT NULL,
    month           INTEGER NOT NULL,
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
CREATE INDEX idx_pedidos_periodo ON pedidos(year, month);
CREATE INDEX idx_pedidos_cliente ON pedidos(cliente_id);

-- Líneas de pedido
CREATE TABLE pedido_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id   INTEGER NOT NULL REFERENCES pedidos(id),
    producto_id INTEGER NOT NULL REFERENCES productos(id),
    cantidad    REAL    NOT NULL DEFAULT 0,
    precio_unit REAL    NOT NULL DEFAULT 0,
    descuento   REAL    NOT NULL DEFAULT 0,  -- porcentaje
    monto       REAL    NOT NULL DEFAULT 0   -- (cantidad * precio_unit) * (1 - descuento/100)
);
CREATE INDEX idx_pedido_items ON pedido_items(pedido_id);

-- Stock por depósito
CREATE TABLE stock (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    producto_id INTEGER NOT NULL REFERENCES productos(id),
    deposito    TEXT NOT NULL DEFAULT 'central',
    cantidad    REAL NOT NULL DEFAULT 0,
    updated_at  TEXT
    UNIQUE(producto_id, deposito)
);

-- Cobranzas
CREATE TABLE cobranzas (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id  INTEGER NOT NULL REFERENCES clientes_cdl(id),
    pedido_id   INTEGER REFERENCES pedidos(id),
    fecha       TEXT    NOT NULL,
    monto_ars   REAL    NOT NULL DEFAULT 0,
    metodo      TEXT    NOT NULL DEFAULT 'efectivo',  -- 'efectivo','transferencia','cheque'
    estado      TEXT    NOT NULL DEFAULT 'pendiente', -- 'pendiente','cobrado','rechazado'
    observacion TEXT,
    created_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

-- P&L CDL (mismo esquema que Merlin)
-- Reutilizar: countries, account_sections, accounts, pl_monthly, pl_budget
-- Solo cambiar: country codes → 'CDL' como entidad única o por sucursal
```

---

## Módulos de la UI de CDL

### Pantalla principal: `home.html`

Reemplaza `merlin.html`. Cards con acceso a:

| Módulo | Ruta | Descripción |
|--------|------|-------------|
| Ventas | `/cdl/ventas` | Analytics de ventas por cliente/zona/producto |
| Pedidos | `/cdl/pedidos` | ABM y seguimiento de pedidos |
| Clientes | `/cdl/clientes` | Cartera de clientes, cobranzas |
| Inventario | `/cdl/stock` | Stock por depósito y SKU |
| P&L | `/cdl/eerr` | Estado de resultados (reutilizar `index.html`) |
| Presupuesto | `/cdl/presupuesto` | Objetivos de venta por zona/vendedor |
| Admin | `/cdl/admin` | Usuarios, permisos, auditoría (reutilizar `users.html`) |

### `ventas.html` — Analytics de ventas

Adaptar `ventas_merlin.html`. Cambios:
- KPIs: Ventas totales (ARS/USD), Ticket promedio, Clientes activos, Pedidos del mes
- Gráficos: Tendencia mensual, Por zona, Por categoría, Por vendedor, Por cliente (heatmap)
- Tabla cliente × mes (heatmap como en Merlin)
- Filtros: Zona, Categoría, Vendedor, Tipo de cliente, Período
- Exportar PDF multi-período

### `eerr.html` (o `index.html` adaptado)

El módulo de P&L de Merlin es 100% reutilizable. Solo adaptar:
- Secciones contables de CDL (costo de ventas, distribución, administración, financiero)
- Parsers de PDF si contabilidad exporta en formato diferente

---

## Flujo de datos en CDL

### Opción A — Entrada manual + API

```
Vendedor cierra pedido en tablet/web
        ↓
POST /api/pedidos/save → SQLite
        ↓
Pantalla de Ventas consume /api/ventas/analytics
```

### Opción B — Importación desde sistema legado

```
Sistema ERP/facturación exporta Excel/CSV
        ↓
load_cdl.py (similar a load_db.py)
  - parse_excel_ventas(path)
  - upsert_pedidos(con, rows)
        ↓
SQLite → Dashboard
```

### Opción C — Parseo de PDFs (como Merlin AR)

Si el sistema actual genera PDFs de ventas:

```
PDFs de ventas por mes
        ↓
parse_ventas_pdf(path)  ← adaptar los parsers de Merlin
        ↓
build_data() → data.json → SQLite
```

---

## Paso a paso para iniciar CDL

### 1. Copiar la estructura base

```bash
# Copiar el proyecto como base
cp -r merlin-eerr/ cdl/
cd cdl/

# Limpiar archivos específicos de Merlin
rm -f datos/AR/*.pdf datos/MX/*.pdf datos/merlin.db
rm -f datos/fernet.key datos/certs/*
```

### 2. Instalar dependencias (iguales que Merlin)

```bash
pip install PyPDF2 openpyxl pyotp cryptography anthropic
```

### 3. Adaptar `db.py`

Agregar las tablas nuevas de CDL al `SCHEMA` al final del `CREATE TABLE IF NOT EXISTS` existente.

Agregar upsert functions:

```python
def upsert_pedido(con, numero, fecha, cliente_id, vendedor_id, zona_id, 
                  estado, monto, year, month):
    con.execute('''
        INSERT INTO pedidos (numero_pedido,fecha_pedido,cliente_id,vendedor_id,
                             zona_id,estado,monto_total_ars,year,month)
        VALUES (?,?,?,?,?,?,?,?,?)
        ON CONFLICT(numero_pedido) DO UPDATE SET
          estado=excluded.estado,
          monto_total_ars=excluded.monto_total_ars
    ''', (numero,fecha,cliente_id,vendedor_id,zona_id,estado,monto,year,month))
```

### 4. Adaptar `server.py`

```python
# Al inicio de server.py, cambiar:
APP_NAME  = 'CDL'
APP_ROUTE = '/cdl'
PORT      = 8766      # puerto diferente para correr ambas apps en paralelo

# Rutas nuevas:
elif self.path == '/cdl/ventas':
    self._html('ventas.html')
elif self.path == '/api/ventas/analytics':
    self._handle_ventas_analytics()
elif self.path.startswith('/api/pedidos'):
    self._handle_pedidos()
```

### 5. Crear `auth_config.py` para CDL

```python
GOOGLE_CLIENT_ID     = "NUEVO-CLIENT-ID.apps.googleusercontent.com"
GOOGLE_CLIENT_SECRET = "NUEVO-SECRET"
GOOGLE_REDIRECT_URI  = "https://localhost:8766/auth/callback"
```

### 6. Generar certificados y clave Fernet

```bash
mkdir datos\certs
openssl req -x509 -newkey rsa:4096 -keyout datos/certs/key.pem -out datos/certs/cert.pem -days 3650 -nodes -subj "/CN=localhost"
python -c "from cryptography.fernet import Fernet; open('datos/fernet.key','wb').write(Fernet.generate_key())"
```

### 7. Crear `load_cdl.py`

Basado en `load_db.py`, adaptar con `ENTITY_MAP` de CDL:

```python
ENTITY_MAP = {
    'cdl2024': ('CDL', 2024),
    'cdl2025': ('CDL', 2025),
    'cdl2026': ('CDL', 2026),
}
```

### 8. Iniciar el servidor CDL

```bash
python dashboard/server.py
# → https://localhost:8766
```

---

## Checklist de inicio CDL

- [ ] `auth_config.py` con credenciales Google OAuth para dominio CDL
- [ ] `auth.py` con `ALLOWED_DOMAIN` y `SUPERADMIN_EMAIL` actualizados
- [ ] `db.py` con tablas de CDL agregadas al `SCHEMA`
- [ ] `server.py` con rutas CDL y `APP_ROUTE = '/cdl'`
- [ ] `datos/fernet.key` generado y en backup
- [ ] `datos/certs/` con certificado TLS nuevo
- [ ] `DEV_MODE = False` en server.py antes de compartir con usuarios
- [ ] `python load_cdl.py` para carga inicial de datos
- [ ] Primer usuario `superadmin` creado y MFA configurado

---

## Comparación de módulos Merlin → CDL

| Merlin | CDL equivalente | Cambios necesarios |
|--------|----------------|-------------------|
| `index.html` (EERR) | `eerr.html` (P&L CDL) | Secciones contables del chart of accounts de CDL |
| `ventas_merlin.html` | `ventas.html` | Cambiar `merlin_sales` → `pedidos`; agregar filtros zona/vendedor |
| `salary.html` | `vendedores.html` | Adaptar: vendedores por zona en lugar de empleados por área |
| `devengo_merlin.html` | (opcional) `devengo.html` | Si CDL necesita devengo de pedidos a cuenta |
| `presupuesto.html` | `objetivos.html` | Objetivos de venta por zona/vendedor/categoría en lugar de P&L |
| `users.html` | `users.html` (sin cambios) | 100% reutilizable |
| `latam_market.html` | N/A | No aplica para CDL |
| `teaser_general.html` | N/A o `pitch.html` | Si CDL necesita presentación de inversores |

---

## Diferencias clave de modelo de datos

| Concepto | Merlin | CDL |
|----------|--------|-----|
| Unidad operativa | País (AR/MX/US) | Zona/Sucursal |
| Moneda funcional | Multi-moneda (ARS/MXN/USD) | ARS (con opcional USD) |
| Fuente de datos | PDFs de contabilidad | PDFs de ventas o entrada manual |
| Clientes | Clientes del servicio SaaS | Puntos de venta / compradores |
| "Producto" | Licencia Merlin | SKU / producto de consumo masivo |
| Recurrencia | MRR/ARR de licencias | Frecuencia de pedido por cliente |
| KPIs clave | Ingresos USD, ARR, Resultado | Ventas ARS, Fill rate, Días de cobranza |

---

## Recomendaciones arquitectónicas

1. **Mantener SQLite al inicio.** Para un equipo de ~10 usuarios internos, SQLite WAL es suficiente. Migrar a PostgreSQL recién cuando haya concurrencia alta o más de 50 GB de datos.

2. **Un servidor Python por app.** Correr Merlin en 8765 y CDL en 8766. No mezclar en el mismo proceso.

3. **Reutilizar `db.py` al 100%.** Agregar tablas CDL al `SCHEMA` en lugar de crear un archivo separado. Las migraciones automáticas `ALTER TABLE ADD COLUMN` siguen funcionando.

4. **El patrón `build_data()` → `data.json` → endpoints** es el corazón de Merlin. Para CDL, si los datos cambian en tiempo real (pedidos entrando durante el día), preferir endpoints que lean directamente de SQLite sin pasar por caché en disco.

5. **Autenticación**: el sistema OAuth + MFA de Merlin es production-ready. Copiarlo sin cambios salvo el dominio y las credenciales.

6. **Frontend vanilla**: no agregar React/Vue/Angular. El patrón HTML + Chart.js + fetch funciona perfectamente para dashboards internos y evita el overhead de un build pipeline.
