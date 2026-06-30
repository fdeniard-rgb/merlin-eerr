"""
Merlin Data Quality — LATAM Verticals Expansion
Adds Insurtech, Logistics, Health, Retail, Telecom for all 9 countries.
Developed by Fernando Deniard
"""
import sqlite3, json, os
from datetime import datetime

NOW = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
BASE = os.path.dirname(__file__)
DB   = os.path.join(BASE, '..', '..', '..', 'datos', 'merlin.db')

POPULATIONS = {
    'Argentina': 46654581, 'Mexico': 130861000, 'Brazil': 215300000,
    'Colombia': 52215503, 'Chile': 19629590,    'Peru': 33726000,
    'Ecuador': 18001000,  'Paraguay': 7353038,  'Uruguay': 3540000,
}

# ─────────────────────────────────────────────────────────────────────────────
# EXPANSION DATA: 5 new verticals × 9 countries
# Format per vertical: [entity_count, density, cagr_pct, avg_deal_usd, regulator, [pain_points]]
# ─────────────────────────────────────────────────────────────────────────────
EXPANSION = {

'Argentina': {
    'Insurtech': [45, 'HIGH', 22.10, 24500,
        'SSN - Superintendencia de Seguros de la Nacion',
        ['Validacion de datos de asegurados digitales',
         'Deteccion fraude en alta de polizas via app',
         'KYC digital para alta sin agente presencial']],
    'Logistics': [380, 'HIGH', 19.40, 42000,
        'AFIP / CAME - Camara Argentina de Mediana Empresa',
        ['Normalizacion de direcciones para last-mile delivery',
         'Validacion de datos de destinatarios en e-commerce',
         'Deduplicacion de clientes en plataformas de envios']],
    'Health': [280, 'HIGH', 17.30, 52000,
        'SSSalud / ANMAT - Superintendencia de Servicios de Salud',
        ['Normalizacion de datos de afiliados en obras sociales y prepagas',
         'Deduplicacion de pacientes entre prestadores de red',
         'Validacion de contactabilidad para gestion de cartera medica']],
    'Retail': [280, 'HIGH', 18.50, 50000,
        'Camara Argentina de Comercio / INDEC',
        ['Deduplicacion de base de clientes en programas de fidelizacion',
         'Normalizacion postal para e-commerce y logistica',
         'Enriquecimiento de perfiles para segmentacion omnicanal']],
    'Telecom': [8, 'CRITICAL', 14.20, 180000,
        'ENACOM - Ente Nacional de Comunicaciones',
        ['Normalizacion masiva de datos de suscriptores (Claro/Movistar/Personal)',
         'Deduplicacion entre productos movil/fija/datos',
         'KYC para alta digital de lineas prepago']],
},

'Mexico': {
    'Insurtech': [65, 'HIGH', 24.30, 34000,
        'CNSF - Comision Nacional de Seguros y Fianzas',
        ['KYC digital para alta de polizas sin agente',
         'Validacion de RFC/CURP en onboarding insurtech',
         'Deteccion fraude en siniestros digitales']],
    'Logistics': [520, 'CRITICAL', 21.50, 55000,
        'SCT / CANACAR - Camara Nacional del Autotransporte de Carga',
        ['Normalizacion de CP y colonias para last-mile en 2.000+ ciudades',
         'Validacion de RFC de transportistas para cumplimiento fiscal SAT',
         'Deduplicacion de clientes en plataformas 3PL y e-commerce']],
    'Health': [480, 'HIGH', 18.20, 65000,
        'COFEPRIS / Secretaria de Salud / IMSS privados',
        ['Normalizacion de datos de derechohabientes en seguros medicos privados',
         'Deduplicacion de pacientes en sistemas HIS hospitalarios',
         'Validacion CURP/RFC para seguros medicos digitales']],
    'Retail': [580, 'CRITICAL', 20.10, 62000,
        'ANTAD - Asociacion Nacional de Tiendas de Autoservicio y Departamentales',
        ['Deduplicacion de programas de fidelizacion con millones de usuarios',
         'Normalizacion de datos para estrategia omnicanal',
         'Enriquecimiento para cross-sell y segmentacion avanzada']],
    'Telecom': [8, 'CRITICAL', 15.40, 210000,
        'IFT - Instituto Federal de Telecomunicaciones',
        ['Normalizacion masiva de datos de suscriptores (Telcel: 94M lineas)',
         'KYC digital para alta prepago bajo regulacion IFT',
         'Deduplicacion entre productos y regiones geograficas']],
},

'Brazil': {
    'Insurtech': [95, 'CRITICAL', 26.40, 38000,
        'SUSEP - Superintendencia de Seguros Privados / CNSP',
        ['Compliance LGPD en datos sensiveis de asegurados digitales',
         'KYC/AML para insurtechs bajo sandbox regulatorio SUSEP',
         'Validacion de CPF/CNPJ en onboarding digital de polizas']],
    'Logistics': [820, 'CRITICAL', 22.30, 58000,
        'ANTT / ABEOC - Associacao Brasileira de Empresas de E-Commerce',
        ['Normalizacion de CEP para last-mile en 5.570 municipios brasileros',
         'LGPD compliance en datos de destinatarios de envios',
         'Deduplicacion de bases de clientes post-M&A logistico']],
    'Health': [780, 'CRITICAL', 20.50, 68000,
        'ANS - Agencia Nacional de Saude Suplementar / CFM',
        ['LGPD compliance para dados sensiveis de saude (categoria especial)',
         'Deduplicacao de beneficiarios entre operadoras com portabilidade',
         'Normalizacao de CPF para portabilidade de planos e validacao ANS']],
    'Retail': [850, 'CRITICAL', 21.30, 65000,
        'ABRAS - Associacao Brasileira de Supermercados / SBVC',
        ['Deduplicacao de base de clientes fidelizacao (100M+ registros)',
         'LGPD compliance obrigatorio para uso de dados em CRM e marketing',
         'Normalizacao postal para e-commerce no mercado maior de LATAM']],
    'Telecom': [18, 'CRITICAL', 16.20, 220000,
        'ANATEL - Agencia Nacional de Telecomunicacoes',
        ['Normalizacao de dados de 250M+ linhas moveis ativas',
         'KYC digital para pre-pago sob resolucao ANATEL 740',
         'LGPD compliance para base de assinantes e dados de navegacao']],
},

'Colombia': {
    'Insurtech': [28, 'MEDIUM', 21.20, 28000,
        'SFC - Superintendencia Financiera de Colombia',
        ['KYC digital para insurtechs bajo sandbox SFC',
         'Validacion de cedula y datos en onboarding digital',
         'Deteccion fraude en siniestros digitales']],
    'Logistics': [350, 'HIGH', 20.40, 44000,
        'MinTransporte Colombia / Colfecar',
        ['Normalizacion de datos de clientes para last-mile en ciudades principales',
         'Validacion NIT/cedula de transportistas para compliance tributario',
         'Deduplicacion de bases para e-commerce en crecimiento']],
    'Health': [380, 'CRITICAL', 17.10, 55000,
        'Supersalud - Superintendencia Nacional de Salud',
        ['Normalizacion de datos de afiliados EPS (50M+ personas afiliadas)',
         'Ley 1581 compliance para tratamiento de datos sensibles de salud',
         'Deduplicacion de pacientes entre IPS de la red prestadora']],
    'Retail': [280, 'HIGH', 18.30, 48000,
        'FENALCO - Federacion Nacional de Comerciantes de Colombia',
        ['Deduplicacion de programas de fidelizacion retail',
         'Normalizacion de datos para estrategia omnicanal',
         'Enriquecimiento para segmentacion y personalizacion']],
    'Telecom': [5, 'HIGH', 14.10, 175000,
        'CRC - Comision de Regulacion de Comunicaciones',
        ['Normalizacion de datos de 73M+ lineas moviles',
         'KYC para alta digital bajo regulacion CRC',
         'Deduplicacion entre productos movil/fija/datos']],
},

'Chile': {
    'Insurtech': [32, 'HIGH', 23.10, 30000,
        'CMF - Comision para el Mercado Financiero',
        ['KYC digital para insurtechs bajo sandbox CMF',
         'Validacion de RUT en onboarding de polizas digitales',
         'Deteccion fraude en alta digital de seguros']],
    'Logistics': [240, 'HIGH', 19.20, 48000,
        'MTT / Camara de Comercio de Santiago',
        ['Normalizacion de datos para last-mile en 346 comunas',
         'Deduplicacion de clientes e-commerce (mayor penetracion de LATAM)',
         'Validacion RUT para facturacion electronica SII']],
    'Health': [200, 'HIGH', 16.40, 58000,
        'SIS - Superintendencia de Salud / CMF para seguros complementarios',
        ['Normalizacion de datos de afiliados isapres (3.5M beneficiarios)',
         'Deduplicacion de pacientes entre prestadores de la red',
         'Validacion RUT para prestaciones medicas digitales y boleta electronica']],
    'Retail': [200, 'HIGH', 19.10, 55000,
        'CNC - Camara Nacional de Comercio, Servicios y Turismo de Chile',
        ['Deduplicacion de programas Falabella/Cencosud (15M+ clientes activos)',
         'Normalizacion para estrategia omnicanal',
         'Enriquecimiento para segmentacion avanzada']],
    'Telecom': [5, 'HIGH', 13.30, 175000,
        'SUBTEL - Subsecretaria de Telecomunicaciones',
        ['Normalizacion de datos de 27M+ lineas moviles activas',
         'KYC digital para alta de servicios moviles y fibra',
         'Deduplicacion entre productos y regiones']],
},

'Peru': {
    'Insurtech': [22, 'MEDIUM', 20.10, 22000,
        'SBS - Superintendencia de Banca, Seguros y AFP',
        ['KYC digital para insurtechs emergentes bajo SBS',
         'Validacion de DNI en onboarding digital de polizas',
         'Deteccion fraude en siniestros digitales']],
    'Logistics': [230, 'HIGH', 19.30, 38000,
        'MTC / SUTRAN - Supertendencia de Transporte Terrestre',
        ['Normalizacion de datos para last-mile en Lima y ciudades principales',
         'Deduplicacion de clientes en e-commerce de crecimiento acelerado',
         'Validacion DNI para servicios de delivery y logistica']],
    'Health': [260, 'HIGH', 15.40, 48000,
        'SIS / SUSALUD - Superintendencia Nacional de Salud',
        ['Normalizacion de datos de asegurados SIS privado y EPS',
         'Deduplicacion de pacientes entre prestadores privados',
         'Validacion DNI para prestaciones medicas digitales']],
    'Retail': [200, 'MEDIUM', 17.20, 42000,
        'CCL - Camara de Comercio de Lima / CCEX',
        ['Deduplicacion de bases de fidelizacion retail',
         'Normalizacion postal para e-commerce en expansion',
         'Enriquecimiento para segmentacion de clientes']],
    'Telecom': [5, 'HIGH', 12.40, 145000,
        'MTC / OSIPTEL - Organismo Supervisor de Telecomunicaciones',
        ['Normalizacion de datos de 43M+ lineas moviles activas',
         'KYC digital para alta prepago bajo normativa OSIPTEL',
         'Deduplicacion entre productos y portabilidad numerica']],
},

'Ecuador': {
    'Insurtech': [12, 'MEDIUM', 18.20, 20000,
        'SCVS - Superintendencia de Companias, Valores y Seguros',
        ['KYC digital para insurtechs emergentes',
         'Validacion de cedula en onboarding digital',
         'Deteccion fraude en siniestros']],
    'Logistics': [110, 'MEDIUM', 18.40, 36000,
        'Ministerio de Transporte y Obras Publicas del Ecuador',
        ['Normalizacion de datos para delivery urbano (Quito/Guayaquil)',
         'Deduplicacion de clientes e-commerce',
         'Validacion cedula para servicios logisticos y RISE']],
    'Health': [150, 'MEDIUM', 14.20, 44000,
        'IESS / Ministerio de Salud Publica del Ecuador',
        ['Normalizacion de datos de afiliados IESS complementario y privado',
         'Deduplicacion de pacientes entre prestadores privados',
         'Validacion cedula para prestaciones digitales y teleconsulta']],
    'Retail': [90, 'MEDIUM', 16.10, 38000,
        'Camara de Comercio de Quito / Camara de Comercio de Guayaquil',
        ['Deduplicacion de programas de fidelizacion',
         'Normalizacion de datos para e-commerce en crecimiento',
         'Enriquecimiento basico para segmentacion']],
    'Telecom': [4, 'MEDIUM', 12.10, 130000,
        'ARCOTEL - Agencia de Regulacion y Control de Telecomunicaciones',
        ['Normalizacion de datos de suscriptores (CNT dominante)',
         'KYC para alta digital de servicios moviles y fija',
         'Deduplicacion entre productos y portabilidad']],
},

'Paraguay': {
    'Insurtech': [8, 'LOW', 16.40, 18000,
        'SIS - Superintendencia de Seguros del BCP',
        ['KYC digital incipiente para nuevos modelos de seguro',
         'Validacion de cedula en onboarding digital basico',
         'Deteccion fraude en polizas SOAT y autos']],
    'Logistics': [75, 'MEDIUM', 17.30, 33000,
        'MITIC / Viceministerio de Comercio e Industria',
        ['Normalizacion de datos para delivery en Asuncion y ciudades',
         'Deduplicacion de clientes en e-commerce local en crecimiento',
         'Validacion cedula para servicios de envios']],
    'Health': [55, 'MEDIUM', 13.10, 40000,
        'MSP - Ministerio de Salud Publica / IPS Privado',
        ['Normalizacion de datos de afiliados IPS privado y seguros medicos',
         'Deduplicacion de pacientes entre prestadores',
         'Validacion cedula para prestaciones medicas']],
    'Retail': [60, 'MEDIUM', 15.20, 35000,
        'CAP - Camara de Comercio y Servicios de Paraguay',
        ['Deduplicacion de bases de clientes en retail',
         'Normalizacion de datos para e-commerce incipiente',
         'Enriquecimiento basico de datos de clientes']],
    'Telecom': [4, 'MEDIUM', 11.30, 125000,
        'CONATEL - Comision Nacional de Telecomunicaciones',
        ['Normalizacion de datos de suscriptores (Tigo/Claro/Personal)',
         'KYC digital basico para alta de lineas',
         'Deduplicacion entre productos movil y datos']],
},

'Uruguay': {
    'Insurtech': [18, 'HIGH', 20.40, 22000,
        'BCU - Banco Central del Uruguay / Seguros BSE',
        ['KYC digital para insurtechs del hub tecnologico de Montevideo',
         'Validacion de cedula en onboarding digital de polizas',
         'Compliance Ley 18.331 para datos de asegurados']],
    'Logistics': [80, 'HIGH', 17.50, 36000,
        'MTOP / CIU - Camara de Industrias del Uruguay',
        ['Normalizacion de datos para last-mile en Montevideo e interior',
         'Deduplicacion de clientes e-commerce',
         'Validacion cedula para servicios logisticos y DGI']],
    'Health': [70, 'HIGH', 15.10, 45000,
        'MSP / JUNASA - Junta Nacional de Salud',
        ['Normalizacion de datos de afiliados mutuales (90% de la poblacion cubierta)',
         'Deduplicacion entre prestadores IAMC y seguros complementarios',
         'Compliance Ley 18.331 para datos sensibles de salud']],
    'Retail': [75, 'HIGH', 16.30, 42000,
        'CNCS - Camara Nacional de Comercio y Servicios del Uruguay',
        ['Deduplicacion de bases de clientes en programas de fidelizacion',
         'Normalizacion para e-commerce y omnicanal',
         'Enriquecimiento para segmentacion de mercado pequeno y preciso']],
    'Telecom': [4, 'HIGH', 12.20, 140000,
        'URSEC - Unidad Reguladora de Servicios de Comunicaciones',
        ['Normalizacion de datos de suscriptores (Antel estatal dominante)',
         'KYC digital para alta de servicios fibra y movil',
         'Compliance Ley 18.331 para datos personales de clientes']],
},

}

