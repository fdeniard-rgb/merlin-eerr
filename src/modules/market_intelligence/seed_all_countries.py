"""
Merlin Data Quality — LATAM Market Intelligence
Seed script: generates JSON files + loads merlin.db for all 8 remaining countries.
Developed by Fernando Deniard
"""
import sqlite3, json, os
from datetime import datetime

NOW  = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
BASE = os.path.join(os.path.dirname(__file__))
DB   = os.path.join(BASE, '..', '..', '..', 'datos', 'merlin.db')

# ─────────────────────────────────────────────────────────────────────────────
# COUNTRY DATA DEFINITIONS
# ─────────────────────────────────────────────────────────────────────────────

COUNTRIES = {

# ── MÉXICO ──────────────────────────────────────────────────────────────────
'mexico': {
  'dir': 'mexico', 'code': 'MX', 'name': 'Mexico',
  'market_opportunity': {
    "meta": {"skill":"analyze-market-opportunity","country":"MX","country_name":"Mexico","generated_by":"agente-mx","owner":"Fernando Deniard","generated_at":"2026-06-12","focus_verticals":["Retail","Telecomunicaciones","Fintech","Salud Privada"]},
    "demographics": {"total_population":130861000,"population_source":"INEGI proyeccion 2026","economic_active_population":57800000,"banked_population_pct":68,"digital_payment_accounts":85000000,"psp_accounts":22000000,"fintech_credit_users":18500000,"internet_penetration_pct":78,"smartphone_penetration_pct":72,"notes":"Mexico es el segundo mayor mercado fintech de LATAM. CDMX, Monterrey y Guadalajara concentran el 60% del volumen empresarial."},
    "volume_targets": {
      "banking": {"entity_count":51,"data_density_score":"CRITICAL","regulator":"CNBV - Comision Nacional Bancaria y de Valores","key_pain_points":["KYC/AML bajo Ley Fintech y CNBV","Normalizacion de CURP/RFC para onboarding digital","Deduplicacion en sistemas legacy bancarios","Validacion de contactabilidad para cartera de credito"],"sources":["cnbv.gob.mx","banxico.org.mx"]},
      "fintech": {"entity_count":650,"data_density_score":"CRITICAL","regulator":"CNBV - Ley Fintech 2018 / ITF licenciadas: 174","key_pain_points":["Cumplimiento KYC/AML Ley Fintech","Validacion de identidad en tiempo real","Prevencion de fraude en onboarding","Enriquecimiento de leads para scoring alternativo"],"sources":["finnovista.com","condusef.gob.mx"]},
      "insurance": {"entity_count":110,"data_density_score":"HIGH","regulator":"CNSF - Comision Nacional de Seguros y Fianzas","key_pain_points":["Validacion datos de asegurados","Deteccion fraude en siniestros","Segmentacion para cross-sell","Onboarding digital polizas"],"sources":["cnsf.gob.mx"]}
    },
    "tam_estimation": {"total_addressable_companies":811,"average_deal_size_usd":{"enterprise_bank":150000,"mid_fintech":55000,"insurance_company":65000},"tam_usd_full_penetration":122650000,"sam_usd_30pct_reachable":36795000,"som_usd_year1_target_5pct":1839750,"data_quality_market_global_cagr_pct":18.50,"latam_cloud_cagr_pct":18.2,"projected_tam_2031_usd":290000000,"sources":["Mordor Intelligence: Data Quality Tools Market 2025-2030","IDC Mexico Cloud Market 2026"]}
  },
  'competitor_intelligence': {
    "meta": {"skill":"scout-competitors","country":"MX","country_name":"Mexico","generated_by":"agente-mx","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "competitors": [
      {"id":"C-MX-001","name":"Buro de Credito","website_url":"https://www.burodecredito.com.mx","core_services":["Enrichment","Validation","KYC","Segmentation","Prospecting"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/buro-de-credito"}},"local_clients":["BBVA Mexico","Citibanamex","Santander Mexico","Banorte"],"market_position":"LIDER ABSOLUTO de bureau de credito en Mexico. 'Consultar el Buro' es sinonimo de evaluacion crediticia.","merlin_differentiation":"Buro es fuente de datos crediticios. Merlin aporta normalizacion de CURP/RFC, validacion postal y enriquecimiento de contactabilidad operacional que Buro no cubre."},
      {"id":"C-MX-002","name":"Circulo de Credito","website_url":"https://www.circulodecredito.com.mx","core_services":["Enrichment","Validation","KYC","Segmentation"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/circulo-de-credito"}},"local_clients":["Banorte","Infonavit","Financieras SOFOM"],"market_position":"Segundo bureau de credito. Fuerte en sector hipotecario y SOFOM.","merlin_differentiation":"Complementario como fuente; Merlin agrega capa de DQ operacional y API tiempo real."},
      {"id":"C-MX-003","name":"Kiban / Identidad Digital","website_url":"https://kiban.mx","core_services":["KYC","Validation","AML"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/kiban"}},"local_clients":["Fintechs licenciadas CNBV","SOFOMES digitales"],"market_position":"Player KYC nativo para el ecosistema fintech mexicano bajo Ley Fintech.","merlin_differentiation":"Merlin cubre ciclo completo DQ post-onboarding; Kiban se focaliza en el proceso de alta."},
      {"id":"C-MX-004","name":"Deyde Mexico","website_url":"https://deyde.com","core_services":["Normalization","Enrichment","Deduplication","Segmentation"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/deyde"}},"local_clients":["Clientes retail y banca en Mexico"],"market_position":"Competidor directo en Data Quality con presencia hispana.","merlin_differentiation":"Merlin tiene integracion nativa con CURP, RFC y RENAPO. Deyde tiene fortaleza en normalizacion postal hispanica pero sin cobertura de fuentes locales mexicanas."},
      {"id":"C-MX-005","name":"Sumsub","website_url":"https://sumsub.com","core_services":["KYC","AML","Validation"],"key_executives":{"ceo":{"name":"Andrew Novoselsky","linkedin":"linkedin.com/in/andrew-novoselsky"}},"local_clients":["Fintechs crypto y globales operando en Mexico"],"market_position":"Entrante global via fintechs con operacion internacional.","merlin_differentiation":"Merlin tiene cobertura CURP/RFC/RENAPO nativa; Sumsub es global-generic sin fuentes locales mexicanas."}
    ],
    "competitive_landscape_summary": {"direct_competitors":["Deyde Mexico","Kiban"],"complementary_players":["Buro de Credito","Circulo de Credito"],"global_disruptors_entering":["Sumsub"],"merlin_white_spaces":["Normalizacion masiva de RFC/CURP para core bancario","API tiempo real para onboarding fintech bajo Ley Fintech","DQ continua post-onboarding para cartera de credito SOFOM"],"threat_level":"ALTO"}
  },
  'partner_scouting': {
    "meta": {"skill":"scout-partners","country":"MX","country_name":"Mexico","generated_by":"agente-mx","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "partners": [
      {"id":"P-MX-001","partner_name":"Accenture Mexico","website_url":"https://www.accenture.com/mx-es","represented_brands":["Snowflake","AWS","Salesforce","Microsoft Azure","Google Cloud"],"target_segments_served":["Banca","Retail","Telecom","Fintech enterprise"],"key_alliance_contact":{"role":"Managing Director Data & AI MX","linkedin_search":"linkedin.com/search/results/people/?keywords=Accenture+Mexico+Data+AI+Director","engagement_model":"Co-sell","alliance_tier":"TIER 1"},"partnership_value_proposition":"Accenture tiene Snowflake Business Group activo en Mexico. Canal prioritario para modernizacion de datos en banca y retail."},
      {"id":"P-MX-002","partner_name":"Deloitte Mexico","website_url":"https://www2.deloitte.com/mx/es.html","represented_brands":["Microsoft Azure","AWS","Salesforce","SAP"],"target_segments_served":["Banca","Seguros","Gobierno","Retail"],"key_alliance_contact":{"role":"Socio - Technology & Transformation MX","linkedin_search":"linkedin.com/search/results/people/?keywords=Deloitte+Mexico+Socio+Data+Analytics","engagement_model":"Co-sell + Implementation","alliance_tier":"TIER 1"},"partnership_value_proposition":"Deloitte Mexico tiene practica FSI robusta con proyectos activos de modernizacion de datos. Puerta de entrada a banca y seguros regulados."},
      {"id":"P-MX-003","partner_name":"PwC Mexico","website_url":"https://www.pwc.com/mx","represented_brands":["Microsoft Azure","Salesforce","AWS"],"target_segments_served":["Banca","Fintech regulado","Seguros","Gobierno"],"key_alliance_contact":{"role":"Socio - Digital & Technology MX","linkedin_search":"linkedin.com/search/results/people/?keywords=PwC+Mexico+Socio+Digital+Data","engagement_model":"Co-sell + Referral","alliance_tier":"TIER 1"},"partnership_value_proposition":"PwC Mexico tiene practica de Risk Assurance y Data Governance activa. Canal natural para KYC/AML compliance bajo CNBV."},
      {"id":"P-MX-004","partner_name":"Softtek","website_url":"https://www.softtek.com","represented_brands":["AWS","Microsoft Azure","Salesforce","Google Cloud"],"target_segments_served":["Banca","Retail","Manufactura","Telecom"],"key_alliance_contact":{"role":"VP Alliances & Innovation","linkedin_search":"linkedin.com/company/softtek/people/?keywords=alliances+director","engagement_model":"ISV Partner + Co-sell","alliance_tier":"TIER 1"},"partnership_value_proposition":"Softtek es la mayor empresa de nearshore software de Mexico (NYSE-listada). Canal prioritario para llevar Merlin a corporativos mexicanos y nearshore clients en EEUU."},
      {"id":"P-MX-005","partner_name":"Wizeline","website_url":"https://www.wizeline.com","represented_brands":["GCP","AWS","Snowflake"],"target_segments_served":["Fintech","Startups","Scale-ups"],"key_alliance_contact":{"role":"Head of Partnerships","linkedin_search":"linkedin.com/company/wizeline/people/?keywords=partnerships","engagement_model":"Referral + Integration","alliance_tier":"TIER 2"},"partnership_value_proposition":"Consultora de producto y datos con foco en fintech y tech companies. Canal para llevar Merlin al ecosistema startup mexicano."}
    ],
    "partner_strategy_summary": {"tier_1_immediate_targets":["Accenture Mexico","Deloitte Mexico","Softtek"],"tier_2_development":["PwC Mexico","Wizeline"],"recommended_first_contact":["1. Softtek - canal mas agil, ISV program, foco banca+retail","2. Deloitte MX - banca y seguros, Risk Advisory activo","3. Accenture MX - escala, alianza Snowflake"]}
  }
},

# ── BRASIL ──────────────────────────────────────────────────────────────────
'brazil': {
  'dir': 'brazil', 'code': 'BR', 'name': 'Brazil',
  'market_opportunity': {
    "meta": {"skill":"analyze-market-opportunity","country":"BR","country_name":"Brazil","generated_by":"agente-br","owner":"Fernando Deniard","generated_at":"2026-06-12","focus_verticals":["Neobanks","Retail E-commerce","Insurtech","Telecomunicaciones"]},
    "demographics": {"total_population":215300000,"population_source":"IBGE 2026","economic_active_population":107000000,"banked_population_pct":87,"digital_payment_accounts":165000000,"pix_transactions_monthly":4800000000,"fintech_credit_users":45000000,"internet_penetration_pct":84,"smartphone_penetration_pct":80,"notes":"Brasil es el mayor mercado fintech de LATAM. Nubank es el neobank mas grande del mundo fuera de Asia. LGPD obliga a todas las empresas a garantizar calidad y proteccion de datos personales."},
    "volume_targets": {
      "banking": {"entity_count":180,"data_density_score":"CRITICAL","regulator":"BCB - Banco Central do Brasil / BACEN","key_pain_points":["Compliance LGPD con datos de clientes bancarios","Normalizacion de CPF/CNPJ para onboarding digital","Deduplicacion en core bancario post-fusiones","Validacion de contactabilidad para recupero de credito"],"sources":["bcb.gov.br","febraban.org.br"]},
      "fintech": {"entity_count":1200,"data_density_score":"CRITICAL","regulator":"BCB - Resolucion 4.893 / ANPD","key_pain_points":["LGPD compliance en bases de datos de clientes","KYC/AML para fintechs aberto bancario (Open Finance BR)","Enrichment de leads para credito alternativo","Prevencion de fraude en Pix y onboarding digital"],"sources":["fintechlab.com.br","anpd.gov.br"]},
      "insurance": {"entity_count":130,"data_density_score":"CRITICAL","regulator":"SUSEP - Superintendencia de Seguros Privados","key_pain_points":["Normalizacion de datos de asegurados","Deteccion fraude siniestros via data quality","Segmentacion actuarial de carteras","Onboarding digital sin friccion bajo SUSEP"],"sources":["susep.gov.br","cnseg.org.br"]}
    },
    "tam_estimation": {"total_addressable_companies":1510,"average_deal_size_usd":{"enterprise_bank":180000,"mid_fintech":60000,"insurance_company":70000},"tam_usd_full_penetration":224400000,"sam_usd_30pct_reachable":67320000,"som_usd_year1_target_5pct":3366000,"data_quality_market_global_cagr_pct":19.20,"latam_cloud_cagr_pct":21.0,"projected_tam_2031_usd":530000000,"sources":["IDC Brasil Cloud Market 2026","Mordor Intelligence","FEBRABAN Tech Report 2025"]}
  },
  'competitor_intelligence': {
    "meta": {"skill":"scout-competitors","country":"BR","country_name":"Brazil","generated_by":"agente-br","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "competitors": [
      {"id":"C-BR-001","name":"Serasa Experian Brasil","website_url":"https://www.serasaexperian.com.br","core_services":["Enrichment","Validation","KYC","Segmentation","Prospecting"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/serasaexperian"}},"local_clients":["Itau Unibanco","Bradesco","Nubank","Magazine Luiza"],"market_position":"LIDER ABSOLUTO. Serasa es sinonimo de bureau de credito en Brasil. 150M+ registros.","merlin_differentiation":"Serasa es fuente de datos crediticios. Merlin aporta normalizacion de CPF/CNPJ, DQ operacional post-onboarding y API tiempo real que Serasa no cubre."},
      {"id":"C-BR-002","name":"Boa Vista / SPC Brasil","website_url":"https://www.boavistascpc.com.br","core_services":["Enrichment","Validation","KYC","Segmentation"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/boa-vista-servicos"}},"local_clients":["Lojistas","Bancos regionais","Financeiras"],"market_position":"Segundo bureau. Fuerte en retail y comercio.","merlin_differentiation":"Complementario como fuente. Merlin agrega capa DQ operacional y enriquecimiento de contactabilidad."},
      {"id":"C-BR-003","name":"Neoway (TOTVS)","website_url":"https://neoway.com.br","core_services":["Normalization","Enrichment","Deduplication","Segmentation"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/neoway"}},"local_clients":["Bancos","Seguradoras","Telecom","E-commerce"],"market_position":"COMPETIDOR DIRECTO MAS CERCANO. Plataforma de Data Quality y Analytics B2B con foco en mercado brasileiro. Adquirida por TOTVS (2021).","merlin_differentiation":"Neoway es el Deyde de Brasil. Merlin tiene ventaja en cobertura LGPD-compliance y API-first nativa para integracion con core bancario."},
      {"id":"C-BR-004","name":"Unico (unico.io)","website_url":"https://unico.io","core_services":["KYC","AML","Validation"],"key_executives":{"ceo":{"name":"Fabio Battistin","linkedin":"linkedin.com/in/fabiobattistin"}},"local_clients":["Santander Brasil","iFood","Carrefour","Vivo"],"market_position":"Lider en biometria e identidade digital en Brasil. 40M+ verificaciones anuales.","merlin_differentiation":"Unico valida identidad en onboarding. Merlin gestiona calidad del dato a lo largo del ciclo de vida del cliente en el CRM/core."},
      {"id":"C-BR-005","name":"idwall","website_url":"https://idwall.co","core_services":["KYC","Validation","AML"],"key_executives":{"ceo":{"name":"Nilson Filho","linkedin":"linkedin.com/in/nilsonfilho"}},"local_clients":["Fintechs brasileiras","Ifood","Startups LGPD-compliant"],"market_position":"KYC/identity verification para el ecosistema startup y fintech brasilero.","merlin_differentiation":"idwall es onboarding. Merlin es calidad de datos del CRM completo post-alta."}
    ],
    "competitive_landscape_summary": {"direct_competitors":["Neoway/TOTVS"],"complementary_players":["Serasa Experian","Boa Vista"],"global_disruptors_entering":["Sumsub","Jumio"],"merlin_white_spaces":["DQ operacional LGPD-compliant para bases de datos de clientes","Normalizacion masiva CPF/CNPJ para Open Finance Brasil","Deduplicacion post-M&A bancario (sector consolidandose)","Data Quality continua para fintechs bajo supervision BCB"],"threat_level":"ALTO"}
  },
  'partner_scouting': {
    "meta": {"skill":"scout-partners","country":"BR","country_name":"Brazil","generated_by":"agente-br","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "partners": [
      {"id":"P-BR-001","partner_name":"Accenture Brasil","website_url":"https://www.accenture.com/br-pt","represented_brands":["Snowflake","AWS","Salesforce","Azure","GCP"],"target_segments_served":["Banca","Seguros","Telecom","Retail","Fintech"],"key_alliance_contact":{"role":"Managing Director Data & AI Brasil","linkedin_search":"linkedin.com/search/results/people/?keywords=Accenture+Brasil+Data+AI+Director","engagement_model":"Co-sell","alliance_tier":"TIER 1"},"partnership_value_proposition":"Mayor SI del Brasil. Snowflake Business Group activo. Canal prioritario para Data Quality en modernizacion de datos bancarios y LGPD compliance."},
      {"id":"P-BR-002","partner_name":"Deloitte Brasil","website_url":"https://www2.deloitte.com/br/pt.html","represented_brands":["Azure","AWS","Salesforce","SAP"],"target_segments_served":["Banca","Seguros","Governo","Retail"],"key_alliance_contact":{"role":"Socio Technology & Transformation Brasil","linkedin_search":"linkedin.com/search/results/people/?keywords=Deloitte+Brasil+Socio+Data","engagement_model":"Co-sell + Implementation","alliance_tier":"TIER 1"},"partnership_value_proposition":"Deloitte Brasil lidera praticas de Risk Advisory y LGPD compliance. Puerta de entrada a grandes bancos y seguradoras."},
      {"id":"P-BR-003","partner_name":"CI&T","website_url":"https://ciandt.com","represented_brands":["AWS","GCP","Azure","Snowflake"],"target_segments_served":["Banca digital","Fintech","Retail","Consumer Goods"],"key_alliance_contact":{"role":"VP Alliances & Ecosystems","linkedin_search":"linkedin.com/company/ciandt/people/?keywords=alliances","engagement_model":"ISV Partner + Co-sell","alliance_tier":"TIER 1"},"partnership_value_proposition":"CI&T es el unicornio tech brasilero (NYSE: CIIT). 6000+ profesionales. Canal prioritario para llevar Merlin a fintechs y bancos digitales en Brasil."},
      {"id":"P-BR-004","partner_name":"PwC Brasil","website_url":"https://www.pwc.com.br","represented_brands":["Azure","Salesforce","AWS"],"target_segments_served":["Banca","Seguros","Fintech regulado"],"key_alliance_contact":{"role":"Socio Digital & Technology Brasil","linkedin_search":"linkedin.com/search/results/people/?keywords=PwC+Brasil+Socio+Digital+Data","engagement_model":"Co-sell + Referral","alliance_tier":"TIER 1"},"partnership_value_proposition":"PwC Brasil lidera Data Governance y LGPD Advisory. Canal natural para DQ compliance en sector financiero regulado."},
      {"id":"P-BR-005","partner_name":"TOTVS (canal no-Neoway)","website_url":"https://www.totvs.com","represented_brands":["AWS","Azure"],"target_segments_served":["PMEs","Retail","Industria","Saude"],"key_alliance_contact":{"role":"Director de Aliancas Tecnologicas","linkedin_search":"linkedin.com/company/totvs/people/?keywords=alliances+technology","engagement_model":"Reseller + Integration","alliance_tier":"TIER 2"},"partnership_value_proposition":"TOTVS es el mayor ERP de Brasil (>50% market share en PMEs). Canal para llevar Merlin al segmento medio y PME via integracion con su plataforma."}
    ],
    "partner_strategy_summary": {"tier_1_immediate_targets":["CI&T","Accenture Brasil","Deloitte Brasil"],"tier_2_development":["PwC Brasil","TOTVS"],"recommended_first_contact":["1. CI&T - canal mas agil, foco fintech/banca digital, ISV program","2. Deloitte BR - banca y seguros, LGPD Advisory activo","3. Accenture BR - escala maxima, Snowflake/Data AI"]}
  }
},

# ── COLOMBIA ─────────────────────────────────────────────────────────────────
'colombia': {
  'dir': 'colombia', 'code': 'CO', 'name': 'Colombia',
  'market_opportunity': {
    "meta": {"skill":"analyze-market-opportunity","country":"CO","country_name":"Colombia","generated_by":"agente-co","owner":"Fernando Deniard","generated_at":"2026-06-12","focus_verticals":["Sector Financiero","Telecomunicaciones","Salud (EPS)","Logistica"]},
    "demographics": {"total_population":52100000,"population_source":"DANE proyeccion 2026","economic_active_population":26000000,"banked_population_pct":71,"digital_payment_accounts":38000000,"fintech_credit_users":6500000,"internet_penetration_pct":73,"smartphone_penetration_pct":70,"notes":"Colombia es el tercer mayor ecosistema fintech de LATAM. Bogota es hub tech regional. Ley 1581 de proteccion de datos exige calidad y veracidad de datos personales."},
    "volume_targets": {
      "banking": {"entity_count":30,"data_density_score":"CRITICAL","regulator":"SFC - Superintendencia Financiera de Colombia","key_pain_points":["KYC/AML bajo Sarlaft y normas SFC","Normalizacion de cedula/NIT para onboarding","Deduplicacion de clientes en sistemas heredados","Validacion de datos para SARLAFT"],"sources":["superfinanciera.gov.co","asobancaria.com"]},
      "fintech": {"entity_count":400,"data_density_score":"CRITICAL","regulator":"SFC / Colombia Fintech / Ley 1266","key_pain_points":["KYC onboarding digital bajo SFC","Compliance Ley 1581 en bases de datos","Scoring alternativo con datos no convencionales","Validacion de identidad biometrica"],"sources":["colombiafintech.co","superindustria.gov.co"]},
      "insurance": {"entity_count":37,"data_density_score":"HIGH","regulator":"SFC / Fasecolda","key_pain_points":["Normalizacion datos de asegurados","Fraude en siniestros","Segmentacion cartera","Onboarding digital polizas"],"sources":["fasecolda.com"]}
    },
    "tam_estimation": {"total_addressable_companies":467,"average_deal_size_usd":{"enterprise_bank":90000,"mid_fintech":42000,"insurance_company":55000},"tam_usd_full_penetration":57830000,"sam_usd_30pct_reachable":17349000,"som_usd_year1_target_5pct":867450,"data_quality_market_global_cagr_pct":16.80,"latam_cloud_cagr_pct":17.5,"projected_tam_2031_usd":130000000,"sources":["Mordor Intelligence","Colombia Fintech Report 2025"]}
  },
  'competitor_intelligence': {
    "meta": {"skill":"scout-competitors","country":"CO","country_name":"Colombia","generated_by":"agente-co","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "competitors": [
      {"id":"C-CO-001","name":"Datacredito Experian Colombia","website_url":"https://www.datacredito.com.co","core_services":["Enrichment","Validation","KYC","Segmentation","Prospecting"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/datacredito"}},"local_clients":["Bancolombia","Davivienda","Banco de Bogota","Claro Colombia"],"market_position":"LIDER de bureau de credito en Colombia. Producto Midatacrédito para consumidores.","merlin_differentiation":"Datacredito es fuente crediticia. Merlin aporta DQ operacional, normalizacion de cedula/NIT y API tiempo real para onboarding fintech."},
      {"id":"C-CO-002","name":"TransUnion Colombia","website_url":"https://www.transunion.com.co","core_services":["Enrichment","Validation","KYC","Segmentation"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/transunion"}},"local_clients":["Bancolombia","Fintech colombianas","Cooperativas financieras"],"market_position":"Segundo bureau. Fuerte en sector cooperativo y microfinanzas.","merlin_differentiation":"TransUnion es fuente de datos. Merlin es la capa de procesamiento DQ que lo complementa."},
      {"id":"C-CO-003","name":"Truora","website_url":"https://www.truora.com","core_services":["KYC","AML","Validation"],"key_executives":{"ceo":{"name":"Daniel Bilbao","linkedin":"linkedin.com/in/daniel-bilbao-truora"}},"local_clients":["Rappi","Cabify","Fintechs latinoamericanas"],"market_position":"KYC/AML regional con HQ en Colombia. Opera en 18 paises LATAM.","merlin_differentiation":"Truora es verificacion de identidad en onboarding. Merlin gestiona calidad del dato del CRM y ciclo de vida post-alta."},
      {"id":"C-CO-004","name":"Taulia / Pragma Data","website_url":"https://pragma.com.co","core_services":["Normalization","Validation","Enrichment"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/pragma-co"}},"local_clients":["Bancolombia (como proveedor tech)","Empresas colombianas"],"market_position":"Consultora tech local con practica de datos. Competidor indirecto.","merlin_differentiation":"Merlin es producto SaaS especializado; Pragma es consultora de implementacion."}
    ],
    "competitive_landscape_summary": {"direct_competitors":["Truora"],"complementary_players":["Datacredito Experian","TransUnion"],"merlin_white_spaces":["Normalizacion masiva cedula/NIT para onboarding bancario","DQ compliance Ley 1581 para bases de datos de clientes","API tiempo real enriquecimiento para fintechs bajo SFC"],"threat_level":"MEDIO-ALTO"}
  },
  'partner_scouting': {
    "meta": {"skill":"scout-partners","country":"CO","country_name":"Colombia","generated_by":"agente-co","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "partners": [
      {"id":"P-CO-001","partner_name":"Accenture Colombia","website_url":"https://www.accenture.com/co-es","represented_brands":["Snowflake","AWS","Salesforce","Azure"],"target_segments_served":["Banca","Seguros","Telecom","Gobierno"],"key_alliance_contact":{"role":"Managing Director Data & AI Colombia","linkedin_search":"linkedin.com/search/results/people/?keywords=Accenture+Colombia+Data","engagement_model":"Co-sell","alliance_tier":"TIER 1"},"partnership_value_proposition":"Accenture Colombia tiene practica activa FSI con proyectos en Bancolombia y Davivienda. Canal natural para Data Quality compliance SFC."},
      {"id":"P-CO-002","partner_name":"Deloitte Colombia","website_url":"https://www2.deloitte.com/co/es.html","represented_brands":["Azure","AWS","SAP"],"target_segments_served":["Banca","Seguros","Gobierno","Retail"],"key_alliance_contact":{"role":"Socio Technology & Transformation CO","linkedin_search":"linkedin.com/search/results/people/?keywords=Deloitte+Colombia+Socio+Data","engagement_model":"Co-sell + Implementation","alliance_tier":"TIER 1"},"partnership_value_proposition":"Deloitte Colombia tiene practica Risk Advisory activa. Canal para KYC/AML compliance y Data Quality bajo SFC y Ley 1581."},
      {"id":"P-CO-003","partner_name":"Pragma","website_url":"https://pragma.com.co","represented_brands":["AWS","GCP","Salesforce"],"target_segments_served":["Banca","Fintech","Retail","Salud"],"key_alliance_contact":{"role":"Director de Alianzas Tecnologicas","linkedin_search":"linkedin.com/company/pragma-co/people/?keywords=alianzas","engagement_model":"Integration Partner","alliance_tier":"TIER 2"},"partnership_value_proposition":"Mayor consultora tech nativa colombiana. 800+ profesionales. Canal para llevar Merlin a medianas empresas y startups fintech colombianas."},
      {"id":"P-CO-004","partner_name":"Globant Colombia","website_url":"https://www.globant.com","represented_brands":["AWS","GCP","Salesforce","Azure"],"target_segments_served":["Banca digital","Fintech","Retail"],"key_alliance_contact":{"role":"Studio Lead Financial Services CO","linkedin_search":"linkedin.com/company/globant/people/?keywords=financial+colombia","engagement_model":"ISV Partner + Co-sell","alliance_tier":"TIER 1"},"partnership_value_proposition":"Globant tiene oficina en Bogota y Medellin. Canal para proyectos de transformacion digital bancaria donde Merlin puede embeberse como capa DQ."}
    ],
    "partner_strategy_summary": {"tier_1_immediate_targets":["Globant Colombia","Accenture Colombia","Deloitte Colombia"],"tier_2_development":["Pragma"],"recommended_first_contact":["1. Globant CO - canal agil, ISV program, foco fintech","2. Deloitte CO - banca y seguros, Risk Advisory SFC","3. Pragma - canal mid-market nativo colombiano"]}
  }
},

# ── CHILE ─────────────────────────────────────────────────────────────────────
'chile': {
  'dir': 'chile', 'code': 'CL', 'name': 'Chile',
  'market_opportunity': {
    "meta": {"skill":"analyze-market-opportunity","country":"CL","country_name":"Chile","generated_by":"agente-cl","owner":"Fernando Deniard","generated_at":"2026-06-12","focus_verticals":["Retail Consolidado","Insurtech","Banca","Isapres/Salud"]},
    "demographics": {"total_population":19800000,"population_source":"INE proyeccion 2026","economic_active_population":9400000,"banked_population_pct":74,"digital_payment_accounts":15000000,"fintech_credit_users":2800000,"internet_penetration_pct":90,"smartphone_penetration_pct":88,"notes":"Chile tiene el mayor ingreso per capita de LATAM. Ecosistema fintech maduro post-Ley Fintech (2023). Mayor penetracion de tarjetas de credito retail de LATAM (Falabella, Cencosud, Ripley)."},
    "volume_targets": {
      "banking": {"entity_count":23,"data_density_score":"CRITICAL","regulator":"CMF - Comision para el Mercado Financiero","key_pain_points":["Ley Fintech CMF: compliance KYC/AML","Normalizacion de RUT para onboarding digital","Portabilidad financiera: DQ entre bancos","Deteccion fraude en banca digital"],"sources":["cmfchile.cl","abif.cl"]},
      "fintech": {"entity_count":200,"data_density_score":"HIGH","regulator":"CMF / FinteChile","key_pain_points":["Compliance Ley Fintech 2023 bajo CMF","KYC/AML para neobancos y PSAV","Scoring alternativo con datos no convencionales","Data quality en open banking / Portabilidad"],"sources":["fintechile.cl"]},
      "insurance": {"entity_count":62,"data_density_score":"HIGH","regulator":"CMF (ex-SVS)","key_pain_points":["Normalizacion asegurados","Fraude siniestros","Segmentacion isapres/seguros complementarios","Onboarding digital polizas"],"sources":["cmfchile.cl"]}
    },
    "tam_estimation": {"total_addressable_companies":285,"average_deal_size_usd":{"enterprise_bank":100000,"mid_fintech":48000,"insurance_company":58000},"tam_usd_full_penetration":35440000,"sam_usd_30pct_reachable":10632000,"som_usd_year1_target_5pct":531600,"data_quality_market_global_cagr_pct":15.20,"latam_cloud_cagr_pct":16.0,"projected_tam_2031_usd":80000000,"sources":["Mordor Intelligence","IDC Chile 2025","CMF Estadisticas 2025"]}
  },
  'competitor_intelligence': {
    "meta": {"skill":"scout-competitors","country":"CL","country_name":"Chile","generated_by":"agente-cl","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "competitors": [
      {"id":"C-CL-001","name":"Equifax Chile","website_url":"https://www.equifax.cl","core_services":["Enrichment","Validation","KYC","Segmentation","Prospecting"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/equifax-chile"}},"local_clients":["Banco de Chile","BancoEstado","Falabella Retail","Cencosud"],"market_position":"LIDER bureau de credito. Muy integrado con el sector retail financiero chileno.","merlin_differentiation":"Equifax es fuente crediticia. Merlin aporta DQ operacional, normalizacion de RUT y API tiempo real para onboarding bajo Ley Fintech CMF."},
      {"id":"C-CL-002","name":"SINACOFI","website_url":"https://www.sinacofi.cl","core_services":["Normalization","Validation"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/sinacofi"}},"local_clients":["Bancos chilenos (via ABIF)"],"market_position":"Plataforma de integracion bancaria. Capa de normalizacion interbancaria bajo ABIF.","merlin_differentiation":"SINACOFI opera a nivel de infraestructura interbancaria. Merlin opera a nivel de CRM/onboarding individual de cada entidad."},
      {"id":"C-CL-003","name":"Fintoc","website_url":"https://fintoc.com","core_services":["Validation","Enrichment"],"key_executives":{"ceo":{"name":"Joaquin Dominguez","linkedin":"linkedin.com/in/joaquindominguez"}},"local_clients":["Fintechs chilenas","Empresas open banking"],"market_position":"Plataforma open banking/financial data en Chile. Lider en portabilidad financiera.","merlin_differentiation":"Fintoc es conector de datos bancarios. Merlin procesa y normaliza esos datos para DQ operacional."},
      {"id":"C-CL-004","name":"Deyde Chile","website_url":"https://deyde.com","core_services":["Normalization","Enrichment","Deduplication","Segmentation"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/deyde"}},"local_clients":["Retail chileno","Banca"],"market_position":"Competidor directo en normalizacion y DQ con presencia en Chile.","merlin_differentiation":"Merlin tiene integracion nativa con RUT chileno y fuentes CMF. Deyde tiene fortaleza postal hispanica generica."}
    ],
    "competitive_landscape_summary": {"direct_competitors":["Deyde Chile"],"complementary_players":["Equifax Chile","SINACOFI","Fintoc"],"merlin_white_spaces":["DQ compliance Ley Fintech CMF 2023","Normalizacion RUT masiva para portabilidad financiera","API enriquecimiento tiempo real para neobancos","Deduplicacion en retail financiero (Falabella/Cencosud tienen millones de clientes)"],"threat_level":"MEDIO"}
  },
  'partner_scouting': {
    "meta": {"skill":"scout-partners","country":"CL","country_name":"Chile","generated_by":"agente-cl","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "partners": [
      {"id":"P-CL-001","partner_name":"Sonda","website_url":"https://www.sonda.com","represented_brands":["AWS","Azure","Oracle","SAP"],"target_segments_served":["Banca","Gobierno","Retail","Salud","Telecomunicaciones"],"key_alliance_contact":{"role":"Director de Alianzas Tecnologicas","linkedin_search":"linkedin.com/company/sonda/people/?keywords=alianzas+director","engagement_model":"ISV Partner + Co-sell","alliance_tier":"TIER 1"},"partnership_value_proposition":"Sonda es la mayor empresa de IT de LATAM con sede en Chile. Canal prioritario para llevar Merlin a banca y gobierno chileno con el respaldo de la mayor integradora regional."},
      {"id":"P-CL-002","partner_name":"Accenture Chile","website_url":"https://www.accenture.com/cl-es","represented_brands":["Snowflake","AWS","Salesforce","Azure"],"target_segments_served":["Banca","Retail","Seguros","Gobierno"],"key_alliance_contact":{"role":"Managing Director Data & AI Chile","linkedin_search":"linkedin.com/search/results/people/?keywords=Accenture+Chile+Data+Analytics","engagement_model":"Co-sell","alliance_tier":"TIER 1"},"partnership_value_proposition":"Accenture Chile tiene proyectos activos en BancoEstado y retail financiero. Canal natural para Data Quality compliance CMF/Ley Fintech."},
      {"id":"P-CL-003","partner_name":"Deloitte Chile","website_url":"https://www2.deloitte.com/cl/es.html","represented_brands":["Azure","AWS","SAP"],"target_segments_served":["Banca","Seguros","Gobierno","Retail"],"key_alliance_contact":{"role":"Socio Technology & Risk Advisory Chile","linkedin_search":"linkedin.com/search/results/people/?keywords=Deloitte+Chile+Socio+Risk","engagement_model":"Co-sell + Implementation","alliance_tier":"TIER 1"},"partnership_value_proposition":"Deloitte Chile lidera Risk Advisory y compliance CMF. Canal para DQ KYC/AML en banca y seguros chilenos."},
      {"id":"P-CL-004","partner_name":"Everis / NTT Data Chile","website_url":"https://www.nttdata.com/cl/es/","represented_brands":["Azure","AWS","SAP"],"target_segments_served":["Banca","Retail","Gobierno","Salud"],"key_alliance_contact":{"role":"Director de Servicios Digitales Chile","linkedin_search":"linkedin.com/company/nttdatachile/people/?keywords=director+digital","engagement_model":"Co-sell + Integration","alliance_tier":"TIER 2"},"partnership_value_proposition":"NTT Data/Everis tiene fuerte presencia en banca chilena y gobierno. Canal para Data Quality en proyectos de modernizacion de core bancario."}
    ],
    "partner_strategy_summary": {"tier_1_immediate_targets":["Sonda","Accenture Chile","Deloitte Chile"],"tier_2_development":["Everis/NTT Data Chile"],"recommended_first_contact":["1. Sonda - mayor SI de LATAM, sede en Chile, canal natural para mercado local","2. Deloitte CL - Risk Advisory CMF activo","3. Accenture CL - proyectos retail financiero activos"]}
  }
},

# ── PERU ──────────────────────────────────────────────────────────────────────
'peru': {
  'dir': 'peru', 'code': 'PE', 'name': 'Peru',
  'market_opportunity': {
    "meta": {"skill":"analyze-market-opportunity","country":"PE","country_name":"Peru","generated_by":"agente-pe","owner":"Fernando Deniard","generated_at":"2026-06-12","focus_verticals":["Banca Comercial","Cajas Municipales/Microfinanzas","Retail","Telecomunicaciones"]},
    "demographics": {"total_population":33400000,"population_source":"INEI proyeccion 2026","economic_active_population":17500000,"banked_population_pct":57,"digital_payment_accounts":18000000,"fintech_credit_users":3200000,"internet_penetration_pct":72,"smartphone_penetration_pct":67,"notes":"Peru tiene el ecosistema de microfinanzas mas solido de LATAM (Cajas Municipales). La digitalizacion bancaria se acelero post-pandemia. SBS es uno de los reguladores mas solidos de la region."},
    "volume_targets": {
      "banking": {"entity_count":63,"data_density_score":"CRITICAL","regulator":"SBS - Superintendencia de Banca, Seguros y AFP","key_pain_points":["KYC/AML bajo norma SBS PLAFT","Normalizacion DNI/RUC para onboarding","Deduplicacion cajas municipales vs bancos","Validacion datos para scoring microfinanzas"],"sources":["sbs.gob.pe","asbanc.com.pe"]},
      "fintech": {"entity_count":200,"data_density_score":"HIGH","regulator":"SBS / SUNAT / regulacion en desarrollo","key_pain_points":["KYC para billeteras digitales (Yape, Plin)","Scoring alternativo para inclusion financiera","Validacion identidad biometrica","Compliance datos personales Ley 29733"],"sources":["fintech.pe"]},
      "insurance": {"entity_count":80,"data_density_score":"HIGH","regulator":"SBS","key_pain_points":["Normalizacion datos asegurados","Fraude siniestros","Segmentacion AFP/seguros","Onboarding digital"],"sources":["sbs.gob.pe"]}
    },
    "tam_estimation": {"total_addressable_companies":343,"average_deal_size_usd":{"enterprise_bank":75000,"mid_fintech":38000,"insurance_company":48000},"tam_usd_full_penetration":31765000,"sam_usd_30pct_reachable":9529500,"som_usd_year1_target_5pct":476475,"data_quality_market_global_cagr_pct":16.50,"latam_cloud_cagr_pct":15.8,"projected_tam_2031_usd":70000000,"sources":["Mordor Intelligence","SBS Estadisticas 2025","FinTech Peru 2025"]}
  },
  'competitor_intelligence': {
    "meta": {"skill":"scout-competitors","country":"PE","country_name":"Peru","generated_by":"agente-pe","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "competitors": [
      {"id":"C-PE-001","name":"Equifax Peru / Infocorp","website_url":"https://www.equifax.com.pe","core_services":["Enrichment","Validation","KYC","Segmentation","Prospecting"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/equifax-peru"}},"local_clients":["BCP","BBVA Peru","Interbank","Cajas Municipales"],"market_position":"LIDER bureau de credito en Peru. Infocorp es la marca historica de referencia crediticia.","merlin_differentiation":"Infocorp/Equifax es fuente crediticia. Merlin aporta normalizacion DNI/RUC, DQ operacional y API tiempo real para onboarding microfinanzas."},
      {"id":"C-PE-002","name":"Sentinel Peru","website_url":"https://www.sentinel.pe","core_services":["Enrichment","Validation","KYC","Segmentation"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/sentinel-peru"}},"local_clients":["Bancos peruanos","Financieras","Cajas rurales"],"market_position":"Segundo bureau de credito. Fuerte en microfinanzas y sector cooperativo.","merlin_differentiation":"Sentinel es fuente de datos. Merlin es la capa DQ operacional que lo complementa."},
      {"id":"C-PE-003","name":"Truora Peru","website_url":"https://www.truora.com","core_services":["KYC","AML","Validation"],"key_executives":{"ceo":{"name":"Daniel Bilbao","linkedin":"linkedin.com/in/daniel-bilbao-truora"}},"local_clients":["Fintechs peruanas","Apps gig economy"],"market_position":"KYC regional con presencia en Peru.","merlin_differentiation":"Truora es onboarding. Merlin es DQ del ciclo de vida del cliente en el CRM."}
    ],
    "competitive_landscape_summary": {"direct_competitors":["Truora"],"complementary_players":["Equifax/Infocorp","Sentinel"],"merlin_white_spaces":["DQ para microfinanzas (Cajas Municipales): segmento sin solucion DQ dedicada","Normalizacion DNI masiva para inclusion financiera","API enriquecimiento para Yape/Plin ecosistema billeteras digitales"],"threat_level":"MEDIO"}
  },
  'partner_scouting': {
    "meta": {"skill":"scout-partners","country":"PE","country_name":"Peru","generated_by":"agente-pe","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "partners": [
      {"id":"P-PE-001","partner_name":"Deloitte Peru","website_url":"https://www2.deloitte.com/pe/es.html","represented_brands":["Azure","AWS","SAP"],"target_segments_served":["Banca","Seguros","AFP","Gobierno"],"key_alliance_contact":{"role":"Socio Technology & Risk Advisory Peru","linkedin_search":"linkedin.com/search/results/people/?keywords=Deloitte+Peru+Socio+Data","engagement_model":"Co-sell + Implementation","alliance_tier":"TIER 1"},"partnership_value_proposition":"Deloitte Peru lidera Risk Advisory SBS. Canal natural para KYC/AML DQ en banca y AFP peruanos."},
      {"id":"P-PE-002","partner_name":"PwC Peru","website_url":"https://www.pwc.com/pe","represented_brands":["Azure","Salesforce","AWS"],"target_segments_served":["Banca","Seguros","AFP","Gobierno"],"key_alliance_contact":{"role":"Socio Digital & Technology Peru","linkedin_search":"linkedin.com/search/results/people/?keywords=PwC+Peru+Socio+Digital+Data","engagement_model":"Co-sell + Referral","alliance_tier":"TIER 1"},"partnership_value_proposition":"PwC Peru tiene practica de compliance SBS activa. Canal para Data Governance y KYC/AML en sector financiero peruano."},
      {"id":"P-PE-003","partner_name":"Indra Peru","website_url":"https://www.indracompany.com/es/pais/peru","represented_brands":["Azure","AWS","Oracle"],"target_segments_served":["Banca","Gobierno","Telecomunicaciones"],"key_alliance_contact":{"role":"Director Comercial Peru","linkedin_search":"linkedin.com/company/indra/people/?keywords=peru+director","engagement_model":"Integration Partner","alliance_tier":"TIER 2"},"partnership_value_proposition":"Indra tiene fuerte presencia en core bancario peruano y proyectos de modernizacion tecnologica. Canal para integrar Merlin en proyectos de transformacion bancaria."}
    ],
    "partner_strategy_summary": {"tier_1_immediate_targets":["Deloitte Peru","PwC Peru"],"tier_2_development":["Indra Peru"],"recommended_first_contact":["1. Deloitte PE - Risk Advisory SBS activo","2. PwC PE - compliance y DQ en banca y AFP"]}
  }
},

# ── ECUADOR ───────────────────────────────────────────────────────────────────
'ecuador': {
  'dir': 'ecuador', 'code': 'EC', 'name': 'Ecuador',
  'market_opportunity': {
    "meta": {"skill":"analyze-market-opportunity","country":"EC","country_name":"Ecuador","generated_by":"agente-ec","owner":"Fernando Deniard","generated_at":"2026-06-12","focus_verticals":["Sistema Financiero/Cooperativas","Retail Nacional","Logistica"]},
    "demographics": {"total_population":18200000,"population_source":"INEC proyeccion 2026","economic_active_population":8100000,"banked_population_pct":55,"digital_payment_accounts":9500000,"fintech_credit_users":1200000,"internet_penetration_pct":68,"smartphone_penetration_pct":62,"notes":"Ecuador tiene el sistema cooperativo de ahorro y credito mas grande de LATAM en relacion a su PIB. La regulacion de datos bajo la LOPDP (Ley Organica de Proteccion de Datos Personales 2021) crea demanda de calidad de datos."},
    "volume_targets": {
      "banking": {"entity_count":82,"data_density_score":"HIGH","regulator":"SB - Superintendencia de Bancos / SEPS (cooperativas)","key_pain_points":["KYC bajo resolucion SB y SEPS","Normalizacion cedula/RUC para onboarding","Deduplicacion cooperativas vs bancos","Compliance LOPDP en bases de datos"],"sources":["superbancos.gob.ec","seps.gob.ec"]},
      "fintech": {"entity_count":80,"data_density_score":"MEDIUM","regulator":"SB / SEPS / regulacion incipiente","key_pain_points":["KYC para nuevas fintechs bajo SB","Scoring alternativo inclusion financiera","LOPDP compliance","Validacion identidad biometrica"],"sources":["fintech.ec"]},
      "insurance": {"entity_count":42,"data_density_score":"MEDIUM","regulator":"Superintendencia de Companias, Valores y Seguros","key_pain_points":["Normalizacion datos asegurados","Segmentacion cartera","Onboarding digital"],"sources":["supercias.gob.ec"]}
    },
    "tam_estimation": {"total_addressable_companies":204,"average_deal_size_usd":{"enterprise_bank":55000,"mid_fintech":30000,"insurance_company":40000},"tam_usd_full_penetration":15710000,"sam_usd_30pct_reachable":4713000,"som_usd_year1_target_5pct":235650,"data_quality_market_global_cagr_pct":14.80,"latam_cloud_cagr_pct":14.0,"projected_tam_2031_usd":34000000,"sources":["Superintendencia de Bancos Ecuador","SEPS Estadisticas 2025"]}
  },
  'competitor_intelligence': {
    "meta": {"skill":"scout-competitors","country":"EC","country_name":"Ecuador","generated_by":"agente-ec","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "competitors": [
      {"id":"C-EC-001","name":"Equifax Ecuador / Bureau Crediticio","website_url":"https://www.equifax.com.ec","core_services":["Enrichment","Validation","KYC","Segmentation"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/equifax-ecuador"}},"local_clients":["Produbanco","Banco Pichincha","Banco Guayaquil","Cooperativas"],"market_position":"Unico bureau de credito formal en Ecuador. Monopolio de facto en datos crediticios.","merlin_differentiation":"Equifax ES la fuente unica de datos crediticios. Merlin aporta DQ operacional (normalizacion cedula, contactabilidad) que el bureau no cubre."},
      {"id":"C-EC-002","name":"Truora Ecuador","website_url":"https://www.truora.com","core_services":["KYC","AML","Validation"],"key_executives":{"ceo":{"name":"Daniel Bilbao","linkedin":"linkedin.com/in/daniel-bilbao-truora"}},"local_clients":["Fintechs ecuatorianas","Gig economy apps"],"market_position":"KYC regional con presencia incipiente en Ecuador.","merlin_differentiation":"Truora es onboarding. Merlin es DQ del ciclo de vida completo."}
    ],
    "competitive_landscape_summary": {"direct_competitors":[],"complementary_players":["Equifax Ecuador"],"merlin_white_spaces":["DQ para cooperativas de ahorro (segmento huerfano de solucion DQ dedicada)","Normalizacion masiva cedula/RUC para LOPDP compliance","API enriquecimiento para fintechs incipientes bajo SB"],"threat_level":"BAJO-MEDIO"}
  },
  'partner_scouting': {
    "meta": {"skill":"scout-partners","country":"EC","country_name":"Ecuador","generated_by":"agente-ec","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "partners": [
      {"id":"P-EC-001","partner_name":"Deloitte Ecuador","website_url":"https://www2.deloitte.com/ec/es.html","represented_brands":["Azure","AWS","SAP"],"target_segments_served":["Banca","Cooperativas","Gobierno","Seguros"],"key_alliance_contact":{"role":"Socio Risk Advisory Ecuador","linkedin_search":"linkedin.com/search/results/people/?keywords=Deloitte+Ecuador+Socio","engagement_model":"Co-sell + Implementation","alliance_tier":"TIER 1"},"partnership_value_proposition":"Deloitte Ecuador tiene practica activa en sector bancario y cooperativo. Canal para KYC/AML y LOPDP compliance con Merlin."},
      {"id":"P-EC-002","partner_name":"PwC Ecuador","website_url":"https://www.pwc.com/ec","represented_brands":["Azure","Salesforce"],"target_segments_served":["Banca","Seguros","Gobierno"],"key_alliance_contact":{"role":"Socio Digital & Advisory Ecuador","linkedin_search":"linkedin.com/search/results/people/?keywords=PwC+Ecuador+Socio","engagement_model":"Co-sell + Referral","alliance_tier":"TIER 1"},"partnership_value_proposition":"PwC Ecuador tiene practica de compliance activa. Canal para Data Governance en banca y cooperativas ecuatorianas."},
      {"id":"P-EC-003","partner_name":"Stefanini Ecuador","website_url":"https://stefanini.com/es/latam/ecuador","represented_brands":["AWS","Azure","SAP"],"target_segments_served":["Banca","Seguros","Gobierno","Retail"],"key_alliance_contact":{"role":"Country Manager Ecuador","linkedin_search":"linkedin.com/company/stefanini/people/?keywords=ecuador","engagement_model":"Integration Partner","alliance_tier":"TIER 2"},"partnership_value_proposition":"Stefanini es una de las mayores consultoras tech de LATAM con presencia en Ecuador. Canal para implementaciones de Data Quality en banca y sector publico."}
    ],
    "partner_strategy_summary": {"tier_1_immediate_targets":["Deloitte Ecuador","PwC Ecuador"],"tier_2_development":["Stefanini Ecuador"],"recommended_first_contact":["1. Deloitte EC - sector bancario y cooperativo","2. PwC EC - compliance LOPDP activo"]}
  }
},

# ── PARAGUAY ──────────────────────────────────────────────────────────────────
'paraguay': {
  'dir': 'paraguay', 'code': 'PY', 'name': 'Paraguay',
  'market_opportunity': {
    "meta": {"skill":"analyze-market-opportunity","country":"PY","country_name":"Paraguay","generated_by":"agente-py","owner":"Fernando Deniard","generated_at":"2026-06-12","focus_verticals":["Telecomunicaciones","Banca Retail","Logistica","Consumo Masivo"]},
    "demographics": {"total_population":7500000,"population_source":"DGEEC proyeccion 2026","economic_active_population":3600000,"banked_population_pct":45,"digital_payment_accounts":4200000,"fintech_credit_users":580000,"internet_penetration_pct":65,"smartphone_penetration_pct":60,"notes":"Paraguay tiene una de las economias de mayor crecimiento de LATAM (6-7% PIB). Hub de re-exportacion. El BCP impulsa activamente la inclusion financiera digital. Mercado emergente con bajo nivel de competencia en Data Quality."},
    "volume_targets": {
      "banking": {"entity_count":18,"data_density_score":"HIGH","regulator":"BCP - Banco Central del Paraguay","key_pain_points":["KYC/AML bajo resolucion BCP","Normalizacion cedula/RUC para onboarding","Inclusion financiera digital","Deteccion fraude transacciones electronicos"],"sources":["bcp.gov.py","asoban.org.py"]},
      "fintech": {"entity_count":50,"data_density_score":"MEDIUM","regulator":"BCP / regulacion incipiente","key_pain_points":["KYC para billeteras digitales (Tigo Money, Personal Pay)","Scoring alternativo para no bancarizados","PDPDP compliance","Validacion identidad"],"sources":["bcp.gov.py"]},
      "insurance": {"entity_count":30,"data_density_score":"MEDIUM","regulator":"SIS - Superintendencia de Seguros","key_pain_points":["Normalizacion datos asegurados","Inclusion seguros digitales","Segmentacion cartera"],"sources":["sis.gov.py"]}
    },
    "tam_estimation": {"total_addressable_companies":98,"average_deal_size_usd":{"enterprise_bank":45000,"mid_fintech":25000,"insurance_company":35000},"tam_usd_full_penetration":7110000,"sam_usd_30pct_reachable":2133000,"som_usd_year1_target_5pct":106650,"data_quality_market_global_cagr_pct":13.50,"latam_cloud_cagr_pct":13.0,"projected_tam_2031_usd":15000000,"sources":["BCP Estadisticas 2025","ASOBAN Paraguay"]}
  },
  'competitor_intelligence': {
    "meta": {"skill":"scout-competitors","country":"PY","country_name":"Paraguay","generated_by":"agente-py","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "competitors": [
      {"id":"C-PY-001","name":"Informconf","website_url":"https://www.informconf.com.py","core_services":["Enrichment","Validation","KYC","Segmentation"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/informconf"}},"local_clients":["Bancos paraguayos","Financieras","Cooperativas"],"market_position":"UNICO bureau de credito local en Paraguay. Monopolio de facto.","merlin_differentiation":"Informconf ES la fuente de datos crediticios. Merlin aporta DQ operacional (normalizacion de cedula paraguaya, contactabilidad) que el bureau no cubre."},
      {"id":"C-PY-002","name":"Equifax Paraguay","website_url":"https://www.equifax.com.py","core_services":["Enrichment","Validation","KYC"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/equifax"}},"local_clients":["Bancos privados paraguayos"],"market_position":"Segundo player, menor presencia que Informconf.","merlin_differentiation":"Equifax es fuente crediticia. Merlin aporta capa DQ operacional."}
    ],
    "competitive_landscape_summary": {"direct_competitors":[],"complementary_players":["Informconf","Equifax Paraguay"],"merlin_white_spaces":["Mercado practicamente sin competidores directos de Data Quality","Normalizacion de cedula paraguaya para inclusion financiera digital","DQ para billeteras digitales (Tigo Money lidera con 2M+ usuarios)"],"threat_level":"BAJO"}
  },
  'partner_scouting': {
    "meta": {"skill":"scout-partners","country":"PY","country_name":"Paraguay","generated_by":"agente-py","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "partners": [
      {"id":"P-PY-001","partner_name":"PwC Paraguay","website_url":"https://www.pwc.com/py","represented_brands":["Azure","AWS"],"target_segments_served":["Banca","Seguros","Gobierno"],"key_alliance_contact":{"role":"Socio Advisory Paraguay","linkedin_search":"linkedin.com/search/results/people/?keywords=PwC+Paraguay+Socio","engagement_model":"Co-sell + Referral","alliance_tier":"TIER 2"},"partnership_value_proposition":"PwC Paraguay tiene practica de compliance BCP. Canal para DQ y KYC/AML en banca paraguaya."},
      {"id":"P-PY-002","partner_name":"KPMG Paraguay","website_url":"https://home.kpmg/py","represented_brands":["Azure","AWS"],"target_segments_served":["Banca","Seguros","Gobierno"],"key_alliance_contact":{"role":"Socio Risk Advisory Paraguay","linkedin_search":"linkedin.com/search/results/people/?keywords=KPMG+Paraguay+Socio","engagement_model":"Co-sell + Referral","alliance_tier":"TIER 2"},"partnership_value_proposition":"KPMG Paraguay tiene practica de Risk Advisory con foco en banca. Canal complementario a PwC para sector financiero paraguayo."},
      {"id":"P-PY-003","partner_name":"Stefanini Paraguay","website_url":"https://stefanini.com/es/latam/paraguay","represented_brands":["AWS","Azure"],"target_segments_served":["Banca","Telecom","Retail"],"key_alliance_contact":{"role":"Country Manager Paraguay","linkedin_search":"linkedin.com/company/stefanini/people/?keywords=paraguay","engagement_model":"Integration Partner","alliance_tier":"TIER 3"},"partnership_value_proposition":"Stefanini tiene presencia en Paraguay para proyectos de outsourcing tech. Canal para implementaciones de Data Quality en banca y telecom."}
    ],
    "partner_strategy_summary": {"tier_1_immediate_targets":["PwC Paraguay"],"tier_2_development":["KPMG Paraguay","Stefanini Paraguay"],"recommended_first_contact":["1. PwC PY - canal mas estructurado, compliance BCP","2. KPMG PY - Risk Advisory banca"]}
  }
},

# ── URUGUAY ───────────────────────────────────────────────────────────────────
'uruguay': {
  'dir': 'uruguay', 'code': 'UY', 'name': 'Uruguay',
  'market_opportunity': {
    "meta": {"skill":"analyze-market-opportunity","country":"UY","country_name":"Uruguay","generated_by":"agente-uy","owner":"Fernando Deniard","generated_at":"2026-06-12","focus_verticals":["Tech Hubs","Fintechs de Exportacion","Seguros","Salud Mutual"]},
    "demographics": {"total_population":3540000,"population_source":"INE proyeccion 2026","economic_active_population":1750000,"banked_population_pct":78,"digital_payment_accounts":3200000,"fintech_credit_users":420000,"internet_penetration_pct":88,"smartphone_penetration_pct":82,"notes":"Uruguay es el hub tecnologico mas maduro de LATAM por habitante. AGESIC (Agencia de Gobierno Electronico y Sociedad de la Informacion) lidera la digitalizacion. La Ley 18.331 de proteccion de datos es la mas antigua de LATAM (2008). Zona Franca Tecnologica facilita exportacion de software."},
    "volume_targets": {
      "banking": {"entity_count":13,"data_density_score":"HIGH","regulator":"BCU - Banco Central del Uruguay","key_pain_points":["KYC/AML bajo SIPLAFT y BCU","Normalizacion CI/RUT para onboarding digital","Portabilidad financiera bajo regulacion BCU","Compliance Ley 18.331 datos personales"],"sources":["bcu.gub.uy","aba.com.uy"]},
      "fintech": {"entity_count":80,"data_density_score":"HIGH","regulator":"BCU / AGESIC / Ley 19.484","key_pain_points":["KYC para emisoras de dinero electronico","Compliance AGESIC datos personales","Scoring alternativo fintechs exportadoras","Validacion identidad digital Cédula.uy"],"sources":["agesic.gub.uy","lachambre.org.uy"]},
      "insurance": {"entity_count":25,"data_density_score":"MEDIUM","regulator":"BCU / BSE (monopolio estatal en algunos ramos)","key_pain_points":["Normalizacion datos asegurados","Segmentacion mutualistas/seguros","Onboarding digital polizas"],"sources":["bcu.gub.uy"]}
    },
    "tam_estimation": {"total_addressable_companies":118,"average_deal_size_usd":{"enterprise_bank":80000,"mid_fintech":55000,"insurance_company":50000},"tam_usd_full_penetration":13840000,"sam_usd_30pct_reachable":4152000,"som_usd_year1_target_5pct":207600,"data_quality_market_global_cagr_pct":14.20,"latam_cloud_cagr_pct":14.5,"projected_tam_2031_usd":30000000,"sources":["BCU Estadisticas 2025","AGESIC Informe Digital Uruguay 2025","CUTI Uruguay Software Report"]}
  },
  'competitor_intelligence': {
    "meta": {"skill":"scout-competitors","country":"UY","country_name":"Uruguay","generated_by":"agente-uy","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "competitors": [
      {"id":"C-UY-001","name":"Equifax Uruguay","website_url":"https://www.equifax.com.uy","core_services":["Enrichment","Validation","KYC","Segmentation"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/equifax-uruguay"}},"local_clients":["Banco Republica (BROU)","Itau Uruguay","HSBC Uruguay"],"market_position":"Unico bureau de credito relevante en Uruguay.","merlin_differentiation":"Equifax es fuente crediticia. Merlin aporta DQ operacional, normalizacion CI uruguaya y API tiempo real que el bureau no cubre."},
      {"id":"C-UY-002","name":"BEVSA","website_url":"https://www.bevsa.com.uy","core_services":["Validation","Normalization"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/bevsa"}},"local_clients":["Bancos uruguayos (interbancario)"],"market_position":"Sociedad de bolsa y procesadora de pagos interbancarios. No es DQ directamente.","merlin_differentiation":"BEVSA opera como infraestructura bancaria. Merlin opera a nivel de CRM y onboarding de cada entidad."},
      {"id":"C-UY-003","name":"Quanam Analytics","website_url":"https://quanam.com","core_services":["Enrichment","Segmentation","Normalization"],"key_executives":{"ceo":{"name":"A confirmar via LinkedIn","linkedin":"linkedin.com/company/quanam"}},"local_clients":["Empresas uruguayas","Bancos locales"],"market_position":"Consultora BI/analytics local con capacidades de data management. Competidor indirecto.","merlin_differentiation":"Quanam es consultora de implementacion. Merlin es producto SaaS especializado en DQ."}
    ],
    "competitive_landscape_summary": {"direct_competitors":["Quanam Analytics"],"complementary_players":["Equifax Uruguay","BEVSA"],"merlin_white_spaces":["DQ para fintechs de exportacion (Uruguay exporta software, fintechs necesitan DQ para operar en LATAM)","Normalizacion CI uruguaya para plataformas digitales","AGESIC compliance datos personales Ley 18.331"],"threat_level":"BAJO"}
  },
  'partner_scouting': {
    "meta": {"skill":"scout-partners","country":"UY","country_name":"Uruguay","generated_by":"agente-uy","owner":"Fernando Deniard","generated_at":"2026-06-12"},
    "partners": [
      {"id":"P-UY-001","partner_name":"Globant Uruguay","website_url":"https://www.globant.com","represented_brands":["AWS","GCP","Salesforce","Azure"],"target_segments_served":["Fintech","Banca digital","Tech exportadora","Retail"],"key_alliance_contact":{"role":"VP Alliances Uruguay / Studio Lead FS","linkedin_search":"linkedin.com/company/globant/people/?keywords=uruguay+alliances","engagement_model":"ISV Partner + Co-sell","alliance_tier":"TIER 1"},"partnership_value_proposition":"Globant tiene sede importante en Montevideo. Canal para llevar Merlin a las fintechs de exportacion y bancos digitales que operan desde Uruguay."},
      {"id":"P-UY-002","partner_name":"Deloitte Uruguay","website_url":"https://www2.deloitte.com/uy/es.html","represented_brands":["Azure","AWS","SAP"],"target_segments_served":["Banca","Seguros","Gobierno","AFP"],"key_alliance_contact":{"role":"Socio Risk Advisory Uruguay","linkedin_search":"linkedin.com/search/results/people/?keywords=Deloitte+Uruguay+Socio","engagement_model":"Co-sell + Implementation","alliance_tier":"TIER 1"},"partnership_value_proposition":"Deloitte Uruguay tiene practica activa en BCU compliance y sector bancario. Canal para KYC/AML DQ en banca uruguaya."},
      {"id":"P-UY-003","partner_name":"PwC Uruguay","website_url":"https://www.pwc.com/uy","represented_brands":["Azure","Salesforce"],"target_segments_served":["Banca","Seguros","Zona Franca"],"key_alliance_contact":{"role":"Socio Digital & Advisory Uruguay","linkedin_search":"linkedin.com/search/results/people/?keywords=PwC+Uruguay+Socio","engagement_model":"Co-sell + Referral","alliance_tier":"TIER 1"},"partnership_value_proposition":"PwC Uruguay tiene practica de Zona Franca y sector financiero. Canal para Data Quality en empresas tech exportadoras y banca uruguaya."},
      {"id":"P-UY-004","partner_name":"Quanam","website_url":"https://quanam.com","represented_brands":["Salesforce","AWS","MicroStrategy"],"target_segments_served":["Banca","Retail","Gobierno","Seguros"],"key_alliance_contact":{"role":"Director Comercial / Head of Alliances","linkedin_search":"linkedin.com/company/quanam/people/?keywords=director+alianzas","engagement_model":"Reseller + Integration","alliance_tier":"TIER 2"},"partnership_value_proposition":"Quanam es la mayor consultora BI/analytics nativa uruguaya. 300+ profesionales. Canal para llevar Merlin al mercado mid-market y PME uruguaya como extension de sus servicios de datos."}
    ],
    "partner_strategy_summary": {"tier_1_immediate_targets":["Globant Uruguay","Deloitte Uruguay","PwC Uruguay"],"tier_2_development":["Quanam"],"recommended_first_contact":["1. Globant UY - fintech exportacion, ISV program","2. Deloitte UY - BCU compliance, banca","3. Quanam - canal mid-market nativo uruguayo"]}
  }
}

} # end COUNTRIES

# ─────────────────────────────────────────────────────────────────────────────
# WRITE JSON FILES
# ─────────────────────────────────────────────────────────────────────────────

def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

for key, c in COUNTRIES.items():
    d = os.path.join(BASE, c['dir'])
    os.makedirs(d, exist_ok=True)
    write_json(os.path.join(d, 'market_opportunity.json'),    c['market_opportunity'])
    write_json(os.path.join(d, 'competitor_intelligence.json'), c['competitor_intelligence'])
    write_json(os.path.join(d, 'partner_scouting.json'),       c['partner_scouting'])
    print(f"  [OK] {c['name']}: JSON files written")

print("\nAll JSON files written.")

# ─────────────────────────────────────────────────────────────────────────────
# LOAD INTO merlin.db
# ─────────────────────────────────────────────────────────────────────────────

SERVICE_MAP = {
    'Data Enrichment':'Enrichment','Enrichment':'Enrichment',
    'Validation':'Validation','KYC':'KYC','AML':'AML',
    'Segmentation':'Segmentation','Prospecting':'Prospecting',
    'Normalization':'Normalization','Deduplication':'Deduplication',
}

con = sqlite3.connect(DB)
cur = con.cursor()

mi_total = ci_total = ps_total = 0

for key, c in COUNTRIES.items():
    name = c['name']
    mo   = c['market_opportunity']
    ci   = c['competitor_intelligence']
    ps   = c['partner_scouting']

    pop  = mo['demographics']['total_population']
    cagr = mo['tam_estimation']['data_quality_market_global_cagr_pct']
    vt   = mo['volume_targets']

    # ── market_intelligence ──
    mi_rows = []
    vert_map = [
        ('Banking',   'banking'),
        ('Fintech',   'fintech'),
        ('Insurance', 'insurance'),
    ]
    for label, key2 in vert_map:
        v = vt[key2]
        mi_rows.append((
            name, pop, label, v['entity_count'], v['data_density_score'], cagr,
            json.dumps({'regulator':v['regulator'],'key_pain_points':v['key_pain_points'],
                        'sources':v['sources']}, ensure_ascii=False),
            NOW
        ))

    cur.executemany('''
        INSERT INTO market_intelligence
          (country,current_population,industry_vertical,company_count_in_vertical,
           estimated_data_density_score,market_cagr_next_5_years,data_sources_json,updated_at)
        VALUES(?,?,?,?,?,?,?,?)
        ON CONFLICT(country,industry_vertical) DO UPDATE SET
          company_count_in_vertical=excluded.company_count_in_vertical,
          estimated_data_density_score=excluded.estimated_data_density_score,
          market_cagr_next_5_years=excluded.market_cagr_next_5_years,
          data_sources_json=excluded.data_sources_json,
          updated_at=excluded.updated_at
    ''', mi_rows)
    mi_total += len(mi_rows)

    # ── competitor_intelligence ──
    ci_rows = []
    for comp in ci['competitors']:
        svcs = ','.join(SERVICE_MAP[s] for s in comp['core_services'] if s in SERVICE_MAP)
        ci_rows.append((
            name, comp['name'], comp['website_url'], svcs,
            json.dumps(comp['key_executives'], ensure_ascii=False),
            json.dumps({'local_clients':comp['local_clients'],
                        'market_position':comp['market_position'],
                        'merlin_differentiation':comp['merlin_differentiation']}, ensure_ascii=False),
            NOW
        ))

    cur.executemany('''
        INSERT INTO competitor_intelligence
          (country,competitor_name,website_url,core_services,
           key_executives_json,local_clients_and_cases_json,updated_at)
        VALUES(?,?,?,?,?,?,?)
        ON CONFLICT(country,competitor_name) DO UPDATE SET
          website_url=excluded.website_url,
          core_services=excluded.core_services,
          key_executives_json=excluded.key_executives_json,
          local_clients_and_cases_json=excluded.local_clients_and_cases_json,
          updated_at=excluded.updated_at
    ''', ci_rows)
    ci_total += len(ci_rows)

    # ── partner_scouting ──
    ps_rows = []
    for p in ps['partners']:
        brands   = ', '.join(p['represented_brands'])
        segments = ', '.join(p['target_segments_served'])
        ps_rows.append((
            name, p['partner_name'], p['website_url'], brands, segments,
            json.dumps(p['key_alliance_contact'], ensure_ascii=False),
            p['partnership_value_proposition'],
            NOW
        ))

    cur.executemany('''
        INSERT INTO partner_scouting
          (country,partner_name,website_url,represented_brands,
           target_segments_served,key_alliance_contact_json,partnership_value_proposition,updated_at)
        VALUES(?,?,?,?,?,?,?,?)
        ON CONFLICT(country,partner_name) DO UPDATE SET
          website_url=excluded.website_url,
          represented_brands=excluded.represented_brands,
          target_segments_served=excluded.target_segments_served,
          key_alliance_contact_json=excluded.key_alliance_contact_json,
          partnership_value_proposition=excluded.partnership_value_proposition,
          updated_at=excluded.updated_at
    ''', ps_rows)
    ps_total += len(ps_rows)

    print(f"  [DB] {name}: {len(mi_rows)} market | {len(ci_rows)} competitors | {len(ps_rows)} partners")

con.commit()
con.close()

print(f"\nDone. Totals => market_intelligence:{mi_total} | competitor_intelligence:{ci_total} | partner_scouting:{ps_total}")
