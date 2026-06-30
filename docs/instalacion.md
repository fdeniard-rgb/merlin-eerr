# Instalación y Setup

Guía completa para instalar y poner en marcha Merlin desde cero en un equipo Windows.

---

## Requisitos previos

| Requisito | Versión mínima | Verificar con |
|-----------|---------------|--------------|
| Python | 3.11+ | `python --version` |
| pip | Incluido con Python | `pip --version` |
| Google Chrome / Edge | Cualquier versión moderna | — |
| Cuenta Google | @merlindataquality.com | — |

---

## 1. Obtener el código

```bash
# Opción A: clonar el repositorio
git clone <repo-url> merlin-eerr
cd merlin-eerr

# Opción B: descomprimir ZIP
unzip merlin-eerr.zip
cd merlin-eerr
```

---

## 2. Instalar dependencias Python

```bash
pip install PyPDF2 openpyxl pyotp cryptography anthropic
```

Dependencias completas:

| Paquete | Uso |
|---------|-----|
| `PyPDF2` | Parsing de PDFs de Argentina y México |
| `openpyxl` | Lectura de Excel (presupuestos, sueldos) |
| `pyotp` | TOTP para MFA (Google Authenticator) |
| `cryptography` | Fernet para encriptar secretos MFA |
| `anthropic` | API de Claude (opcional, solo si se usa IA cloud) |

> Todos los demás módulos usados (`sqlite3`, `http.server`, `json`, `hashlib`, `ssl`, etc.) son parte de la biblioteca estándar de Python.

---

## 3. Configurar credenciales OAuth de Google

El archivo `dashboard/auth_config.py` contiene las credenciales de Google OAuth 2.0.

```python
# dashboard/auth_config.py
GOOGLE_CLIENT_ID     = "xxxxxxxx.apps.googleusercontent.com"
GOOGLE_CLIENT_SECRET = "GOCSPX-xxxxxxxxxxxxxxxxxx"
GOOGLE_REDIRECT_URI  = "https://localhost:8765/auth/callback"
```

