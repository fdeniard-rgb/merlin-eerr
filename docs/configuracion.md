# Configuración del Sistema

---

## Variables en server.py

Las configuraciones principales están como constantes al inicio de `dashboard/server.py`:

### DEV_MODE

```python
DEV_MODE = False   # SIEMPRE False en producción
```

Con `True`: bypasea OAuth, MFA y devuelve siempre una sesión superadmin para `dev@local`. Útil solo para desarrollo local sin acceso a Google OAuth.

### Tipos de cambio ARS/USD (BNA)

```python
# Cotización BNA fin de mes (pesos argentinos por 1 dólar)
RATES_2024 = [824.0, 840.0, 860.0, 895.0, 920.0, 940.0,
              940.0, 940.0, 960.0, 990.0, 1010.0, 1025.0]

RATES_2025 = [1073.5, 1084.25, 1095.0, 1105.0, 1114.5, 1122.0,
              1130.0, 1138.5, 1147.0, 1155.5, 1165.0, 1174.0]

RATES_2026 = [1060.0, 1070.5, 1081.0, 1091.5, 1102.0, 1112.5,
              1123.0, 1133.5, 1144.0, 1154.5, 1165.0, 1175.5]
# Índice 0 = Enero, índice 11 = Diciembre
```

### Tipos de cambio MXN/USD (Banxico FIX)

```python
RATES_MXN_USD_2025 = [20.56, 20.27, 20.05, 19.89, 19.95, 18.37,
                       17.60, 19.47, 19.62, 20.06, 20.57, 20.64]

RATES_MXN_USD_2026 = [20.45, 20.56, 20.75, 17.47, 21.00, 21.00,
                       21.00, 21.00, 21.00, 21.00, 21.00, 21.00]
# Los valores futuros son estimaciones hasta que se actualicen
```

### IPC Argentina (INDEC — variación mensual %)

```python
IPC_2024 = [20.6, 13.2, 11.0, 8.8, 4.2, 4.6,
            4.0, 4.2, 3.5, 2.4, 2.4, 2.7]

IPC_2025 = [2.3, 2.4, 3.7, 3.3, 3.3, 3.4,
            3.0, 2.8, 2.5, 2.5, 2.5, 2.5]

IPC_2026 = [2.2, 2.4, 3.3, 2.8, 2.7, 2.8,
            2.5, 2.5, 2.5, 2.5, 2.5, 2.5]
```

### Rutas de archivos

```python
# Directorios de datos por país
AR_DIR   = Path(__file__).parent.parent / 'datos' / 'AR'
MX_DIR   = Path(__file__).parent.parent / 'datos' / 'MX'
EEUU_DIR = Path(__file__).parent.parent / 'datos' / 'EEUU'

# Base de datos
DB_PATH = Path(__file__).parent.parent / 'datos' / 'merlin.db'

# Caché de datos compilados
DATA_JSON = Path(__file__).parent / 'data.json'
```

---

## Configuración de IA (`datos/config.json`)

Este archivo controla qué modelo de IA se usa para el chat financiero.

### Opción A — Ollama (local, sin costo)

```json
{
  "ai_provider": "ollama",
  "ollama_model": "llama3.2:latest",
  "ollama_url": "http://localhost:11434"
}
```

Para instalar Ollama: https://ollama.ai  
Para descargar el modelo: `ollama pull llama3.2`

### Opción B — Anthropic Claude (cloud)

```json
{
  "ai_provider": "anthropic",
  "anthropic_api_key": "sk-ant-..."
}
```

O usando variable de entorno:
```bash
set ANTHROPIC_API_KEY=sk-ant-...
```

La API key puede configurarse desde la UI en `/merlin-eerr/presupuesto` (panel de configuración IA, solo admins).

### Sin IA

```json
{}
```

O simplemente no crear el archivo. El botón de chat no aparecerá.

---

## Credenciales OAuth (`dashboard/auth_config.py`)

```python
GOOGLE_CLIENT_ID     = "xxxxxxxx-xxxxxxxx.apps.googleusercontent.com"
GOOGLE_CLIENT_SECRET = "GOCSPX-xxxxxxxxxxxxxxxxxxxxxxxx"
GOOGLE_REDIRECT_URI  = "https://localhost:8765/auth/callback"
```

El dominio admitido está restringido por el parámetro `hd=merlindataquality.com` en el request OAuth.

### Configuración en Google Cloud Console

