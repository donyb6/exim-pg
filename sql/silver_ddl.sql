CREATE SCHEMA IF NOT EXISTS silver;

CREATE TABLE IF NOT EXISTS silver.naics_titles (
    naics_code TEXT PRIMARY KEY,
    naics_title TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS silver.policy_type_lookup (
    policy_type TEXT PRIMARY KEY,
    policy_type_description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS silver.name_mappings (
    column_name TEXT NOT NULL,
    raw_value TEXT NOT NULL,
    canonical_value TEXT NOT NULL,
    method TEXT NOT NULL,
    PRIMARY KEY (column_name, raw_value)
);

CREATE TABLE IF NOT EXISTS silver.exim_deals (
    unique_identifier TEXT PRIMARY KEY,
    fiscal_year INTEGER,
    deal_number TEXT,
    decision TEXT,
    decision_date DATE,
    effective_date DATE,
    expiration_date DATE,
    is_brokered BOOLEAN,
    is_deal_cancelled BOOLEAN,
    country TEXT,
    program TEXT,
    policy_type TEXT,
    decision_authority TEXT,
    naics_sic_code TEXT,
    product_description_raw TEXT,
    product_description TEXT,
    naics_match_status TEXT,
    term TEXT,
    primary_applicant_raw TEXT,
    primary_applicant TEXT,
    primary_lender_raw TEXT,
    primary_lender TEXT,
    primary_exporter_raw TEXT,
    primary_exporter TEXT,
    primary_exporter_city TEXT,
    primary_exporter_state_code TEXT,
    primary_exporter_state_name TEXT,
    primary_borrower_raw TEXT,
    primary_borrower TEXT,
    primary_source_of_repayment_raw TEXT,
    primary_source_of_repayment TEXT,
    is_wc_delegated_authority BOOLEAN,
    approved_declined_amount NUMERIC(18,2),
    disbursed_shipped_amount NUMERIC(18,2),
    undisbursed_exposure_amount NUMERIC(18,2),
    outstanding_exposure_amount NUMERIC(18,2),
    small_business_authorized_amount NUMERIC(18,2),
    woman_owned_authorized_amount NUMERIC(18,2),
    minority_owned_authorized_amount NUMERIC(18,2),
    loan_interest_rate NUMERIC(6,3),
    is_multiyear_wc_extension BOOLEAN,
    loaded_at TIMESTAMP DEFAULT NOW()
);
