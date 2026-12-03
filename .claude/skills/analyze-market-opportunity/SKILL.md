---
name: analyze-market-opportunity
description: Analiza y actualiza la oportunidad de mercado de Data Quality para un país LATAM. Genera o enriquece market_opportunity.json con demografía, volumen por vertical (Banca, Fintech, Seguros, Salud, Retail, Telecom, Logística), TAM/SAM/SOM y contexto regulatorio. Usar con /analyze-market-opportunity <country_code> (ej: /analyze-market-opportunity mx).
---

# Analyze Market Opportunity — Merlin Data Quality LATAM

Adapted from Anthropic financial-services `sector-overview` skill.
Output target: `src/modules/market_intelligence/<country_code>/market_opportunity.json`

## Paso 1: Leer estado actual

Leé el archivo existente:
```
src/modules/market_intelligence/<country_code>/market_opportunity.json
```
Si existe, identificá qué campos están desactualizados o vacíos. Si no existe, crealo desde cero.

## Paso 2: Demografía y penetración digital

Completá o actualizá los siguientes campos:

```json
"demographics": {
  "total_population": <número>,
  "population_source": "<fuente oficial + año>",
  "economic_active_population": <número>,
  "banked_population_pct": <porcentaje>,
  "digital_payment_accounts": <número>,
  "internet_penetration_pct": <porcentaje>,
  "smartphone_penetration_pct": <porcentaje>,
  "notes": "<observación clave sobre el mercado>"
}
```

Fuentes prioritarias por país:
- AR: INDEC, BCRA
- MX: INEGI, CNBV, Banxico
- BR: IBGE, Banco Central do Brasil
- CO: DANE, Superfinanciera (SFC)
- CL: INE Chile, CMF
- PE: INEI, SBS
- EC: INEC, Superintendencia de Bancos
- PY: INE Paraguay, BCP
- UY: INE Uruguay, BCU, AGESIC

## Paso 3: Volumen de targets por vertical

Para cada vertical relevante, completá:

```json
"volume_targets": {
  "<vertical>": {
    "entity_count": <número>,
    "regulator": "<nombre del regulador>",
    "data_density_score": "LOW|MEDIUM|HIGH|CRITICAL",
    "key_pain_points": ["<pain 1>", "<pain 2>", "<pain 3>"],
    "sources": ["<url o descripción de fuente>"]
  }
}
```

Verticales a cubrir: banking, fintech, seguros_insurtech, salud, retail, telecom, logistica.

**Criterio data_density_score:**
- CRITICAL: >500 empresas o sector con alta regulación de datos (bancos, fintech licenciadas)
- HIGH: 100-500 empresas o alta presión de compliance
- MEDIUM: 30-100 empresas
- LOW: <30 empresas o sector emergente

## Paso 4: TAM/SAM/SOM

Metodología estándar Merlin:

```json
"tam_estimation": {
  "methodology": "company count × promedio deal size ARR + CAGR proyectado Data Quality Management",
  "total_addressable_companies": <suma de entity_count de todos los verticales>,
  "average_deal_size_usd": {
    "enterprise_bank": 120000,
    "mid_fintech": 48000,
    "insurance_company": 60000,
    "retail_enterprise": 72000,
    "telecom": 90000
  },
  "tam_usd_full_penetration": <cálculo>,
  "sam_usd_30pct_reachable": <tam × 0.30>,
  "som_usd_year1_target_5pct": <sam × 0.05>,
  "data_quality_market_global_cagr_pct": 17.93,
  "latam_cloud_cagr_pct": 16.4,
  "projected_tam_2031_usd": <tam × (1.1793^5)>,
  "sources": [
    "Mordor Intelligence: Data Quality Tools Market 2025-2030",
    "Technavio: Latin America Cloud Computing Market 2026-2030"
  ]
}
```

## Paso 5: Contexto regulatorio

Documentá los reguladores y leyes relevantes para Data Quality y KYC/AML en el país.

## Paso 6: Escribir el JSON actualizado

El JSON final debe tener siempre:
```json
{
  "meta": {
    "skill": "analyze-market-opportunity",
    "country": "<CÓDIGO 2 LETRAS>",
    "country_name": "<Nombre completo>",
    "generated_by": "latam-market-researcher",
    "owner": "Fernando Deniard",
    "generated_at": "<YYYY-MM-DD>",
    "focus_verticals": ["<lista de verticales cubiertos>"]
  },
  "demographics": { ... },
  "volume_targets": { ... },
  "tam_estimation": { ... },
  "regulatory_context": { ... }
}
```

## Guardrails

- Si un número no puede verificarse con fuente oficial, marcarlo `"[PENDIENTE VERIFICACIÓN]"`.
- Nunca eliminar datos existentes — solo enriquecé o corregí.
- TAM siempre en USD. Incluir tipo de cambio y fecha si aplica.
- Agregar la fuente a cada dato numérico clave.