1. Proyecto: "Merlin Data Quality" (o el nombre elegido)
2. APIs habilitadas: Google People API, Google OAuth 2.0
3. Authorized redirect URIs:
   - `https://localhost:8765/auth/callback`
   - Si hay producción: `https://tu-dominio.com/auth/callback`

---

## Certificados TLS

**Ubicación**: `datos/certs/cert.pem` y `datos/certs/key.pem`

El servidor inicia con:
```python
import ssl
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain('datos/certs/cert.pem', 'datos/certs/key.pem')
httpd.socket = context.wrap_socket(httpd.socket, server_side=True)
```

### Regenerar certificado autofirmado

```bash
openssl req -x509 -newkey rsa:4096 \
  -keyout datos/certs/key.pem \
  -out datos/certs/cert.pem \
  -days 3650 -nodes \
  -subj "/CN=localhost/O=Data Quality/C=US"
```

### Usar certificado real (Let's Encrypt)

Si el servidor está accesible por dominio público:
```bash
certbot certonly --standalone -d tu-dominio.com
cp /etc/letsencrypt/live/tu-dominio.com/fullchain.pem datos/certs/cert.pem
cp /etc/letsencrypt/live/tu-dominio.com/privkey.pem   datos/certs/key.pem
```

---

## Puerto del servidor

El puerto está definido al final de `server.py`:

```python
PORT = 8765
server_address = ('', PORT)
httpd = HTTPServer(server_address, Handler)
```

Para cambiar el puerto: modificar `PORT = 8765` en `server.py`.

---

## Usuarios permitidos (whitelist)

La lista de emails autorizados está en `dashboard/auth.py`:

```python
ALLOWED_USERS = {
    'fdeniard@merlindataquality.com',
    'slmazares@merlindataquality.com',
    'sframarin@merlindataquality.com',
    'econcalves@merlindataquality.com',
    'pdisanti@merlindataquality.com',
}
```

Para agregar un usuario nuevo, agregar su email aquí **y** luego usar `/merlin-eerr/admin` → "Agregar usuario" para asignarle el rol.

---

## Duración de sesiones

```python
# auth.py
SESSION_HOURS = 8      # Sesión completa: 8 horas
PREAUTH_SECS  = 600    # Pre-auth (post-OAuth, pre-MFA): 10 minutos
```

---

## Parámetros de presupuesto Excel

Los offsets de columna/fila para parsear los Excel de presupuesto están hardcodeados en `server.py`:

```python
# PPTO-2026-AR.xlsx — Columnas USD (índice base 0)
AR_PPTO_USD_COLS  = [7, 11, 15, 19, 23, 27, 32, 36, 40, 44, 48, 52]
# Columnas TC (tipo de cambio presupuestado)
AR_PPTO_TC_COLS   = [6, 10, 14, 18, 22, 26, 31, 35, 39, 43, 47, 51]
# Fila del TC en el Excel
AR_PPTO_TC_ROW    = 4

# PPTO-2026-MX.xlsx — Columnas MXN
MX_PPTO_COLS      = [5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25, 27]
```

Si la estructura del Excel cambia (nueva versión), actualizar estos valores.

---

## Configuración de SQLite

```python
# db.py
PRAGMA journal_mode = WAL        # Write-Ahead Logging (mejor concurrencia)
PRAGMA foreign_keys = ON         # Integridad referencial activada
```

SQLite WAL permite lecturas simultáneas mientras se escribe, lo que evita bloqueos en el servidor single-threaded.

---

## Archivo INICIAR_DASHBOARD.bat

```bat
@echo off
cd /d %~dp0
python dashboard\server.py
pause
```

Doble clic para iniciar. Si Python no está en el PATH, especificar la ruta completa: `C:\Python311\python.exe`.

---

## Checklist pre-producción

- [ ] `DEV_MODE = False` en `server.py`
- [ ] Certificado TLS con CA real (no autofirmado)
- [ ] `auth_config.py` con credenciales reales de Google OAuth
- [ ] `datos/fernet.key` generado y en backup
- [ ] `datos/merlin.db` inicializado con `python load_db.py`
- [ ] Todos los archivos de datos en `datos/AR/`, `datos/MX/`, `datos/EEUU/`
- [ ] HTTPS forzado (el servidor ya lo hace por defecto)
- [ ] Backup periódico de `datos/merlin.db` y `datos/fernet.key`
