# Módulo: Salarios y Honorarios

**Ruta**: `/merlin-eerr/salarios`  
**Archivo**: `dashboard/salary.html`

---

## Descripción

Panel de análisis de la masa salarial de Argentina. Muestra el detalle de remuneraciones por área y por empleado, con histórico mensual y gestión de complementos (honorarios a proveedores).

---

## Funcionalidades

### KPIs del período
- Total masa salarial (ARS)
- Headcount
- Promedio por empleado
- Tipo de cambio del período

### Tabla por área (by_area)
- Área | Headcount | Bruto | No Rem | SAC | Complemento | Total
- Fila de totales al pie
- Gráfico donut de distribución por área

### Tabla de empleados
- Listado completo con columnas: Nombre | Área | Bruto | No Rem | SAC | Vacaciones | Complemento | Total
- Filtro por área (pills clickeables)
- Buscador de empleados
- Exportar a CSV

### Histórico
- Gráfico de barras apiladas: evolución de masa salarial mensual por área
- Datos desde `/api/salaries/history`

### Organigrama
- Tab "Organigrama" dentro del módulo
- Muestra estructura jerárquica: CEO → Divisiones → Áreas → Empleados
- Datos desde `/api/org?country=AR`

### Gestión de áreas (admin)
- ABM de áreas: crear, renombrar, cambiar color, definir jerarquía
- Endpoints: `/api/areas/save`, `/api/areas/delete`

### Gestión de empleados (admin)
- Cambiar área de un empleado (con efecto desde mes específico)
- Activar/desactivar empleado
- Asignar proveedor de complemento

### Complementos / Honorarios
- Algunos empleados reciben parte de su remuneración como honorario a proveedor
- La columna "Complemento" los suma al total
- Se pueden sincronizar automáticamente desde las transacciones de mayores
- O asignar manualmente por período

---

## Selector de período

```
Año: 2025 | 2026
Mes desde: Enero ... mes actual
Mes hasta: mes actual ... Diciembre
```

Con rango de meses seleccionado, los valores se acumulan en el período.

---

## Fuente de datos

```javascript
// Datos mensuales agregados
fetch('/api/salaries/monthly?year=2026&month_from=1&month_to=4')

// Períodos disponibles
fetch('/api/salaries/periods')

// Histórico por mes
fetch('/api/salaries/history')
```

---

## Estructura de datos del parser

Ver [Datos Argentina](../datos/argentina.md) para el detalle del Excel `Detalle Sueldos.xlsx`.

---

## Complementos — Flujo

Un complemento es un pago adicional que el empleado recibe como factura de proveedor (honorarios):

```
1. El empleado tiene un proveedor asociado en salary_employees.proveedor_complemento
2. Las transacciones del Libro Mayor contienen asientos de ese proveedor
3. POST /api/salaries/synccomplementos → busca en transactions por keyword del proveedor
4. Si encuentra match, asigna salary_details.amount_complemento automáticamente
5. O se puede asignar manualmente: POST /api/salaries/setcomplemento
```

---

## Áreas predeterminadas

| Código | Nombre | Color |
|--------|--------|-------|
| ADM | Administración | #1d4ed8 (azul) |
| COM | Comercial | #059669 (verde) |
| DES | Desarrollo | #7c3aed (violeta) |
| SOP | Soporte | #d97706 (naranja) |
| DIR | Dirección | #dc2626 (rojo) |

---

## Permisos

| Acción | Mínimo requerido |
|--------|-----------------|
| Ver salarios | `user` |
| Recargar desde Excel | `superadmin` |
| Editar áreas y empleados | `admin` |
| Gestionar complementos | `admin` |

---

## Recarga de datos

```
POST /api/salaries/load
```

Lee `datos/AR/Detalle Sueldos.xlsx`, procesa todos los sheets y reinserta en `salary_details`.

O desde línea de comandos:
```bash
python load_db.py --salaries
```
