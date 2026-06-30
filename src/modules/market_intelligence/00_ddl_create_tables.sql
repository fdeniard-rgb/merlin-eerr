-- ============================================================
-- Merlin Data Quality — LATAM Market Intelligence Module
-- DDL: Create Tables
-- Developed by Fernando Deniard
-- Schema ref: CLAUDE.md — Database Sync Mapping
-- ============================================================

CREATE DATABASE IF NOT EXISTS merlin_intelligence
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE merlin_intelligence;

-- -------------------------------------------------------
-- Table 1: market_intelligence
-- -------------------------------------------------------
CREATE TABLE IF NOT EXISTS market_intelligence (
  id                           INT            AUTO_INCREMENT PRIMARY KEY,
  country                      VARCHAR(50)    NOT NULL,
  current_population           BIGINT         NOT NULL,
  industry_vertical            VARCHAR(50)    NOT NULL,
  company_count_in_vertical    INT            NOT NULL,
  estimated_data_density_score ENUM('LOW','MEDIUM','HIGH','CRITICAL') NOT NULL,
  market_cagr_next_5_years     DECIMAL(5,2)   NOT NULL,
  data_sources_json            JSON           NOT NULL,
  updated_at                   TIMESTAMP      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_country_vertical (country, industry_vertical)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -------------------------------------------------------
-- Table 2: competitor_intelligence
-- -------------------------------------------------------
CREATE TABLE IF NOT EXISTS competitor_intelligence (
  id                           INT            AUTO_INCREMENT PRIMARY KEY,
  country                      VARCHAR(50)    NOT NULL,
  competitor_name              VARCHAR(100)   NOT NULL,
  website_url                  VARCHAR(255),
  core_services                SET(
                                 'Normalization',
                                 'Validation',
                                 'Enrichment',
                                 'Deduplication',
                                 'KYC',
                                 'AML',
                                 'Segmentation',
                                 'Prospecting'
                               ),
  key_executives_json          JSON,
  local_clients_and_cases_json JSON,
  updated_at                   TIMESTAMP      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_country_competitor (country, competitor_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -------------------------------------------------------
-- Table 3: partner_scouting
-- -------------------------------------------------------
CREATE TABLE IF NOT EXISTS partner_scouting (
  id                           INT            AUTO_INCREMENT PRIMARY KEY,
  country                      VARCHAR(50)    NOT NULL,
  partner_name                 VARCHAR(100)   NOT NULL,
  website_url                  VARCHAR(255),
  represented_brands           VARCHAR(255),
  target_segments_served       TEXT,
  key_alliance_contact_json    JSON,
  partnership_value_proposition TEXT,
  updated_at                   TIMESTAMP      DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_country_partner (country, partner_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
