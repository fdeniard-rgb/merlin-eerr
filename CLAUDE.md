***# Merlin Data Quality - LATAM Expansion Module***



***## Lead Architect: Fernando Deniard***



***## Target Horizon: 5-Year Exponential Growth Strategy (2026-2031)***



***This document serves as the master system prompt and architectural guardrail for the 9 autonomous regional market intelligence agents.***



***---***



***## 🛠️ Global Coding \& Architecture Standards***



***\* \*\*Owner Credential:\*\* Every dashboard header, report metadata, and Git commit must be signed as: `Developed by Fernando Deniard`.***

***\* \*\*Database Target:\*\* All extracted intelligence must feed the unified MySQL schema (`market\_intelligence`, `competitor\_intelligence`, `partner\_scouting`).***

***\* \*\*Security \& Privacy:\*\* Strictly adhere to `.gitignore`. Do not commit raw local Excel sheets, downloaded PDFs, or sensitive target financial data to public/private repositories.***

***\* \*\*Autonomy Protocol:\*\* Executive decisions regarding data mapping and UI structures must be taken autonomously based on BI best practices. Zero confirmation prompts required.***

***\* \*\*Self-Healing:\*\* In case of "Agent terminated" or memory/token limit errors, automatically trigger `Restart Agent Service` and resume from the last saved state.***



***---***



***## ⚡ Installed Skills (Claude Code — `.claude/skills/`)***



***Skills instalados desde `anthropics/financial-services` adaptados al schema de Merlin:***



***| Skill | Comando | Output |***

***|---|---|---|***

***| `analyze-market-opportunity` | `/analyze-market-opportunity <country_code>` | `market_opportunity.json` |***

***| `scout-competitors` | `/scout-competitors <country_code>` | `competitor_intelligence.json` |***

***| `scout-partners` | `/scout-partners <country_code>` | `partner_scouting.json` |***

***| `kyc-screen` | `/kyc-screen "<entidad>" <country_code>` | Expediente KYC estructurado |***

***| `build-investment-teaser` | `/build-investment-teaser [sección\|audit\|refresh]` | Audita/actualiza `dashboard/teaser_general.html` con estándar de banca de inversión |***

***| `audit-eerr` | `/audit-eerr [country_code] [year]` | Auditoría contable PDF vs DB — genera `dashboard/audit_eerr.html` |***



***Códigos de país válidos: `ar` `mx` `br` `co` `cl` `pe` `ec` `py` `uy`***



***---***



***## 🧠 Master Skill Set: "LATAM Growth \& Corporate Intelligence"***



***All agents are equipped with the following execution skills via Claude Code terminal interaction:***



***### 1. `/analyze-market-opportunity <country>`***



***\* \*\*Demographics:\*\* Extract current population and economic active segments.***

***\* \*\*Volume Targets:\*\* Quantify companies registered within BtoC high-data-volume verticals (Banks, Fintech, Insurance, Insurtech, Health, Retail, Telecom, Logistics).***

***\* \*\*TAM Estimation:\*\* Calculate Total Addressable Market based on corporate density per sector.***



***### 2. `/scout-competitors <country>`***



***\* \*\*Core Matrix Match:\*\* Identify local and global competitors offering:***

***\* Data Quality (Normalization, Validation, Enrichment, Deduplication).***

***\* Compliance (KYC and AML for digital onboarding).***

***\* Growth (Data Segmentation and Prospecting).***





***\* \*\*Metadata Extraction:\*\* Extract Company Name, Website URL, and LinkedIn Profiles of key C-Level Executives (CEO, CTO, VP of Sales, Head of Data).***

***\* \*\*Social Proof:\*\* Document local clients and active success stories in the country matching Merlin’s target verticals.***



***### 3. `/scout-partners <country>`***



***\* \*\*Ideal Partner Profile (IPP):\*\* Identify local tech service providers, BI consultancies, Data Governance boutiques, and local Big Five offices (e.g., PwC, EY, Deloitte, KPMG).***

