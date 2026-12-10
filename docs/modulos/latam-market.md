# Módulo: LATAM Market Intelligence

**Ruta**: `/merlin-eerr/latam-market`  
**Archivo**: `dashboard/latam_market.html`  
**Actualizado**: 2026-11-19

---

## Descripción

Dashboard de inteligencia de mercado para la expansión LATAM de Merlin Data Quality. Consolida datos de los 9 agentes autónomos regionales que alimentan las tablas `market_intelligence`, `competitor_intelligence` y `partner_scouting` de la base de datos.

---

## Cobertura geográfica

| País | Código | Foco vertical |
|------|--------|---------------|
| Argentina | `ar` | Banca, Fintech, Seguros, Logística |
| México | `mx` | Retail, Telecomunicaciones, Fintech, Salud |
| Brasil | `br` | Neobanks, Retail E-commerce, Insurtech |
| Colombia | `co` | Financiero, Telecomunicaciones, Salud (EPS) |
| Chile | `cl` | Retail, Insurtech, Banca, Isapres |
| Perú | `pe` | Banca Comercial, Microfinanzas, Retail |
| Ecuador | `ec` | Cooperativas, Retail, Logística |
| Paraguay | `py` | Telecomunicaciones, Banca Retail, Logística |
| Uruguay | `uy` | Tech Hubs, Fintechs de Exportación, Seguros |

---

## Tablas en BD

### `market_intelligence`

```sql
CREATE TABLE market_intelligence (
    id                           INTEGER PRIMARY KEY AUTOINCREMENT,
    country                      TEXT NOT NULL,              -- 'Argentina', 'México', etc.
    current_population           INTEGER,
    industry_vertical            TEXT,                       -- 'Banks', 'Fintech', 'Insurance', ...
    company_count_in_vertical    INTEGER,
    estimated_data_density_score TEXT,                       -- 'LOW','MEDIUM','HIGH','CRITICAL'
    market_cagr_next_5_years     REAL,                       -- % anual (ej. 12.5)
    data_sources_json            TEXT,                       -- JSON con fuentes
    updated_at                   TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```

### `competitor_intelligence`

```sql
CREATE TABLE competitor_intelligence (
    id                       INTEGER PRIMARY KEY AUTOINCREMENT,
    country                  TEXT NOT NULL,
    competitor_name          TEXT NOT NULL,
    website_url              TEXT,
    core_services            TEXT,  -- CSV: 'Normalization,Validation,KYC'
    key_executives_json      TEXT,  -- JSON [{name, title, linkedin}]
    local_clients_and_cases_json TEXT,  -- JSON [{client, case_summary}]
    updated_at               TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```

### `partner_scouting`

```sql
CREATE TABLE partner_scouting (
    id                           INTEGER PRIMARY KEY AUTOINCREMENT,
    country                      TEXT NOT NULL,
    partner_name                 TEXT NOT NULL,
    website_url                  TEXT,
    represented_brands           TEXT,       -- CSV: 'Snowflake, AWS, Microsoft'
    target_segments_served       TEXT,
    key_alliance_contact_json    TEXT,       -- JSON {name, title, linkedin}
    partnership_value_proposition TEXT,
    updated_at                   TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);
```

---

## Endpoints

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| GET | `/merlin-eerr/latam-market` | User | Sirve `latam_market.html` |
| GET | `/api/latam/market` | User | Datos de `market_intelligence`. Query: `?country=ar` |
| GET | `/api/latam/competitors` | User | Datos de `competitor_intelligence`. Query: `?country=ar` |
| GET | `/api/latam/partners` | User | Datos de `partner_scouting`. Query: `?country=ar` |
| POST | `/api/latam/market/save` | Admin | Crea/actualiza entrada de oportunidad de mercado |
| POST | `/api/latam/competitors/save` | Admin | Crea/actualiza entrada de competidor |
| POST | `/api/latam/partners/save` | Admin | Crea/actualiza entrada de socio |

---

## Skills asociadas (Claude Code)

Los datos se pueden poblar con los skills instalados en `.claude/skills/`:

```bash
# Analizar oportunidad de mercado
/analyze-market-opportunity mx

# Mapear competidores
/scout-competitors co

# Identificar partners
/scout-partners cl

# Pantalla KYC de una entidad
/kyc-screen "Nubank" br
```

Los skills generan JSON estructurado compatible con el schema de las 3 tablas y lo upsertean en la BD.

---

## Visualizaciones

- Mapa LATAM con calor por `estimated_data_density_score`
- Tabla de competidores por país con servicios core
- Tabla de partners con marcas representadas
- TAM estimado por país y vertical
- CAGR proyectado a 5 años por mercado
