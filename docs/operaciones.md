# Operaciones del día a día

---

## Cargar datos de un nuevo mes

### Paso a paso para cada cierre mensual:

#### 1. Argentina — nuevos PDFs

Copiar los archivos del mes en `datos/AR/`:
```
datos/AR/05-2026-BP.pdf
datos/AR/05-2026-Mayores.pdf
```

Formato de nombre: `MM-YYYY-BP.pdf` y `MM-YYYY-Mayores.pdf`

#### 2. México — nueva balanza

Copiar en `datos/MX/`:
```
datos/MX/DQMX-05-2026.pdf
```

#### 3. Sueldos Argentina

Abrir `datos/AR/Detalle Sueldos.xlsx` y agregar una hoja nueva con el formato:
```
Nombre de hoja: "Mayo 2026"
```

La estructura de filas debe ser idéntica a los meses anteriores (ver [Datos Argentina](datos/argentina.md)).

#### 4. Actualizar tipos de cambio

En `dashboard/server.py`, actualizar los arrays con el TC real del mes:

```python
# TC BNA (ARS/USD) — índice 4 = Mayo
RATES_2026 = [1060.0, 1070.5, 1081.0, 1091.5, 1102.0, ...]
#                                                 ^^^^^  ← agregar aquí

# TC Banxico (MXN/USD) — índice 4 = Mayo
RATES_MXN_USD_2026 = [20.45, 20.56, 20.75, 17.47, 21.00, ...]
#                                                   ^^^^^  ← actualizar
```

> Los TC se actualizan como los valores de cierre del mes (último día hábil).
> - BNA Argentina: https://www.bna.com.ar
> - Banxico México (FIX): https://www.banxico.org.mx/tipcamb

#### 5. Ventas USA

Para Data Quality USA LLC, cargar las facturas del mes en `/merlin-eerr/us-ventas`:
- Clic en **"+ Nueva venta"**
- Completar: mes, cliente, descripción, monto USD, Invoice #
- O cargar directamente desde PDFs de facturas (ver [Datos USA](datos/eeuu.md))

#### 6. Ejecutar refresh

Desde el browser:
```
https://localhost:8765/api/refresh
```

O desde el botón de refresh en la UI (ícono ↺ en el header de `index.html`).

El refresh:
1. Reparsea todos los PDFs y Excel de AR y MX
2. Recalcula conversiones de monedas
3. Regenera `data.json`
4. Sincroniza la base de datos (`pl_monthly`, `exchange_rates`, `ipc_monthly`, `pl_budget`)

---

## Actualizar IPC mensual

```
dashboard/server.py
```

```python
# Índice 4 = Mayo (base 0)
IPC_2026 = [2.2, 2.4, 3.3, 2.8, 2.7, ...]  # ← agregar valor real
```

Fuente: INDEC https://www.indec.gob.ar (publicación el día 15 del mes siguiente).

---

## Reiniciar el servidor

```bash
# Windows
Ctrl+C en la ventana del servidor, luego:
python dashboard/server.py

# O doble click en:
INICIAR_DASHBOARD.bat
```

El servidor siempre debe estar corriendo para que el dashboard esté accesible.

---

## Recargar datos sin reiniciar el servidor

```
GET https://localhost:8765/api/refresh
```

Este endpoint:
- Lee todos los archivos de `datos/AR/`, `datos/MX/`, `datos/EEUU/`
- Regenera `data.json` en memoria y disco
- Inserta/actualiza registros en SQLite

Tiempo estimado: 5-30 segundos dependiendo de la cantidad de PDFs.

---

## Recargar solo sueldos

```bash
python load_db.py --salaries
```

Útil cuando se actualiza `Detalle Sueldos.xlsx` sin querer recargar todo lo demás.

---

## Agregar un nuevo usuario

1. Editar `dashboard/auth.py` → agregar email a `ALLOWED_USERS`
2. Reiniciar el servidor (para que tome el cambio)
3. Ir a `/merlin-eerr/admin` → **"Agregar usuario"**
4. Completar email, nombre y rol
5. El usuario podrá hacer login con su cuenta Google la próxima vez