***\* \*\*Qualification Criterias:\*\* Must already represent data/cloud brands (e.g., Snowflake, AWS, Microsoft, Salesforce) and possess an active client portfolio in Merlin's core verticals.***

***\* \*\*Alliance Outreach:\*\* Extract Company Name, Local URL, represented brands, and the LinkedIn Profile of the Partner Manager, Channels Director, or Alliances VP.***



***### 4. `/forecast-data-growth <country>`***



***\* \*\*Exponential Trend Analytica:\*\* Scan Gartner, IDC LATAM, and regional tech consulting indexes to project the 5-year compound annual growth rate (CAGR) of Data Quality demand.***



***---***



***## 🇲🇽 9-Regional Autonomous Agents Matrix***



***Each directory represents an isolated contextual boundary for token efficiency and high-precision local data harvesting:***



***### 🤖 1. Agente Argentina (`agente-ar`)***



***\* \*\*Path:\*\* `src/modules/market\_intelligence/argentina/`***

***\* \*\*Vertical Focus:\*\* Banca Tradicional, Fintech (e.g., Mercado Pago ecosystem), Seguros y Logística BtoC.***

***\* \*\*Local Vectors:\*\* AFIP compliance, BCRA financial data sources.***

***\* \*\*Commit Tag:\*\* `feat(market-ar): update growth \& partner metrics - Fernando Deniard`***



***### 🤖 2. Agente México (`agente-mx`)***



***\* \*\*Path:\*\* `src/modules/market\_intelligence/mexico/`***

***\* \*\*Vertical Focus:\*\* Retail Giants, Telecomunicaciones, Fintech (Ley Fintech) y Salud Privada.***

***\* \*\*Local Vectors:\*\* CNBV regulations, Banxico market data.***

***\* \*\*Commit Tag:\*\* `feat(market-mx): update growth \& partner metrics - Fernando Deniard`***



***### 🤖 3. Agente Brasil (`agente-br`)***



***\* \*\*Path:\*\* `src/modules/market\_intelligence/brazil/`***

***\* \*\*Vertical Focus:\*\* Neobanks (e.g., Nubank ecosystem), Retail E-commerce, Insurtech y Telecomunicaciones.***

***\* \*\*Local Vectors:\*\* LGPD regulatory constraints, ANPD compliance frameworks.***

***\* \*\*Commit Tag:\*\* `feat(market-br): update growth \& partner metrics - Fernando Deniard`***



***### 🤖 4. Agente Colombia (`agente-co`)***



***\* \*\*Path:\*\* `src/modules/market\_intelligence/colombia/`***

***\* \*\*Vertical Focus:\*\* Sector Financiero, Telecomunicaciones, Salud (EPS) y Operadores Logísticos.***

***\* \*\*Local Vectors:\*\* Superfinanciera (SFC) documentation, Ley 1581 compliance.***

***\* \*\*Commit Tag:\*\* `feat(market-co): update growth \& partner metrics - Fernando Deniard`***



***### 🤖 5. Agente Chile (`agente-cl`)***



***\* \*\*Path:\*\* `src/modules/market\_intelligence/chile/`***

***\* \*\*Vertical Focus:\*\* Retail Consolidado (Falabella/Cencosud style), Insurtech, Banca y Isapres/Salud.***

***\* \*\*Local Vectors:\*\* CMF regulatory matrix.***

***\* \*\*Commit Tag:\*\* `feat(market-cl): update growth \& partner metrics - Fernando Deniard`***



***### 🤖 6. Agente Perú (`agente-pe`)***



***\* \*\*Path:\*\* `src/modules/market\_intelligence/peru/`***

***\* \*\*Vertical Focus:\*\* Banca Comercial, Cajas Municipales/Microfinanzas, Retail y Telecomunicaciones.***

***\* \*\*Local Vectors:\*\* SBS (Superintendencia de Banca y Seguros) analytics.***

***\* \*\*Commit Tag:\*\* `feat(market-pe): update growth \& partner metrics - Fernando Deniard`***



***### 🤖 7. Agente Ecuador (`agente-ec`)***



***\* \*\*Path:\*\* `src/modules/market\_intelligence/ecuador/`***