Para obtener las credenciales:
1. Ir a [Google Cloud Console](https://console.cloud.google.com/)
2. Crear proyecto → APIs & Services → Credentials
3. Crear **OAuth 2.0 Client ID** (tipo: Web Application)
4. Agregar `https://localhost:8765/auth/callback` en Authorized redirect URIs
5. Copiar Client ID y Client Secret

---

## 4. Generar certificado TLS autofirmado

El servidor requiere HTTPS. Los certificados van en `datos/certs/`.

```bash
# Crear carpeta si no existe
mkdir datos\certs

# Generar certificado autofirmado (válido 10 años)
openssl req -x509 -newkey rsa:4096 -keyout datos/certs/key.pem -out datos/certs/cert.pem -days 3650 -nodes -subj "/CN=localhost"
```

> Si no tenés `openssl` instalado, podés usar Git Bash o WSL.

---

## 5. Generar clave Fernet

Se usa para encriptar secretos MFA en la base de datos.

```bash
python -c "from cryptography.fernet import Fernet; open('datos/fernet.key','wb').write(Fernet.generate_key())"
```

> **Importante**: guardar backup de `datos/fernet.key`. Si se pierde, los secretos MFA de todos los usuarios quedan ilegibles y deberán reconfigurar su autenticador.

---

## 6. Inicializar la base de datos

La base de datos se crea automáticamente al iniciar el servidor por primera vez. También podés inicializarla manualmente:

```bash
python -c "import sys; sys.path.insert(0,'dashboard'); import db; con = db.connect(); con.close(); print('DB inicializada')"
```

Esto ejecuta el `SCHEMA` completo y las migraciones seguras definidas en `db.py`.

---

## 7. Cargar datos iniciales

```bash
# Carga completa (tipos de cambio + IPC + P&L + presupuestos + sueldos)
python load_db.py

# Solo tipos de cambio e IPC
python load_db.py --rates

# Solo P&L y presupuestos
python load_db.py --pl

# Solo sueldos
python load_db.py --salaries
```

> Antes de ejecutar, verificar que los archivos fuente estén en las carpetas correctas (ver sección [Estructura de archivos](#estructura-de-archivos-de-datos)).

---

## 8. Iniciar el servidor

```bash
# Desde la raíz del proyecto
python dashboard/server.py
```

O usar el batch incluido:

```bash
INICIAR_DASHBOARD.bat
```

El servidor imprimirá algo como:

```
Serving on https://localhost:8765
```

---

## 9. Primer login

1. Abrir `https://localhost:8765` en el navegador
2. Aceptar el warning del certificado autofirmado (Advanced → Proceed)
3. Clic en **"Continuar con Google"**
4. Autenticarse con cuenta `@merlindataquality.com`
5. Si es la primera vez: configurar MFA escaneando el QR con Google Authenticator o Authy
6. Si ya tiene MFA: ingresar el código de 6 dígitos

---

## 10. Modo desarrollo (DEV_MODE)

Para desarrollo local sin pasar por OAuth ni MFA:

```python
# En dashboard/server.py, línea ~22
DEV_MODE = True   # ← Activa bypass de login
```

Con `DEV_MODE = True`, el sistema crea automáticamente una sesión con rol `superadmin` para el usuario `dev@local`.

> **⚠️ NUNCA usar DEV_MODE = True en producción.**

---

## Estructura de archivos de datos

Antes de la primera carga, verificar que existan los siguientes archivos:

```
datos/
├── AR/
│   ├── 01-2025-BP.pdf              # (y 02 a 12)
│   ├── 01-2025-Mayores.pdf         # (y 02 a 12)
│   ├── 01-2026-BP.pdf              # (meses disponibles)
│   ├── 01-2026-Mayores.pdf
│   ├── Detalle Sueldos.xlsx        # Nómina con sheets por mes
│   └── PPTO-2026-AR.xlsx
│
├── MX/
│   ├── DQMX-01-2025.pdf           # (y 02 a 12)
│   ├── DQMX-01-2026.pdf           # (meses disponibles)
│   └── PPTO-2026-MX.xlsx
│
├── EEUU/
│   ├── DATA QUALITY USA-2025.pdf  # P&L anual USA
│   ├── PPTO-2026-EEUU.xlsx
│   └── INVOICES/
│       └── *.pdf                  # Facturas individuales (opcional)
│
└── PPTO.xlsx                      # Presupuesto consolidado (legacy)
```

---

## Variables de entorno opcionales

```bash
# API key de Anthropic Claude (si se prefiere sobre Ollama)
set ANTHROPIC_API_KEY=sk-ant-xxxxxxxx
```

---

## Troubleshooting

### "SSL handshake failed"
El browser rechaza el certificado autofirmado. Solución: en Chrome/Edge ir a `https://localhost:8765`, hacer clic en "Advanced" → "Proceed to localhost (unsafe)".

### "No module named 'PyPDF2'"
Ejecutar `pip install PyPDF2`.

### "Database is locked"
Indica que hay otro proceso con la DB abierta. Verificar que no haya otra instancia del servidor corriendo. SQLite WAL reduce este problema, pero pueden ocurrir en escrituras concurrentes.

### "MFA secret could not be decrypted"
El archivo `datos/fernet.key` fue modificado o eliminado. Los usuarios afectados deben desactivar MFA desde la base de datos directamente:
```bash
python -c "import sys; sys.path.insert(0,'dashboard'); import db; con=db.connect(); con.execute('UPDATE users SET mfa_enabled=0, mfa_secret=NULL WHERE email=?', ('user@merlindataquality.com',)); con.commit()"
```

### El servidor inicia pero `/refresh` falla
Verificar que los PDFs y Excel estén en las rutas correctas. Revisar la traza completa en la salida de consola del servidor.

### Login redirige en loop
Verificar que `auth_config.py` tenga las credenciales correctas de Google OAuth y que el URI de redirección esté habilitado en Google Cloud Console.

---

## Actualización del sistema

Para actualizar el código:

```bash
git pull origin main
# Reiniciar el servidor
```

Si hay cambios en `db.py` (nuevas tablas o columnas), las migraciones son automáticas: `db.connect()` ejecuta `SCHEMA` con `CREATE TABLE IF NOT EXISTS` y el bloque de migraciones `ALTER TABLE ... ADD COLUMN`.

---

## Backup

Hacer backup periódico de:

```
datos/merlin.db        # Base de datos completa
datos/fernet.key       # Clave de encriptación (CRÍTICO)
datos/certs/           # Certificados TLS
dashboard/auth_config.py  # Credenciales OAuth
```

Script de backup mínimo (Windows):

```bat
@echo off
set DEST=C:\Backups\merlin-%date:~-4,4%%date:~-7,2%%date:~-10,2%
mkdir %DEST%
copy datos\merlin.db %DEST%\
copy datos\fernet.key %DEST%\
echo Backup completo en %DEST%
```
