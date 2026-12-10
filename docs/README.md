# Merlin — Plataforma de Análisis Financiero

**Data Quality Consulting** — Dashboard financiero consolidado para Argentina, México y Estados Unidos.

---

## ¿Qué es Merlin?

Merlin es una aplicación web interna que centraliza el análisis financiero de las tres entidades del grupo:

| Entidad | País | Moneda | Datos |
|---------|------|--------|-------|
| Data Quality SA | Argentina | ARS / USD | PDFs mensuales (Balance de Prueba + Mayores) |
| Data Quality SAPI de CV | México | MXN / USD | PDFs mensuales (Balanza de Comprobación) |
| Data Quality USA LLC | Estados Unidos | USD | P&L anual PDF + ventas manuales |

El sistema permite visualizar el Estado de Resultados real vs. presupuesto, gestionar sueldos, consolidar P&L multi-entidad, analizar ingresos comerciales por cliente e industria, y consultar la información mediante inteligencia artificial.

---

## Documentación disponible

| Documento | Descripción |
|-----------|-------------|
| [Arquitectura](arquitectura.md) | Stack tecnológico, estructura del proyecto, flujo de datos |
| [Instalación y Setup](instalacion.md) | Paso a paso para levantar el sistema desde cero |
| [Autenticación y Seguridad](autenticacion-seguridad.md) | OAuth, MFA, roles, permisos, auditoría |
| [Base de Datos](base-de-datos.md) | Esquema completo SQLite (21 tablas + 2 vistas) |
| [API Endpoints](api-endpoints.md) | Todos los endpoints GET/POST documentados |
| [Configuración](configuracion.md) | Variables, TLS, AI, certificados, DEV_MODE |
| [Operaciones](operaciones.md) | Tareas del día a día: refresh, backup, carga de datos |
| **Módulos** | |
| [Estado de Resultados](modulos/eerr.md) | P&L mensual por país y consolidado. Upload de BP y Mayores vía UI |
| [Presupuesto](modulos/presupuesto.md) | Edición y seguimiento del presupuesto 2026 |
| [Salarios](modulos/salarios.md) | Nómina, áreas, organigrama |
| [Ventas EE.UU.](modulos/us-ventas.md) | ABM de ventas de licencias USA |
| [Ventas Merlin](modulos/ventas-merlin.md) | Analytics comercial multi-cliente y multi-año, industrias ABM, reporte PDF |
| [Ventas Devengadas](modulos/devengo.md) | Devengo de ingresos por período de servicio, parsing de facturas PDF |
| [LATAM Market Intelligence](modulos/latam-market.md) | Oportunidad de mercado, competidores y partners por país |
| [Investment Teaser / Valuation](modulos/teaser.md) | Teaser para inversores, valoración por múltiplos ARR/EBITDA |
| [Administración](modulos/admin.md) | Usuarios, permisos, auditoría, DB viewer |
| **Datos y Parsing** | |
| [Argentina](datos/argentina.md) | Parsing de PDFs BP y Mayores |
| [México](datos/mexico.md) | Parsing de Balanza de Comprobación |
| [Estados Unidos](datos/eeuu.md) | P&L anual y ventas manuales |
| [Presupuestos Excel](datos/presupuestos.md) | Estructura y parsing de los Excel de presupuesto |
| **CDL — Nuevo Proyecto** | |
| [Guía Template CDL](cdl-template-guide.md) | Cómo construir el sistema de CDL (distribuidora) basado en esta arquitectura |

---

## Acceso rápido

```
URL:      https://localhost:8765
Login:    Google OAuth (@merlindataquality.com)
MFA:      TOTP (Google Authenticator / Authy)
```

## Stack en una línea

```
Python 3.11+ · SQLite WAL (27 tablas) · Google OAuth 2.0 · TOTP MFA · Chart.js · jsPDF · HTML/JS vanilla
```

## Iniciar el servidor

```bash
python dashboard/server.py
```

O usar el archivo `INICIAR_DASHBOARD.bat`.
