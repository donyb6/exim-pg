CREATE SCHEMA IF NOT EXISTS gold;

CREATE TABLE gold.dim_date (
    date_key INTEGER PRIMARY KEY,
    full_date DATE NOT NULL UNIQUE,
    calendar_year INTEGER NOT NULL,
    calendar_month INTEGER NOT NULL,
    month_name TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    fiscal_quarter INTEGER NOT NULL
);

CREATE TABLE gold.dim_country (
    country_key INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    country_name TEXT NOT NULL UNIQUE,
    echarts_name TEXT
);

CREATE TABLE gold.dim_program (
    program_key INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    program TEXT NOT NULL,
    term TEXT NOT NULL,
    policy_type TEXT NOT NULL,
    policy_type_description TEXT NOT NULL,
    UNIQUE (program, term, policy_type)
);

CREATE TABLE gold.dim_product (
    product_key INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    naics_sic_code TEXT NOT NULL,
    product_description TEXT NOT NULL,
    naics_match_status TEXT NOT NULL,
    UNIQUE (naics_sic_code, product_description, naics_match_status)
);

CREATE TABLE gold.dim_company (
    company_key INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    company_name TEXT NOT NULL UNIQUE
);

CREATE TABLE gold.dim_exporter_location (
    location_key INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    city TEXT NOT NULL,
    state_code TEXT NOT NULL,
    state_name TEXT NOT NULL,
    UNIQUE (city, state_code, state_name)
);

CREATE TABLE gold.fact_deal (
    unique_identifier TEXT PRIMARY KEY,
    deal_number TEXT,
    date_key INTEGER REFERENCES gold.dim_date (date_key),
    country_key INTEGER REFERENCES gold.dim_country (country_key),
    program_key INTEGER REFERENCES gold.dim_program (program_key),
    product_key INTEGER REFERENCES gold.dim_product (product_key),
    location_key INTEGER REFERENCES gold.dim_exporter_location (location_key),
    lender_key INTEGER REFERENCES gold.dim_company (company_key),
    applicant_key INTEGER REFERENCES gold.dim_company (company_key),
    exporter_key INTEGER REFERENCES gold.dim_company (company_key),
    borrower_key INTEGER REFERENCES gold.dim_company (company_key),
    decision TEXT,
    decision_authority TEXT,
    effective_date DATE,
    expiration_date DATE,
    is_approved BOOLEAN,
    is_deal_cancelled BOOLEAN,
    is_brokered BOOLEAN,
    is_wc_delegated_authority BOOLEAN,
    is_multiyear_wc_extension BOOLEAN,
    approved_declined_amount NUMERIC(18,2),
    disbursed_shipped_amount NUMERIC(18,2),
    undisbursed_exposure_amount NUMERIC(18,2),
    outstanding_exposure_amount NUMERIC(18,2),
    small_business_authorized_amount NUMERIC(18,2),
    woman_owned_authorized_amount NUMERIC(18,2),
    minority_owned_authorized_amount NUMERIC(18,2),
    loan_interest_rate NUMERIC(6,3)
);

CREATE INDEX idx_fact_deal_date ON gold.fact_deal (date_key);
CREATE INDEX idx_fact_deal_country ON gold.fact_deal (country_key);
CREATE INDEX idx_fact_deal_program ON gold.fact_deal (program_key);
CREATE INDEX idx_fact_deal_product ON gold.fact_deal (product_key);
CREATE INDEX idx_fact_deal_lender ON gold.fact_deal (lender_key);
CREATE INDEX idx_fact_deal_applicant ON gold.fact_deal (applicant_key);
CREATE INDEX idx_fact_deal_exporter ON gold.fact_deal (exporter_key);
CREATE INDEX idx_fact_deal_borrower ON gold.fact_deal (borrower_key);


CREATE VIEW gold.v_company_roles AS
SELECT lender_key AS company_key, 'Lender' AS role, unique_identifier FROM gold.fact_deal WHERE lender_key IS NOT NULL
UNION ALL
SELECT applicant_key, 'Applicant', unique_identifier FROM gold.fact_deal WHERE applicant_key IS NOT NULL
UNION ALL
SELECT exporter_key, 'Exporter', unique_identifier FROM gold.fact_deal WHERE exporter_key IS NOT NULL
UNION ALL
SELECT borrower_key, 'Borrower', unique_identifier FROM gold.fact_deal WHERE borrower_key IS NOT NULL;



