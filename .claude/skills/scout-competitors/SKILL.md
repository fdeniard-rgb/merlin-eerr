---
name: scout-competitors
description: Mapea el landscape competitivo de Data Quality, KYC/AML y Segmentación para un país LATAM. Genera o actualiza competitor_intelligence.json con competidores locales y globales, análisis de posicionamiento y diferenciación de Merlin. Usar con /scout-competitors <country_code> (ej: /scout-competitors co).
---

# Scout Competitors — Merlin Data Quality LATAM

Adapted from Anthropic financial-services `competitive-analysis` skill.
Output target: `src/modules/market_intelligence/<country_code>/competitor_intelligence.json`

## Matriz de competidores a mapear

Para cada país, mapear competidores en estas 3 dimensiones del core de Merlin:

| Dimensión | Qué buscar |
|---|---|
| **Data Quality** | Normalización, Validación, Enriquecimiento, Deduplicación de datos |
| **KYC/AML Compliance** | Onboarding digital, Verificación de identidad, Screening de listas |
| **Segmentation/Prospecting** | Segmentación de bases, Prospecting B2B/B2C |

## Paso 1: Leer estado actual

```
src/modules/market_intelligence/<country_code>/competitor_intelligence.json
```

Identificar competidores ya listados. No eliminar ninguno — solo agregar o actualizar.

## Paso 2: Categorías de competidores a buscar

### Categoría A — Bureaus de crédito y datos locales
- Empresas con bases de datos crediticias propias del país
- Regulados localmente, fuentes oficiales (registros públicos, bancos centrales)
- Ejemplo regional: Equifax/Veraz (AR), Círculo de Crédito (MX), Serasa Experian (BR), DataCrédito (CO)

### Categoría B — Multinacionales de Data Quality
- Experian, Equifax, TransUnion, LexisNexis, Dun & Bradstreet
- Presencia local o regional con oferta de data management

### Categoría C — KYC/AML Compliance players
- Globales: Sumsub, Jumio, Onfido, ComplyAdvantage, Refinitiv World-Check
- Locales: soluciones de onboarding digital nativo del país

### Categoría D — Competidores directos en Data Quality puro
- Empresas cuyo core es exactamente normalización + deduplicación + enriquecimiento
- Ejemplo: Deyde (España/LATAM), Truemail, ZoomInfo (data B2B)

### Categoría E — Disruptores fintech/tech con capacidades internas
- Fintechs grandes que construyen DQ internamente
- Plataformas de CRM/CDP con módulos de calidad de datos

## Paso 3: Estructura de cada competidor

```json
{
  "id": "C-<PAÍS>-<número 3 dígitos>",
  "name": "<Nombre oficial>",
  "website_url": "<URL>",
  "parent_company": "<Empresa madre si aplica>",
  "origin": "Local | Global | Regional LATAM",
  "headquarters": "<Ciudad, País>",
  "core_services": ["<de la lista: Normalization, Validation, Enrichment, Deduplication, KYC, AML, Segmentation, Prospecting>"],
  "service_detail": {
    "data_quality": "<descripción de su oferta DQ>",
    "kyc_aml": "<descripción de su oferta KYC/AML si aplica>",
    "segmentation": "<descripción de su oferta de segmentación si aplica>"
  },
  "target_verticals": ["<verticales que sirve>"],
  "market_position": "<descripción de su posición en el mercado local>",
  "strengths": ["<fortaleza 1>", "<fortaleza 2>", "<fortaleza 3>"],
  "weaknesses": ["<debilidad 1>", "<debilidad 2>"],
  "key_executives": {
    "<role>": { "name": "<nombre o 'A confirmar vía LinkedIn'>", "linkedin": "<url>" }
  },
  "local_clients": ["<cliente 1>", "<cliente 2>"],
  "merlin_differentiation": "<En qué se diferencia Merlin de este competidor. Ser específico: tecnología, cobertura local, modelo SaaS vs proyecto, etc.>"
}
```

## Paso 4: Resumen del landscape

```json
"competitive_landscape_summary": {
  "direct_competitors": ["<nombres — mismo core que Merlin>"],
  "complementary_players": ["<nombres — fuentes de datos que Merlin puede consumir>"],
  "global_disruptors_entering": ["<nombres — entrando al mercado local>"],
  "merlin_white_spaces": [
    "<oportunidad 1 donde no hay competidor fuerte>",
    "<oportunidad 2>",
    "<oportunidad 3>"
  ],
  "threat_level": "BAJO|MEDIO|MEDIO-ALTO|ALTO",
  "threat_notes": "<análisis de principales amenazas competitivas>"
}
```

## Paso 5: Escribir el JSON

```json
{
  "meta": {
    "skill": "scout-competitors",
    "country": "<CÓDIGO>",
    "country_name": "<Nombre>",
    "generated_by": "latam-market-researcher",
    "owner": "Fernando Deniard",
    "generated_at": "<YYYY-MM-DD>",
    "focus_verticals": ["Bancos", "Fintech", "Seguros"],
    "matrix_dimensions": ["Data Quality", "KYC/AML", "Segmentation/Prospecting"]
  },
  "competitors": [ ... ],
  "competitive_landscape_summary": { ... }
}
```

## Guardrails

- Mínimo 4 competidores por país, máximo 10.
- Siempre incluir al menos 1 bureau local, 1 multinacional y 1 KYC player global.
- `merlin_differentiation` es OBLIGATORIO para cada competidor — es el mayor valor de este artefacto.
- Si no se puede verificar un ejecutivo, poner `"A confirmar vía LinkedIn"` con URL de búsqueda.
- Clasificar con honestidad: si un competidor es superior a Merlin en algún aspecto, decirlo claramente.
