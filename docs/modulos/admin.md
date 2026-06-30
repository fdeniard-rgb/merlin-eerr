# Módulo: Administración

**Ruta**: `/merlin-eerr/admin`  
**Archivo**: `dashboard/users.html`  
**Acceso**: `admin` o `superadmin`

---

## Descripción

Panel de administración del sistema. Permite gestionar usuarios y sus roles, configurar la matriz de permisos, revisar el log de auditoría, y acceder al visor de base de datos.

---

## Secciones

### 1. Usuarios

Tabla con todos los usuarios del sistema:

| Columna | Descripción |
|---------|-------------|
| Nombre / Email | Identificación |
| Foto | Foto de perfil de Google |
| Rol | user / admin / superadmin |
| Estado | Activo / Inactivo (toggle) |
| Último login | Fecha y hora |
| Acciones | Editar nombre, cambiar rol, activar/desactivar |

#### Agregar usuario
- Botón "+ Agregar usuario" (solo superadmin)
- Campos: Email, Nombre, Rol
- El email debe estar en `ALLOWED_USERS` en `auth.py` para poder hacer login

#### Restricciones
- El superadmin (`fdeniard@merlindataquality.com`) no puede ser desactivado ni cambiarle el rol
- Los cambios de rol y estado quedan registrados en `audit_log`

---

### 2. Permisos

Matriz editable de permisos por rol:

| Recurso | admin — Ver | admin — Editar |
|---------|-------------|---------------|
| P&L Argentina | ✓/✗ | ✓/✗ |
| P&L México | ✓/✗ | ✓/✗ |
| P&L EE.UU. | ✓/✗ | ✓/✗ |
| P&L Holding | ✓/✗ | ✓/✗ |
| Presupuesto AR | ✓/✗ | ✓/✗ |
| Presupuesto MX | ✓/✗ | ✓/✗ |
| Presupuesto US | ✓/✗ | ✓/✗ |
| TC/IPC | ✓/✗ | ✓/✗ |
| Consolidación | ✓/✗ | ✓/✗ |

> Los permisos del rol `user` también son configurables, pero por defecto todos están desactivados.  
> El rol `superadmin` siempre tiene acceso total, ignorando esta matriz.

Guardar: `POST /api/permissions/save`

---

### 3. Auditoría

Log completo de todas las acciones de escritura en el sistema:

- **Filtros**: por usuario, tabla afectada, tipo de acción
- **Columnas**: Timestamp | Usuario | Rol | Acción | Tabla | Campo | Valor anterior | Valor nuevo
- Paginación con carga incremental

---

### 4. Base de Datos (visor)

Acceso directo a las tablas SQLite:

- Selector de tabla
- Buscador dentro de la tabla
- Tabla paginada (50 filas por página)
- Botones: Insertar fila, Editar fila, Eliminar fila
- Vista de esquema (columnas, tipos, constraints)

Tablas disponibles en este visor (subconjunto de `ADMIN_ALL`): excludye `users` y `sessions` por seguridad, muestra datos operativos como `pl_monthly`, `pl_budget`, `exchange_rates`, `us_license_sales`, etc.

---

### 5. Seguridad

- Listado de archivos registrados con su checksum SHA-256
- Estado de verificación: ✓ Íntegro / ✗ Modificado
- Hash de integridad de la base de datos
- Botón "Verificar ahora" → `POST /api/security/verify`

---

## API de administración

### Usuarios
```
GET  /api/users                          → lista usuarios
POST /api/users/add      {email,name,role}
POST /api/users/update   {id,email,name}
POST /api/users/role     {id,role}
POST /api/users/toggle   {id,active}
```

### Permisos
```
GET  /api/permissions
POST /api/permissions/save  {admin:{pl_ar:{view,edit}, ...}}
```

### Auditoría
```
GET  /api/audit-log?limit=200&offset=0&user=&table=&action=
```

### BD
```
GET  /api/admin/tables
GET  /api/admin/schema?table=X
GET  /api/admin/data?table=X&page=0&limit=50&q=
POST /api/admin/insert  {table, data:{}}
POST /api/admin/update  {table, pk_col, pk_val, data:{}}
POST /api/admin/delete  {table, pk_col, pk_val}
```