CREATE VIEW gold.v_deal_base AS
SELECT
    f.*,
    dd.fiscal_year,
    p.program,
    p.term,
    p.policy_type,
    c.country_name,
    c.echarts_name,
    loc.state_code,
    loc.state_name,
    pr.naics_sic_code,
    pr.product_description,
    (f.is_approved AND NOT COALESCE(f.is_deal_cancelled, FALSE)) AS is_active
FROM gold.fact_deal f
LEFT JOIN gold.dim_date dd ON dd.date_key = f.date_key
LEFT JOIN gold.dim_program p ON p.program_key = f.program_key
LEFT JOIN gold.dim_country c ON c.country_key = f.country_key
LEFT JOIN gold.dim_exporter_location loc ON loc.location_key = f.location_key
LEFT JOIN gold.dim_product pr ON pr.product_key = f.product_key;

-- overview
CREATE VIEW gold.v_overview_kpis AS
SELECT
    fiscal_year,
    COUNT(*) AS deals_total,
    COUNT(*) FILTER (WHERE is_active) AS deals_approved,
    COUNT(*) FILTER (WHERE decision = 'Declined') AS deals_declined,
    COUNT(*) FILTER (WHERE is_approved AND is_deal_cancelled) AS deals_cancelled,
    COALESCE(SUM(approved_declined_amount) FILTER (WHERE is_active), 0) AS approved_amount,
    COALESCE(SUM(disbursed_shipped_amount) FILTER (WHERE is_active), 0) AS disbursed_amount,
    COALESCE(SUM(undisbursed_exposure_amount) FILTER (WHERE is_active), 0) AS undisbursed_amount,
    COALESCE(SUM(outstanding_exposure_amount) FILTER (WHERE is_active), 0) AS outstanding_amount,
    COALESCE(SUM(small_business_authorized_amount) FILTER (WHERE is_active), 0) AS small_business_amount,
    COALESCE(SUM(woman_owned_authorized_amount) FILTER (WHERE is_active), 0) AS woman_owned_amount,
    COALESCE(SUM(minority_owned_authorized_amount) FILTER (WHERE is_active), 0) AS minority_owned_amount
FROM gold.v_deal_base
WHERE fiscal_year IS NOT NULL
GROUP BY fiscal_year;

CREATE VIEW gold.v_overview_program AS
SELECT
    fiscal_year,
    program,
    COUNT(*) AS deals_total,
    COUNT(*) FILTER (WHERE is_active) AS deals_approved,
    COUNT(*) FILTER (WHERE decision = 'Declined') AS deals_declined,
    COUNT(*) FILTER (WHERE is_approved AND is_deal_cancelled) AS deals_cancelled,
    COALESCE(SUM(approved_declined_amount) FILTER (WHERE is_active), 0) AS approved_amount,
    COALESCE(SUM(disbursed_shipped_amount) FILTER (WHERE is_active), 0) AS disbursed_amount,
    COALESCE(SUM(undisbursed_exposure_amount) FILTER (WHERE is_active), 0) AS undisbursed_amount,
    COALESCE(SUM(outstanding_exposure_amount) FILTER (WHERE is_active), 0) AS outstanding_amount,
    COALESCE(SUM(small_business_authorized_amount) FILTER (WHERE is_active), 0) AS small_business_amount,
    COALESCE(SUM(woman_owned_authorized_amount) FILTER (WHERE is_active), 0) AS woman_owned_amount,
    COALESCE(SUM(minority_owned_authorized_amount) FILTER (WHERE is_active), 0) AS minority_owned_amount
FROM gold.v_deal_base
WHERE fiscal_year IS NOT NULL
GROUP BY fiscal_year, program;

CREATE VIEW gold.v_year_program AS
SELECT
    fiscal_year,
    program,
    COUNT(*) FILTER (WHERE is_active) AS deals_approved,
    COALESCE(SUM(approved_declined_amount) FILTER (WHERE is_active), 0) AS approved_amount
FROM gold.v_deal_base
WHERE fiscal_year IS NOT NULL
GROUP BY fiscal_year, program;

