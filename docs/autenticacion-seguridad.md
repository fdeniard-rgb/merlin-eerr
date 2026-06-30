# Autenticación y Seguridad

---

## Flujo de autenticación completo

```
1.  Usuario → https://localhost:8765
2.  Servidor verifica cookie merlin_session → no existe o inválida
3.  Redirige a /login
4.  Usuario hace clic en "Continuar con Google"
5.  → GET /auth/start?next=/merlin-eerr
6.  Servidor genera state (nonce), redirige a:
         accounts.google.com/o/oauth2/v2/auth
         ?client_id=...&redirect_uri=...&scope=openid+email+profile
         &hd=merlindataquality.com   ← solo permite este dominio
7.  Usuario ingresa credenciales Google y autoriza
8.  Google redirige a /auth/callback?code=XXXX&state=YYYY
9.  Servidor valida state (anti-CSRF)
10. exchange_code(code) → obtiene access_token de Google
11. get_google_user(token) → obtiene {email, name, picture, sub}
12. Valida dominio @merlindataquality.com ✓
13. Verifica whitelist de emails en ALLOWED_USERS ✓
14. get_or_create_user() → crea o recupera usuario de BD
15. Verifica is_active = 1 ✓
16. Genera preauth_token (UUID, 10 min de vida)
17. Guarda cookie merlin_preauth=<token> (HttpOnly, 600s)

SI el usuario NO tiene MFA configurado:
    → Redirige a /mfa/setup
    → GET /mfa/setup/qr → genera secret TOTP aleatorio
    → Muestra QR Code con la URI del autenticador
    → Usuario escanea con Google Authenticator / Authy
    → POST /mfa/setup/confirm {secret, code}
    → Verifica código TOTP
    → Guarda secret encriptado con Fernet en users.mfa_secret
    → Activa users.mfa_enabled = 1
    → Crea sesión completa → redirige a destino

SI el usuario YA tiene MFA:
    → Redirige a /mfa/verify
    → Usuario ingresa código de 6 dígitos
    → POST /mfa/verify/confirm {code}
    → Obtiene y consume preauth (single-use)
    → Descifra mfa_secret, verifica TOTP
    → Crea sesión completa → redirige a destino

Sesión creada:
    → Token UUID almacenado en tabla sessions
    → Cookie merlin_session=<token> (HttpOnly, SameSite=Lax)
    → Duración: 8 horas
    → También cacheada en memoria (dict en servidor)
```

---

## Cookies

| Cookie | Tipo | Duración | Propósito |
|--------|------|---------|-----------|
| `merlin_session` | HttpOnly, SameSite=Lax | 8 horas | Sesión autenticada completa |
| `merlin_preauth` | HttpOnly | 10 minutos | Post-OAuth, pre-MFA (single-use) |

---

## TOTP / MFA

- **Algoritmo**: TOTP (RFC 6238) con SHA-1, ventana de 30 segundos
- **Tolerancia**: ±1 ventana (60 segundos de drift permitido)
- **Secret**: 32 caracteres base32, generado con `os.urandom(20)`
- **Almacenamiento**: Encriptado con Fernet en `users.mfa_secret`
- **Apps compatibles**: Google Authenticator, Authy, Microsoft Authenticator, 1Password

### Configuración del autenticador

```
Issuer: Merlin
Account: usuario@merlindataquality.com
Secret: [mostrado en QR y como texto]
```

---

## Encriptación (Fernet)

```python
# crypto.py

from cryptography.fernet import Fernet

# Clave cargada desde datos/fernet.key (generada una sola vez)
def encrypt_field(secret: str) -> str:
    return fernet.encrypt(secret.encode()).decode()

def decrypt_field(encrypted: str) -> str:
    return fernet.decrypt(encrypted.encode()).decode()
```

**Usos**:
- MFA secrets (`users.mfa_secret`)

**Archivo clave**: `datos/fernet.key` — hacer backup periódico. Si se pierde, los MFA de todos los usuarios quedan ilegibles.

---

## Roles y permisos

### Roles disponibles

| Rol | Descripción |
|-----|-------------|
| `superadmin` | Acceso total a todo sin restricciones |
| `admin` | Puede editar presupuesto, tipos de cambio, crear/modificar usuarios |
| `user` | Solo visualización de P&L y salarios |

### Matriz de permisos por recurso

| Recurso | user view | user edit | admin view | admin edit |
|---------|-----------|-----------|------------|------------|
| `pl_ar` | ✗ | ✗ | ✓ | ✗ |
| `pl_mx` | ✗ | ✗ | ✓ | ✗ |
| `pl_us` | ✗ | ✗ | ✓ | ✗ |
| `pl_holding` | ✗ | ✗ | ✓ | ✗ |
| `budget_ar` | ✗ | ✗ | ✓ | ✓ |
| `budget_mx` | ✗ | ✗ | ✓ | ✓ |
| `budget_us` | ✗ | ✗ | ✓ | ✓ |
| `tc_ipc` | ✗ | ✗ | ✓ | ✓ |
| `cons_map` | ✗ | ✗ | ✓ | ✓ |
| `admin_db` | ✗ | ✗ | ✗ | ✗ (solo superadmin) |
| `users` | ✗ | ✗ | ✗ | ✗ (solo superadmin) |

