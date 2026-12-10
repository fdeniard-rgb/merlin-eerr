# Arquitectura del Sistema

## Stack tecnológico

| Capa | Tecnología | Notas |
|------|-----------|-------|
| **Servidor HTTP** | Python `http.server.SimpleHTTPRequestHandler` | Sin framework externo |
| **Base de datos** | SQLite 3 (modo WAL) | Archivo único `datos/merlin.db` |
| **Frontend** | HTML5 + JavaScript vanilla | Sin React/Vue/Angular |
| **Gráficos** | Chart.js v4.4.0 | CDN |
| **Fuentes** | Montserrat (Google Fonts) | CDN |
| **Autenticación** | Google OAuth 2.0 + TOTP (pyotp) | |
| **Encriptación** | Fernet (cryptography) | Secretos MFA |
| **TLS** | Certificado autofirmado | `datos/certs/cert.pem` |
| **Parsing PDF** | PyPDF2 | PDFs de contabilidad |
| **Parsing Excel** | openpyxl | Presupuestos y sueldos |
| **IA (opcional)** | Ollama (local) o Anthropic Claude | Chat financiero |

---

## Estructura del proyecto

```
merlin-eerr/
│
├── dashboard/                  # Código fuente de la aplicación
│   ├── server.py               # Servidor principal (~2935 líneas)
│   ├── db.py                   # Modelo de datos SQLite (~677 líneas)
│   ├── auth.py                 # OAuth 2.0 + MFA + sesiones
│   ├── auth_config.py          # Credenciales OAuth (CLIENT_ID, SECRET)
│   ├── security.py             # Integridad SHA-256 de archivos
│   ├── crypto.py               # Fernet (encriptación de campos)
│   ├── salary_parser.py        # Parser de Excel de sueldos
│   ├── data.json               # Caché compilada de datos (generada)
│   │
│   ├── merlin.html             # Pantalla principal (cards de módulos)
│   ├── index.html              # Estado de Resultados (P&L) + upload BP/Mayores
│   ├── presupuesto.html        # Presupuesto 2026
│   ├── salary.html             # Salarios y áreas
│   ├── us_ventas.html          # Ventas USA (ABM manual)
│   ├── ventas_merlin.html      # Ventas Merlin (analytics multi-cliente)
│   ├── devengo_merlin.html     # Ventas Devengadas (devengo por período)
│   ├── latam_market.html       # LATAM Market Intelligence
│   ├── teaser_general.html     # Investment Teaser (M&A)
│   ├── valuation.html          # Calculadora de valoración
│   ├── users.html              # Administración de usuarios
│   ├── organigrama.html        # Organigrama (redirige a salarios)
│   ├── login.html              # Login con Google
│   ├── mfa_setup.html          # Configuración inicial de MFA
│   └── mfa_verify.html         # Verificación TOTP
│
├── datos/                      # Datos y configuración
│   ├── merlin.db               # Base de datos SQLite (WAL)
│   ├── config.json             # Configuración IA (Ollama/Anthropic)
│   ├── fernet.key              # Clave de encriptación Fernet
│   ├── certs/
│   │   ├── cert.pem            # Certificado TLS autofirmado
│   │   └── key.pem             # Clave privada TLS
│   │
│   ├── AR/                     # Datos Argentina
│   │   ├── MM-YYYY-BP.pdf      # Balance de Prueba mensual
│   │   ├── MM-YYYY-Mayores.pdf # Libro Mayor mensual
│   │   ├── Detalle Sueldos.xlsx
│   │   └── PPTO-2026-AR.xlsx
│   │
│   ├── MX/                     # Datos México
│   │   ├── DQMX-MM-YYYY.pdf    # Balanza de Comprobación mensual
│   │   └── PPTO-2026-MX.xlsx
│   │
│   └── EEUU/                   # Datos Estados Unidos
│       ├── DATA QUALITY USA-2025.pdf
│       ├── PPTO-2026-EEUU.xlsx
│       └── INVOICES/
│           └── DINET Invoice *.pdf
│
├── load_db.py                  # Script de carga inicial/recarga
├── INICIAR_DASHBOARD.bat       # Lanzador Windows
└── docs/                       # Esta documentación
```

---

## Flujo de datos general