-- programs and decisions
CREATE VIEW gold.v_program_detail AS
SELECT
    fiscal_year,
    program,
    term,
    policy_type,
    COALESCE(decision_authority, 'Unknown') AS decision_authority,
    COUNT(*) FILTER (WHERE is_active) AS deals_approved,
    COUNT(*) FILTER (WHERE decision = 'Declined') AS deals_declined,
    COUNT(*) FILTER (WHERE is_approved AND is_deal_cancelled) AS deals_cancelled,
    COALESCE(SUM(approved_declined_amount) FILTER (WHERE is_active), 0) AS approved_amount,
    COALESCE(SUM(approved_declined_amount) FILTER (WHERE decision = 'Declined'), 0) AS declined_amount
FROM gold.v_deal_base
WHERE fiscal_year IS NOT NULL
GROUP BY fiscal_year, program, term, policy_type, COALESCE(decision_authority, 'Unknown');

-- markets
CREATE VIEW gold.v_country AS
SELECT
    fiscal_year,
    country_name,
    MAX(echarts_name) AS echarts_name,
    COUNT(*) FILTER (WHERE is_active) AS deals_approved,
    COALESCE(SUM(approved_declined_amount) FILTER (WHERE is_active), 0) AS approved_amount,
    COALESCE(SUM(disbursed_shipped_amount) FILTER (WHERE is_active), 0) AS disbursed_amount,
    COALESCE(SUM(outstanding_exposure_amount) FILTER (WHERE is_active), 0) AS outstanding_amount
FROM gold.v_deal_base
WHERE fiscal_year IS NOT NULL
GROUP BY fiscal_year, country_name;

-- exporters and industries
CREATE VIEW gold.v_state AS
SELECT
    fiscal_year,
    state_code,
    state_name,
    COUNT(*) FILTER (WHERE is_active) AS deals_approved,
    COALESCE(SUM(approved_declined_amount) FILTER (WHERE is_active), 0) AS approved_amount,
    COALESCE(SUM(small_business_authorized_amount) FILTER (WHERE is_active), 0) AS small_business_amount,
    COALESCE(SUM(woman_owned_authorized_amount) FILTER (WHERE is_active), 0) AS woman_owned_amount,
    COALESCE(SUM(minority_owned_authorized_amount) FILTER (WHERE is_active), 0) AS minority_owned_amount
FROM gold.v_deal_base
WHERE fiscal_year IS NOT NULL
GROUP BY fiscal_year, state_code, state_name;

CREATE VIEW gold.v_industry AS
SELECT
    fiscal_year,
    naics_sic_code,
    product_description,
    COUNT(*) FILTER (WHERE is_active) AS deals_approved,
    COALESCE(SUM(approved_declined_amount) FILTER (WHERE is_active), 0) AS approved_amount
FROM gold.v_deal_base
WHERE fiscal_year IS NOT NULL
GROUP BY fiscal_year, naics_sic_code, product_description;

-- lenders and borrowers
CREATE VIEW gold.v_company_summary AS
SELECT
    c.company_key,
    c.company_name,
    COUNT(*) FILTER (WHERE r.role = 'Lender') AS deals_as_lender,
    COUNT(*) FILTER (WHERE r.role = 'Applicant') AS deals_as_applicant,
    COUNT(*) FILTER (WHERE r.role = 'Exporter') AS deals_as_exporter,
    COUNT(*) FILTER (WHERE r.role = 'Borrower') AS deals_as_borrower,
    COALESCE(SUM(b.approved_declined_amount) FILTER (WHERE r.role = 'Lender' AND b.is_active), 0) AS approved_amount_as_lender,
    COALESCE(SUM(b.approved_declined_amount) FILTER (WHERE r.role = 'Exporter' AND b.is_active), 0) AS approved_amount_as_exporter,
    COALESCE(SUM(b.approved_declined_amount) FILTER (WHERE r.role = 'Borrower' AND b.is_active), 0) AS approved_amount_as_borrower,
    MIN(b.fiscal_year) AS first_fiscal_year,
    MAX(b.fiscal_year) AS last_fiscal_year
FROM gold.dim_company c
JOIN gold.v_company_roles r ON r.company_key = c.company_key
JOIN gold.v_deal_base b ON b.unique_identifier = r.unique_identifier
GROUP BY c.company_key, c.company_name;

