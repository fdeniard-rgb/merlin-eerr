---
name: scout-partners
description: Identifica y califica socios tecnológicos ideales para Merlin en un país LATAM. Genera o actualiza partner_scouting.json con Big4, SIs, consultoras cloud y boutiques de Data Governance. Usar con /scout-partners <country_code> (ej: /scout-partners cl).
---

# Scout Partners — Merlin Data Quality LATAM

Output target: `src/modules/market_intelligence/<country_code>/partner_scouting.json`

## Perfil de Socio Ideal (IPP — Ideal Partner Profile)

Un partner válido para Merlin cumple TODOS estos criterios:
1. ✅ Tiene portfolio activo en al menos 2 verticales financieras de Merlin (Banca, Fintech, Seguros, Salud, Telecom, Retail)
2. ✅ Representa al menos una marca cloud/tech de primer nivel (AWS, Microsoft Azure, Google Cloud, Salesforce, Snowflake, SAP)
3. ✅ Tiene capacidad comercial local (equipo de ventas en el país, no solo remoto)
4. ✅ Tiene un programa formal de alianzas (ISV Program, Consulting Partner Program, o equivalente)

## Paso 1: Leer estado actual

```
src/modules/market_intelligence/<country_code>/partner_scouting.json
```

No eliminar partners existentes. Agregar nuevos o actualizar `alliance_tier`.

## Paso 2: Categorías de partners a buscar

### Categoría 1 — Big Four (siempre incluir si tienen oficina en el país)
- Deloitte, PwC, EY, KPMG
- Contacto target: Socio de Technology/Risk/Data o Director de Alianzas
- Ángulo de entrada: práctica de Data Governance, Risk Advisory o Financial Services Transformation

### Categoría 2 — Global System Integrators con presencia local
- Accenture, Cognizant, Capgemini, IBM Consulting, Infosys
- Contacto target: Managing Director de Data & AI o VP de Alianzas
- Ángulo de entrada: prácticas de modernización de datos para banca

### Categoría 3 — Unicornios/empresas tech de la región
- AR: Globant, Mercado Libre Tech, OLX, Despegar Tech
- MX: Wizeline, Clip, Kavak Tech
- BR: CI&T, Stefanini, TOTVS
- CO: Pragma, MVM Software, Yuxi Global
- CL: Linets, Everis (NTT Data)
- Ángulo de entrada: modelo ISV, integración en proyectos de transformación fintech/banca

### Categoría 4 — Boutiques especializadas en Data/BI/Governance
- Empresas locales de 50-500 personas especializadas en Data Analytics, BI, o MDM
- Que representen Snowflake, Databricks, Tableau, Power BI
- Son el canal más ágil para primeras ventas

### Categoría 5 — Partners cloud nativos (AWS, Microsoft, Google, Salesforce)
- Consulting partners certificados de AWS, Microsoft Gold, Salesforce ISV
- Con portfolio probado en sector financiero local

## Paso 3: Estructura de cada partner

```json
{
  "id": "P-<PAÍS>-<número 3 dígitos>",
  "partner_name": "<Nombre oficial>",
  "website_url": "<URL>",
  "type": "<Big4 | Global SI | Tech Unicorn | BI Boutique | Cloud Partner>",
  "headquarters": "<Ciudad, País>",
  "represented_brands": ["<marca 1>", "<marca 2>"],
  "target_segments_served": ["<vertical 1>", "<vertical 2>"],
  "partnership_value_proposition": "<Por qué este partner es valioso para Merlin. Incluir: su relación con verticales fintech/banca, proyectos activos, ángulo de co-sell>",
  "alliance_tier": "TIER 1 - Prioritario | TIER 2 - Desarrollo | TIER 3 - Prospecto",
  "key_alliance_contact": {
    "role": "<Título del contacto objetivo>",
    "linkedin_search": "<URL de búsqueda en LinkedIn>",
    "note": "<Contexto para encontrar el contacto correcto>"
  },
  "qualification": {
    "represents_cloud_brands": true,
    "has_financial_vertical_portfolio": true,
    "local_headcount_estimate": "<rango estimado>",
    "engagement_model": "Co-sell | Referral | ISV Partner | Reseller | Implementation Partner"
  },
  "sources": ["<fuente 1>", "<fuente 2>"]
}
```

## Paso 4: Estrategia de partnerships

```json
"partner_strategy_summary": {
  "tier_1_immediate_targets": ["<partner 1>", "<partner 2>"],
  "tier_2_development": ["<partner 3>"],
  "tier_3_prospects": ["<partner 4>"],
  "recommended_first_contact_sequence": [
    "1. <partner> - <razón por la que es primer contacto>",
    "2. <partner> - <razón>",
    "3. <partner> - <razón>"
  ],
  "go_to_market_model": "Co-sell: Merlin provee licencia SaaS + soporte técnico. Partner implementa y gestiona la relación con el cliente final. Split sugerido: 70% Merlin / 30% Partner en ingresos de licencia.",
  "local_market_notes": "<Contexto específico del país que afecta la estrategia de alianzas>"
}
```

## Paso 5: Escribir el JSON

```json
{
  "meta": {
    "skill": "scout-partners",
    "country": "<CÓDIGO>",
    "country_name": "<Nombre>",
    "generated_by": "latam-market-researcher",
    "owner": "Fernando Deniard",
    "generated_at": "<YYYY-MM-DD>",
    "focus_verticals": ["Bancos", "Fintech", "Seguros"],
    "ideal_partner_profile": "Consultoras tech y BI con portfolio activo en verticales financieras que representen Snowflake, AWS, Salesforce o Microsoft y tengan capacidad de co-venta"
  },
  "partners": [ ... ],
  "partner_strategy_summary": { ... }
}
```

## Guardrails

- Mínimo 5 partners por país, máximo 10.
- Siempre incluir al menos 1 Big4 y 1 tech regional (unicornio o SI local).
- `alliance_tier` es obligatorio — priorizar basado en velocidad de ciclo de venta y fit vertical.
- El `linkedin_search` debe ser una URL funcional de búsqueda de LinkedIn, no un perfil inventado.
- `partnership_value_proposition` debe ser específica al contexto del país, no genérica.