# ─────────────────────────────────────────────────────────────────────────────
# LOAD INTO merlin.db
# ─────────────────────────────────────────────────────────────────────────────
def seed():
    conn = sqlite3.connect(DB)
    cur  = conn.cursor()
    inserted = 0
    updated  = 0

    for country, verticals in EXPANSION.items():
        pop = POPULATIONS[country]
        for vertical, (count, density, cagr, avg_deal, regulator, pain_points) in verticals.items():
            sources = json.dumps({
                "regulator": regulator,
                "avg_deal_size_usd": avg_deal,
                "key_pain_points": pain_points,
                "sources": ["agent-generated", "merlin-latam-expansion-2026"]
            })
            cur.execute('''
                INSERT INTO market_intelligence
                  (country, current_population, industry_vertical,
                   company_count_in_vertical, estimated_data_density_score,
                   market_cagr_next_5_years, data_sources_json, updated_at)
                VALUES (?,?,?,?,?,?,?,?)
                ON CONFLICT(country, industry_vertical) DO UPDATE SET
                  current_population=excluded.current_population,
                  company_count_in_vertical=excluded.company_count_in_vertical,
                  estimated_data_density_score=excluded.estimated_data_density_score,
                  market_cagr_next_5_years=excluded.market_cagr_next_5_years,
                  data_sources_json=excluded.data_sources_json,
                  updated_at=excluded.updated_at
            ''', (country, pop, vertical, count, density, cagr, sources, NOW))
            if cur.rowcount == 1:
                inserted += 1
            else:
                updated += 1

    conn.commit()
    conn.close()
    total = sum(len(v) for v in EXPANSION.values())
    print(f'[OK] Expansion seed complete: {inserted} inserted, {updated} updated ({total} records total)')
    print(f'     Countries: {len(EXPANSION)} | Verticals per country: 5 new (Insurtech, Logistics, Health, Retail, Telecom)')

    # Print verification
    conn2 = sqlite3.connect(DB)
    cur2  = conn2.cursor()
    cur2.execute('SELECT country, COUNT(*) as cnt FROM market_intelligence GROUP BY country ORDER BY country')
    rows = cur2.fetchall()
    conn2.close()
    print('\n[Verification] market_intelligence rows per country:')
    for country, cnt in rows:
        print(f'  {country}: {cnt} verticals')

if __name__ == '__main__':
    seed()