-- exposure
CREATE VIEW gold.v_exposure AS
SELECT
    fiscal_year,
    program,
    term,
    COUNT(*) FILTER (WHERE is_active) AS deals_approved,
    COALESCE(SUM(approved_declined_amount) FILTER (WHERE is_active), 0) AS approved_amount,
    COALESCE(SUM(disbursed_shipped_amount) FILTER (WHERE is_active), 0) AS disbursed_amount,
    COALESCE(SUM(undisbursed_exposure_amount) FILTER (WHERE is_active), 0) AS undisbursed_amount,
    COALESCE(SUM(outstanding_exposure_amount) FILTER (WHERE is_active), 0) AS outstanding_amount
FROM gold.v_deal_base
WHERE fiscal_year IS NOT NULL
GROUP BY fiscal_year, program, term;

CREATE VIEW gold.v_expiry AS
SELECT
    EXTRACT(YEAR FROM expiration_date)::INTEGER AS expiry_year,
    program,
    COUNT(*) AS deals_expiring,
    COALESCE(SUM(approved_declined_amount), 0) AS approved_amount,
    COALESCE(SUM(outstanding_exposure_amount), 0) AS outstanding_amount
FROM gold.v_deal_base
WHERE is_active AND expiration_date IS NOT NULL
GROUP BY EXTRACT(YEAR FROM expiration_date)::INTEGER, program;


CREATE VIEW gold.v_policy_type AS
SELECT
    dd.fiscal_year,
    p.program,
    p.term,
    p.policy_type,
    p.policy_type_description,
    COUNT(*) FILTER (WHERE f.is_approved AND NOT COALESCE(f.is_deal_cancelled, FALSE)) AS deals_approved,
    COUNT(*) FILTER (WHERE f.decision = 'Declined') AS deals_declined,
    COALESCE(SUM(f.approved_declined_amount) FILTER (WHERE f.is_approved AND NOT COALESCE(f.is_deal_cancelled, FALSE)), 0) AS approved_amount,
    COALESCE(SUM(f.outstanding_exposure_amount) FILTER (WHERE f.is_approved AND NOT COALESCE(f.is_deal_cancelled, FALSE)), 0) AS outstanding_amount
FROM gold.fact_deal f
JOIN gold.dim_program p ON p.program_key = f.program_key
JOIN gold.dim_date dd ON dd.date_key = f.date_key
WHERE p.policy_type <> 'Not applicable'
GROUP BY dd.fiscal_year, p.program, p.term, p.policy_type, p.policy_type_description;


CREATE VIEW gold.v_market AS
SELECT
    fiscal_year,
    program,
    country_name,
    COUNT(*) FILTER (WHERE is_active) AS deals_approved,
    COUNT(*) FILTER (WHERE decision = 'Declined') AS deals_declined,
    COALESCE(SUM(approved_declined_amount) FILTER (WHERE is_active), 0) AS approved_amount,
    COALESCE(SUM(disbursed_shipped_amount) FILTER (WHERE is_active), 0) AS disbursed_amount,
    COALESCE(SUM(outstanding_exposure_amount) FILTER (WHERE is_active), 0) AS outstanding_amount
FROM gold.v_deal_base
WHERE fiscal_year IS NOT NULL
GROUP BY fiscal_year, program, country_name;

CREATE VIEW gold.v_exporter_detail AS
SELECT
    b.fiscal_year,
    b.program,
    ec.company_name AS exporter,
    b.state_code,
    b.state_name,
    b.naics_sic_code,
    b.product_description,
    COUNT(*) FILTER (WHERE b.is_active) AS deals_approved,
    COALESCE(SUM(b.approved_declined_amount) FILTER (WHERE b.is_active), 0) AS approved_amount,
    COALESCE(SUM(b.outstanding_exposure_amount) FILTER (WHERE b.is_active), 0) AS outstanding_amount,
    COALESCE(SUM(b.small_business_authorized_amount) FILTER (WHERE b.is_active), 0) AS small_business_amount,
    COALESCE(SUM(b.woman_owned_authorized_amount) FILTER (WHERE b.is_active), 0) AS woman_owned_amount,
    COALESCE(SUM(b.minority_owned_authorized_amount) FILTER (WHERE b.is_active), 0) AS minority_owned_amount
FROM gold.v_deal_base b
LEFT JOIN gold.dim_company ec ON ec.company_key = b.exporter_key
WHERE b.fiscal_year IS NOT NULL
GROUP BY b.fiscal_year, b.program, ec.company_name, b.state_code, b.state_name, b.naics_sic_code, b.product_description;