> Los permisos son editables desde `/merlin-eerr/admin` por usuarios `superadmin`.

### Superadmin

El email de superadmin está hardcodeado en `auth.py`:

```python
SUPERADMIN_EMAIL = "fdeniard@merlindataquality.com"
```

El superadmin no puede ser desactivado ni cambiarle el rol.

### Usuarios predefinidos

| Email | Rol inicial |
|-------|------------|
| `fdeniard@merlindataquality.com` | `superadmin` |
| `slmazares@merlindataquality.com` | `user` |
| `sframarin@merlindataquality.com` | `user` |
| `econcalves@merlindataquality.com` | `user` |
| `pdisanti@merlindataquality.com` | `user` |

---

## Validación de sesión en endpoints

Todos los endpoints (excepto login, OAuth y MFA) validan la sesión:

```python
# En cada endpoint:
sess = self._require_auth('user')    # Mínimo: cualquier usuario autenticado
sess = self._require_auth('admin')   # Mínimo: admin o superadmin
sess = self._require_auth('superadmin')  # Solo superadmin

# Si no hay sesión válida:
# → responde 401 {"error": "No autenticado"}
# → el frontend redirige a /login
```

### DEV_MODE

```python
DEV_MODE = True  # dashboard/server.py

# Con DEV_MODE, _session() y _require_auth() retornan:
_DEV_SESSION = {
    'id': 0,
    'email': 'dev@local',
    'name': 'Dev',
    'role': 'superadmin',
    'picture': None,
}
```

---

## Integridad de archivos

El módulo `security.py` mantiene checksums SHA-256 de los archivos de datos.

```python
# Registrar un archivo (solo una vez)
register_file(con, "datos/AR/01-2026-BP.pdf")
# Almacena: filepath, sha256_hash, file_size, registered_at

# Verificar todos los archivos registrados
result = verify_all(con)
# Compara hash actual vs hash registrado
# Retorna lista con verified_ok=True/False por archivo

# Hash de integridad de la base de datos
db_hash = compute_db_hash(con)
# SHA-256 de pl_monthly + pl_budget + exchange_rates + ipc_monthly
```

Accesible desde: `/api/security/files` (superadmin)

---

## Auditoría

Cada acción de escritura queda registrada en `audit_log`:

```sql
CREATE TABLE audit_log (
    ts          TEXT,            -- Timestamp UTC ISO 8601
    user_email  TEXT,            -- Quién realizó la acción
    user_role   TEXT,            -- Rol en ese momento
    action      TEXT,            -- "Cambio de rol", "Editar presupuesto", etc.
    table_name  TEXT,            -- Tabla afectada
    record_key  TEXT,            -- Identificador del registro
    field       TEXT,            -- Campo modificado
    old_val     TEXT,            -- Valor anterior
    new_val     TEXT,            -- Valor nuevo
    details     TEXT             -- JSON con contexto adicional
);
```

### Acciones auditadas

| Acción | Cuándo |
|--------|--------|
| Cambio de rol | Admin modifica rol de usuario |
| Activar/Desactivar usuario | Admin cambia is_active |
| Editar presupuesto | Admin guarda valores en presupuesto.html |
| Actualizar TC/IPC | Admin guarda tipos de cambio o IPC |
| Editar permisos | Superadmin cambia la matriz de permisos |
| Crear usuario | Superadmin agrega usuario |

Consultable desde: `/api/audit-log` (superadmin) con filtros por usuario, tabla y acción.

---

## Seguridad TLS

- El servidor usa `ssl.wrap_socket()` con el certificado en `datos/certs/cert.pem`
- Protocolo: TLS 1.2+ (Python ssl por defecto)
- El certificado autofirmado causa warning en browsers; aceptarlo manualmente

Para reemplazar con certificado real (si hay dominio propio):
```bash
# Generar CSR y obtener certificado firmado por CA
# Reemplazar datos/certs/cert.pem y datos/certs/key.pem
```

---

## Buenas prácticas

1. **DEV_MODE** debe ser `False` en cualquier entorno al que acceda más de una persona
2. **fernet.key** debe estar en backup separado del resto del código
3. Cambiar contraseñas de Google de todos los usuarios si hay sospecha de compromiso
4. Revisar `audit_log` periódicamente desde la pantalla de Admin
5. Desactivar usuarios que ya no trabajan en la empresa (no eliminar — conservar auditoría)
6. El certificado autofirmado expira: reemplazarlo antes del vencimiento para evitar interrupciones