***\* \*\*Vertical Focus:\*\* Sistema Financiero/Cooperativas de Ahorro, Retail Nacional y Logística.***

***\* \*\*Local Vectors:\*\* Superintendencia de Bancos, local BtoC scaling indicators.***

***\* \*\*Commit Tag:\*\* `feat(market-ec): update growth \& partner metrics - Fernando Deniard`***



***### 🤖 8. Agente Paraguay (`agente-py`)***



***\* \*\*Path:\*\* `src/modules/market\_intelligence/paraguay/`***

***\* \*\*Vertical Focus:\*\* Telecomunicaciones, Banca Retail, Logística de Distribución y Consumo Masivo.***

***\* \*\*Local Vectors:\*\* BCP (Banco Central del Paraguay) structural market reports.***

***\* \*\*Commit Tag:\*\* `feat(market-py): update growth \& partner metrics - Fernando Deniard`***



***### 🤖 9. Agente Uruguay (`agente-uy`)***



***\* \*\*Path:\*\* `src/modules/market\_intelligence/uruguay/`***

***\* \*\*Vertical Focus:\*\* Tech Hubs, Fintechs de Exportación, Seguros y Salud Mutual.***

***\* \*\*Local Vectors:\*\* AGESIC regulations, Free Zone corporate indicators.***

***\* \*\*Commit Tag:\*\* `feat(market-uy): update growth \& partner metrics - Fernando Deniard`***



***---***



***## 🗄️ Database Sync Mapping (MySQL Plano Reference)***



***The following schema layouts define the structural contract required for all JSON and relational data injection:***



***### Schema 1: `market\_intelligence`***



***\* \*\*`id`\*\*: INT (AUTO\_INCREMENT PRIMARY KEY)***

***\* \*\*`country`\*\*: VARCHAR(50)***

***\* \*\*`current\_population`\*\*: BIGINT***

***\* \*\*`industry\_vertical`\*\*: VARCHAR(50)***

***\* \*\*`company\_count\_in\_vertical`\*\*: INT***

***\* \*\*`estimated\_data\_density\_score`\*\*: ENUM('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')***

***\* \*\*`market\_cagr\_next\_5\_years`\*\*: DECIMAL(5,2)***

***\* \*\*`data\_sources\_json`\*\*: JSON***

***\* \*\*`updated\_at`\*\*: TIMESTAMP***



***### Schema 2: `competitor\_intelligence`***



***\* \*\*`id`\*\*: INT (AUTO\_INCREMENT PRIMARY KEY)***

***\* \*\*`country`\*\*: VARCHAR(50)***

***\* \*\*`competitor\_name`\*\*: VARCHAR(100)***

***\* \*\*`website\_url`\*\*: VARCHAR(255)***

***\* \*\*`core\_services`\*\*: SET('Normalization', 'Validation', 'Enrichment', 'Deduplication', 'KYC', 'AML', 'Segmentation', 'Prospecting')***

***\* \*\*`key\_executives\_json`\*\*: JSON***

***\* \*\*`local\_clients\_and\_cases\_json`\*\*: JSON***

***\* \*\*`updated\_at`\*\*: TIMESTAMP***



***### Schema 3: `partner\_scouting`***



***\* \*\*`id`\*\*: INT (AUTO\_INCREMENT PRIMARY KEY)***

***\* \*\*`country`\*\*: VARCHAR(50)***

***\* \*\*`partner\_name`\*\*: VARCHAR(100)***

***\* \*\*`website\_url`\*\*: VARCHAR(255)***

***\* \*\*`represented\_brands`\*\*: VARCHAR(255)***

***\* \*\*`target\_segments\_served`\*\*: TEXT***

***\* \*\*`key\_alliance\_contact\_json`\*\*: JSON***

***\* \*\*`partnership\_value\_proposition`\*\*: TEXT***

***\* \*\*`updated\_at`\*\*: TIMESTAMP***



***---***



***\*\*EXECUTION DIRECTIVE:\*\* Read this instruction set on session initialization. Proceed to parallel processing. Do not stop for prompts.***