CREATE VIEW gold.v_entity_detail AS
SELECT
    b.fiscal_year,
    b.program,
    b.term,
    b.country_name,
    COALESCE(ec.company_name, 'Unknown') AS exporter,
    COALESCE(lc.company_name, 'Unknown') AS lender,
    COALESCE(bc.company_name, 'Unknown') AS borrower,
    b.state_code,
    b.state_name,
    b.naics_sic_code,
    b.product_description,
    COUNT(*) FILTER (WHERE b.is_active) AS deals_approved,
    COUNT(*) FILTER (WHERE b.decision = 'Declined') AS deals_declined,
    COUNT(*) FILTER (WHERE b.is_approved AND b.is_deal_cancelled) AS deals_cancelled,
    COALESCE(SUM(b.approved_declined_amount) FILTER (WHERE b.is_active), 0) AS approved_amount,
    COALESCE(SUM(b.disbursed_shipped_amount) FILTER (WHERE b.is_active), 0) AS disbursed_amount,
    COALESCE(SUM(b.undisbursed_exposure_amount) FILTER (WHERE b.is_active), 0) AS undisbursed_amount,
    COALESCE(SUM(b.outstanding_exposure_amount) FILTER (WHERE b.is_active), 0) AS outstanding_amount,
    COALESCE(SUM(b.loan_interest_rate * b.approved_declined_amount) FILTER (WHERE b.is_active AND b.loan_interest_rate IS NOT NULL), 0) AS rate_weighted_sum,
    COALESCE(SUM(b.approved_declined_amount) FILTER (WHERE b.is_active AND b.loan_interest_rate IS NOT NULL), 0) AS rated_amount,
    COUNT(*) FILTER (WHERE b.is_active AND b.loan_interest_rate IS NOT NULL) AS rated_deals,
    MIN(b.loan_interest_rate) FILTER (WHERE b.is_active) AS min_rate,
    MAX(b.loan_interest_rate) FILTER (WHERE b.is_active) AS max_rate
FROM gold.v_deal_base b
LEFT JOIN gold.dim_company ec ON ec.company_key = b.exporter_key
LEFT JOIN gold.dim_company lc ON lc.company_key = b.lender_key
LEFT JOIN gold.dim_company bc ON bc.company_key = b.borrower_key
WHERE b.fiscal_year IS NOT NULL
GROUP BY b.fiscal_year, b.program, b.term, b.country_name,
    COALESCE(ec.company_name, 'Unknown'), COALESCE(lc.company_name, 'Unknown'), COALESCE(bc.company_name, 'Unknown'),
    b.state_code, b.state_name, b.naics_sic_code, b.product_description;

CREATE VIEW gold.v_exposure_detail AS
SELECT
    b.fiscal_year,
    b.program,
    b.term,
    b.country_name,
    COALESCE(lc.company_name, 'Unknown') AS lender,
    COALESCE(bc.company_name, 'Unknown') AS borrower,
    EXTRACT(YEAR FROM b.expiration_date)::INTEGER AS expiry_year,
    COUNT(*) AS deals_approved,
    COALESCE(SUM(b.approved_declined_amount), 0) AS approved_amount,
    COALESCE(SUM(b.disbursed_shipped_amount), 0) AS disbursed_amount,
    COALESCE(SUM(b.undisbursed_exposure_amount), 0) AS undisbursed_amount,
    COALESCE(SUM(b.outstanding_exposure_amount), 0) AS outstanding_amount
FROM gold.v_deal_base b
LEFT JOIN gold.dim_company lc ON lc.company_key = b.lender_key
LEFT JOIN gold.dim_company bc ON bc.company_key = b.borrower_key
WHERE b.fiscal_year IS NOT NULL AND b.is_active
GROUP BY b.fiscal_year, b.program, b.term, b.country_name,
    COALESCE(lc.company_name, 'Unknown'), COALESCE(bc.company_name, 'Unknown'),
    EXTRACT(YEAR FROM b.expiration_date)::INTEGER;