---

## Cambiar el rol de un usuario

Desde `/merlin-eerr/admin` → tabla de usuarios → columna "Rol" → clic en el rol actual → seleccionar nuevo rol.

Requiere rol `superadmin`.

---

## Desactivar un usuario

Desde `/merlin-eerr/admin` → tabla de usuarios → toggle de activo/inactivo.

El usuario no podrá hacer login pero sus datos históricos (auditoría, cambios) se conservan.

---

## Resetear MFA de un usuario

Si un usuario pierde acceso a su autenticador:

```bash
python -c "
import sys; sys.path.insert(0,'dashboard')
import db
con = db.connect()
con.execute('UPDATE users SET mfa_enabled=0, mfa_secret=NULL WHERE email=?',
            ('usuario@merlindataquality.com',))
con.commit()
print('MFA reseteado')
"
```

La próxima vez que haga login, se le pedirá configurar un nuevo autenticador.

---

## Hacer backup manual

```bash
# Copia la DB y la clave Fernet
copy datos\merlin.db        C:\Backups\merlin_%date:~-4,4%%date:~-7,2%%date:~-10,2%.db
copy datos\fernet.key       C:\Backups\fernet_%date:~-4,4%%date:~-7,2%%date:~-10,2%.key
```

---

## Verificar integridad de archivos

Desde el browser (requiere superadmin):
```
https://localhost:8765/api/security/files
```

Retorna la lista de archivos registrados con su estado de verificación. Los archivos con `verified_ok: false` tuvieron su contenido modificado desde que fueron registrados.

---

## Consultar auditoría

Desde `/merlin-eerr/admin` → pestaña **"Auditoría"**, o via API:

```
GET https://localhost:8765/api/audit-log?limit=100&user=fdeniard
```

---

## Ver datos de la BD directamente

Desde `/merlin-eerr/admin` → pestaña **"Base de Datos"**:
- Seleccionar tabla
- Ver/buscar/paginar registros
- Insertar, editar o eliminar filas individuales

---

## Actualizar presupuesto 2026

1. Ir a `/merlin-eerr/presupuesto`
2. Seleccionar país (AR, MX, US) y sección
3. Editar celdas directamente (tabla interactiva)
4. Los cambios se guardan automáticamente al perder foco
5. También se puede editar el Excel `PPTO-2026-AR.xlsx` y ejecutar `/api/refresh`

---

## Diagnóstico de errores comunes

### El dashboard muestra datos vacíos

1. Verificar que el servidor está corriendo (abrir `https://localhost:8765/api/me`)
2. Ejecutar `/api/refresh` para regenerar `data.json`
3. Verificar en la consola del servidor si hay errores de parsing de PDF

### Un PDF no se parsea correctamente

Los PDFs de contabilidad deben tener texto seleccionable (no imágenes escaneadas). Verificar:
1. Abrir el PDF en Acrobat/Chrome y comprobar que el texto puede copiarse
2. Si el PDF es imagen escaneada, convertirlo a texto con OCR antes

### Tipo de cambio incorrecto

1. Actualizar `RATES_2026` en `server.py`
2. Reiniciar el servidor o llamar `/api/refresh`
3. Verificar que el índice del array corresponde al mes correcto (0=Enero, 11=Diciembre)

### Error "Database is locked"

SQLite WAL debería evitar esto. Si ocurre:
1. Verificar que no hay dos instancias del servidor corriendo
2. Buscar procesos Python en el administrador de tareas y terminarlos
3. Reiniciar el servidor

### Un usuario no puede hacer login

1. Verificar que su email está en `ALLOWED_USERS` en `auth.py`
2. Verificar que `is_active=1` en la tabla `users`
3. Si perdió el MFA: resetear según instrucciones arriba
4. Verificar que la cuenta de Google sea `@merlindataquality.com`