```
Archivos fuente (PDFs / Excel)
         │
         ▼
    build_data()               ← server.py
    (parsea todo, construye estructura JSON)
         │
         ├──► data.json        ← Caché en disco (lectura rápida)
         │
         └──► merlin.db        ← SQLite (via load_db.py / /api/refresh)
                   │
                   ▼
           Endpoints API
           (/api/us/sales, /api/salaries/monthly, etc.)
                   │
                   ▼
         Frontend HTML/JS
         (index.html, salary.html, etc.)
```

---

## Flujo de una request HTTP

```
Browser ──HTTPS──► Handler.do_GET() / do_POST()
                        │
                        ├─ _handle_auth_get()      # Login, OAuth, MFA
                        ├─ _handle_users_get()     # /api/users/me, /api/salaries/*, /api/us/sales, etc.
                        ├─ _require_auth()         # Verifica cookie de sesión
                        │
                        ├─ Ruta específica:
                        │   ├─ /api/budget_data    → lee data.json + BD
                        │   ├─ /api/us/sales       → SQLite us_license_sales
                        │   ├─ /refresh            → build_data() → data.json + BD
                        │   ├─ /merlin-eerr/eerr   → sirve index.html
                        │   └─ /api/chat           → LLM (Ollama/Anthropic) SSE
                        │
                        └─ else: super().do_GET()  # Archivos estáticos
```

---

## Modelo de datos (resumen)

```
countries ─────────────────────────────────────┐
    │                                           │
    ├─► accounts ──► pl_monthly                │
    │                                           │
    ├─► pl_budget                              │
    │                                          │
    └─► transactions                           │
                                               │
salary_areas ◄─── salary_details ─────────────┘
                        │
               salary_employees

users ──► sessions
  │
  └─► role_permissions

us_license_sales   (independiente)
cons_groups ──► cons_account_map
```

---

## Módulos del sistema

```
┌──────────────────────────────────────────────────────────────────────┐
│                        merlin.html (home)                            │
├────────┬─────────┬─────────┬─────────┬─────────┬─────────┬──────────┤
│  EERR  │Presupu. │Salarios │US Ventas│ Ventas  │Devengo  │  Admin   │
│index.  │presupu. │salary.  │us_ventas│ventas_  │devengo_ │users.html│
│html    │html     │html     │.html    │merlin.  │merlin.  │          │
│        │         │         │         │html     │html     │          │
├────────┴─────────┴─────────┴─────────┴─────────┴─────────┴──────────┤
│          LATAM Market (latam_market.html) · Teaser (teaser_general)  │
├──────────────────────────────────────────────────────────────────────┤
│                       server.py (API + Parsers)                      │
├──────────────────────────────────────────────────────────────────────┤
│                  db.py  ·  auth.py  ·  security.py                   │
├──────────────────────────────────────────────────────────────────────┤
│                         datos/merlin.db                              │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Ciclo de vida de datos mensuales

### Cuando llega un nuevo mes (ej. Mayo 2026):

1. **Argentina**: Contabilidad exporta `05-2026-BP.pdf` y `05-2026-Mayores.pdf` → copiar a `datos/AR/`
2. **México**: Contabilidad exporta `DQMX-05-2026.pdf` → copiar a `datos/MX/`
3. **Sueldos**: Actualizar `datos/AR/Detalle Sueldos.xlsx` con hoja "Mayo 2026"
4. **USA**: Cargar facturas en `/merlin-eerr/us-ventas` o via `/api/us/sales/save`
5. **Tipos de cambio**: Actualizar `RATES_2026` en `server.py` con valores Banxico/BNA del mes
6. **Refresh**: Llamar a `https://localhost:8765/api/refresh` (o usar botón en la UI)

---

## Consideraciones de rendimiento

- `data.json` actúa como caché: el parsing de PDFs se hace solo al llamar `/refresh`
- SQLite WAL permite lecturas concurrentes sin bloquear escrituras
- El servidor es single-threaded (Python `HTTPServer`); suficiente para uso interno (~10 usuarios)
- Los archivos HTML y JS son completamente estáticos; no hay bundler ni build step

---

## Limitaciones conocidas

| Limitación | Impacto | Solución futura |
|-----------|---------|----------------|
| Single-threaded | Requests simultáneas se encolan | Migrar a ThreadingHTTPServer o FastAPI |
| SQLite | No escala a miles de usuarios concurrentes | PostgreSQL si se necesita |
| Certificado autofirmado | Warning en browsers | Let's Encrypt + dominio propio |
| DEV_MODE | Bypasea login completamente | Siempre `False` en producción |
| data.json en disco | No es real-time | Llamar `/refresh` después de cada carga |