CREATE VIEW gold.v_deal_size AS
SELECT
    fiscal_year,
    program,
    COALESCE(decision_authority, 'Unknown') AS decision_authority,
    CASE
        WHEN approved_declined_amount < 100000 THEN 1
        WHEN approved_declined_amount < 1000000 THEN 2
        WHEN approved_declined_amount < 10000000 THEN 3
        WHEN approved_declined_amount < 100000000 THEN 4
        ELSE 5
    END AS band_order,
    CASE
        WHEN approved_declined_amount < 100000 THEN 'Under $100K'
        WHEN approved_declined_amount < 1000000 THEN '$100K to $1M'
        WHEN approved_declined_amount < 10000000 THEN '$1M to $10M'
        WHEN approved_declined_amount < 100000000 THEN '$10M to $100M'
        ELSE '$100M and above'
    END AS size_band,
    COUNT(*) AS deals_approved,
    COALESCE(SUM(approved_declined_amount), 0) AS approved_amount,
    MAX(approved_declined_amount) AS largest_deal
FROM gold.v_deal_base
WHERE fiscal_year IS NOT NULL AND is_active AND approved_declined_amount > 0
GROUP BY fiscal_year, program, COALESCE(decision_authority, 'Unknown'),
    CASE
        WHEN approved_declined_amount < 100000 THEN 1
        WHEN approved_declined_amount < 1000000 THEN 2
        WHEN approved_declined_amount < 10000000 THEN 3
        WHEN approved_declined_amount < 100000000 THEN 4
        ELSE 5
    END,
    CASE
        WHEN approved_declined_amount < 100000 THEN 'Under $100K'
        WHEN approved_declined_amount < 1000000 THEN '$100K to $1M'
        WHEN approved_declined_amount < 10000000 THEN '$1M to $10M'
        WHEN approved_declined_amount < 100000000 THEN '$10M to $100M'
        ELSE '$100M and above'
    END;


CREATE VIEW gold.v_tenor AS
WITH t AS (
    SELECT
        fiscal_year,
        program,
        term,
        expiration_date - COALESCE(effective_date, TO_DATE(date_key::TEXT, 'YYYYMMDD')) AS tenor_days,
        effective_date - TO_DATE(date_key::TEXT, 'YYYYMMDD') AS lag_days,
        approved_declined_amount
    FROM gold.v_deal_base
    WHERE fiscal_year IS NOT NULL AND is_active AND expiration_date IS NOT NULL
)
SELECT
    fiscal_year,
    program,
    term,
    CASE
        WHEN tenor_days <= 183 THEN 1
        WHEN tenor_days <= 365 THEN 2
        WHEN tenor_days <= 1095 THEN 3
        WHEN tenor_days <= 1825 THEN 4
        WHEN tenor_days <= 3650 THEN 5
        ELSE 6
    END AS band_order,
    CASE
        WHEN tenor_days <= 183 THEN 'Up to 6 months'
        WHEN tenor_days <= 365 THEN '6 to 12 months'
        WHEN tenor_days <= 1095 THEN '1 to 3 years'
        WHEN tenor_days <= 1825 THEN '3 to 5 years'
        WHEN tenor_days <= 3650 THEN '5 to 10 years'
        ELSE 'Over 10 years'
    END AS tenor_band,
    COUNT(*) AS deals,
    SUM(tenor_days) AS tenor_days_sum,
    COUNT(*) FILTER (WHERE lag_days BETWEEN 0 AND 1095) AS lag_deals,
    COALESCE(SUM(lag_days) FILTER (WHERE lag_days BETWEEN 0 AND 1095), 0) AS lag_days_sum,
    COALESCE(SUM(approved_declined_amount), 0) AS approved_amount
FROM t
WHERE tenor_days >= 0
GROUP BY 1, 2, 3, 4, 5;


CREATE VIEW gold.v_features AS
SELECT
    fiscal_year,
    program,
    term,
    policy_type,
    COALESCE(decision_authority, 'Unknown') AS decision_authority,
    COALESCE(is_brokered, FALSE) AS is_brokered,
    COALESCE(is_wc_delegated_authority, FALSE) AS is_wc_delegated,
    COALESCE(is_multiyear_wc_extension, FALSE) AS is_multiyear,
    COUNT(*) FILTER (WHERE is_active) AS deals_approved,
    COUNT(*) FILTER (WHERE is_approved AND is_deal_cancelled) AS deals_cancelled,
    COALESCE(SUM(approved_declined_amount) FILTER (WHERE is_active), 0) AS approved_amount
FROM gold.v_deal_base
WHERE fiscal_year IS NOT NULL
GROUP BY fiscal_year, program, term, policy_type, COALESCE(decision_authority, 'Unknown'),
    COALESCE(is_brokered, FALSE), COALESCE(is_wc_delegated_authority, FALSE), COALESCE(is_multiyear_wc_extension, FALSE);