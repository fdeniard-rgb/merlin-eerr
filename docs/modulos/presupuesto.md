# Módulo: Presupuesto

**Ruta**: `/merlin-eerr/presupuesto`  
**Archivo**: `dashboard/presupuesto.html` (~2409 líneas)

---

## Descripción

Permite visualizar y editar el presupuesto 2026 por país y cuenta, compararlo con los datos reales, y gestionar los tipos de cambio e IPC proyectados.

---

## Funcionalidades

### Tabla de presupuesto (editable)
- Filas = cuentas contables
- Columnas = 12 meses
- Celdas editables inline: clic → edita → pierde foco → guarda automáticamente
- Guardar envía `POST /api/budget/batch`
- Color coding: verde (ingresos), rojo (gastos)
- Totales calculados dinámicamente en el footer

### Comparación Real vs. Presupuesto
- Vista dual: tab "Presupuesto" y tab "Real vs Ppto"
- En "Real vs Ppto": columna Presupuesto | columna Real | columna Variación %

### Gráficos
- Donut de distribución por área (Implementación, I&D, Admin, etc.)
- Línea de evolución mensual: real vs. presupuesto
- Actualización en tiempo real al editar celdas

### Tipos de cambio
- Sección "Indicadores Macro" con tabla editable de TC ARS/USD y MXN/USD por mes
- Guardar: `POST /api/rates/save`

### IPC Argentina
- Tabla editable de variación mensual % de IPC
- Guardar: `POST /api/rates/save` con `type: "ipc"`

### Exportar a CSV
- Botón en la barra superior → descarga CSV con datos del presupuesto activo

---

## Fuente de datos

```javascript
// Presupuesto y real
const data = await fetch('/api/budget_data?country=AR&budget_year=2026&real_year=2025')

// Solo presupuesto guardado en BD
const budget = await fetch('/api/budget?country=AR&year=2026')
```

---

## Jerarquía de fuentes del presupuesto

El presupuesto se puede definir desde dos fuentes. La BD tiene prioridad:

```
1. BD (pl_budget) ← Tiene prioridad
         ↑
         │ editado desde presupuesto.html
         │
2. Excel (PPTO-2026-AR.xlsx) ← Fallback si no hay datos en BD
         ↑
         │ parseado en build_data() / /api/refresh
```

Si se edita un valor en la UI, queda guardado en BD y ya no se sobreescribe con el Excel al hacer refresh.

---

## Estructura del Excel de presupuesto

Ver [Presupuestos Excel](../datos/presupuestos.md) para la descripción detallada de la estructura.

---

## Permisos

| Acción | Mínimo requerido |
|--------|-----------------|
| Ver presupuesto | `budget_ar.view` / `budget_mx.view` / `budget_us.view` o `superadmin` |
| Editar presupuesto | `budget_ar.edit` / `budget_mx.edit` / `budget_us.edit` o `superadmin` |
| Editar TC/IPC | `tc_ipc.edit` o `superadmin` |
| Ver indicadores macro | `tc_ipc.view` o `superadmin` |

---

## Lógica de guardado

```javascript
// presupuesto.html — Al editar una celda
async function saveCell(country, account_code, year, month, value) {
  await fetch('/api/budget/batch', {
    method: 'POST',
    body: JSON.stringify({
      items: [{ country, code: account_code, year, month, value }]
    })
  })
}
```

El servidor:
1. Valida que el usuario tenga `budget_*.edit`
2. Hace upsert en `pl_budget`
3. Registra en `audit_log`
4. Retorna `{"ok": true, "saved": 1}`
