TRUNCATE gold.fact_deal, gold.dim_exporter_location, gold.dim_company, gold.dim_product, gold.dim_program, gold.dim_country, gold.dim_date
RESTART IDENTITY;

-- dim
INSERT INTO gold.dim_date (date_key, full_date, calendar_year, calendar_month, month_name, fiscal_year, fiscal_quarter)
SELECT
    TO_CHAR(d, 'YYYYMMDD')::INTEGER,
    d,
    EXTRACT(YEAR FROM d)::INTEGER,
    EXTRACT(MONTH FROM d)::INTEGER,
    TRIM(TO_CHAR(d, 'Month')),
    (CASE WHEN EXTRACT(MONTH FROM d) >= 10 THEN EXTRACT(YEAR FROM d) + 1 ELSE EXTRACT(YEAR FROM d) END)::INTEGER,
    MOD(EXTRACT(MONTH FROM d)::INTEGER + 2, 12) / 3 + 1
FROM (SELECT DISTINCT decision_date AS d FROM silver.exim_deals WHERE decision_date IS NOT NULL) x;

INSERT INTO gold.dim_country (country_name, echarts_name)
SELECT DISTINCT COALESCE(country, 'Unknown'), COALESCE(country, 'Unknown')
FROM silver.exim_deals;

INSERT INTO gold.dim_program (program, term, policy_type, policy_type_description)
SELECT DISTINCT
    COALESCE(d.program, 'Unknown'),
    COALESCE(d.term, 'Unknown'),
    COALESCE(d.policy_type, 'Not applicable'),
    COALESCE(l.policy_type_description, CASE WHEN d.policy_type IS NULL THEN 'Not applicable' ELSE 'Unknown' END)
FROM silver.exim_deals d
LEFT JOIN silver.policy_type_lookup l ON l.policy_type = d.policy_type;

INSERT INTO gold.dim_product (naics_sic_code, product_description, naics_match_status)
SELECT DISTINCT
    COALESCE(naics_sic_code, 'Unknown'),
    COALESCE(product_description, 'Unknown'),
    COALESCE(naics_match_status, 'no_code')
FROM silver.exim_deals;

INSERT INTO gold.dim_company (company_name)
SELECT primary_lender FROM silver.exim_deals WHERE primary_lender IS NOT NULL
UNION
SELECT primary_applicant FROM silver.exim_deals WHERE primary_applicant IS NOT NULL
UNION
SELECT primary_exporter FROM silver.exim_deals WHERE primary_exporter IS NOT NULL
UNION
SELECT primary_borrower FROM silver.exim_deals WHERE primary_borrower IS NOT NULL;

INSERT INTO gold.dim_exporter_location (city, state_code, state_name)
SELECT DISTINCT
    COALESCE(primary_exporter_city, 'Unknown'),
    COALESCE(primary_exporter_state_code, 'Unknown'),
    COALESCE(primary_exporter_state_name, 'Unknown')
FROM silver.exim_deals;

--- fact
INSERT INTO gold.fact_deal (
    unique_identifier, deal_number, date_key, country_key, program_key, product_key, location_key,
    lender_key, applicant_key, exporter_key, borrower_key, decision, decision_authority,
    effective_date, expiration_date, is_approved, is_deal_cancelled, is_brokered,
    is_wc_delegated_authority, is_multiyear_wc_extension, approved_declined_amount,
    disbursed_shipped_amount, undisbursed_exposure_amount, outstanding_exposure_amount,
    small_business_authorized_amount, woman_owned_authorized_amount, minority_owned_authorized_amount,
    loan_interest_rate
)
SELECT
    d.unique_identifier, d.deal_number, TO_CHAR(d.decision_date, 'YYYYMMDD')::INTEGER,
    c.country_key, p.program_key, pr.product_key, loc.location_key,
    lc.company_key, ac.company_key, ec.company_key, bc.company_key,
    d.decision, d.decision_authority, d.effective_date, d.expiration_date,
    (d.decision = 'Approved'), d.is_deal_cancelled, d.is_brokered,
    d.is_wc_delegated_authority, d.is_multiyear_wc_extension, d.approved_declined_amount,
    d.disbursed_shipped_amount, d.undisbursed_exposure_amount, d.outstanding_exposure_amount,
    d.small_business_authorized_amount, d.woman_owned_authorized_amount, d.minority_owned_authorized_amount,
    d.loan_interest_rate
FROM silver.exim_deals d
LEFT JOIN gold.dim_country c ON c.country_name = COALESCE(d.country, 'Unknown')
LEFT JOIN gold.dim_program p ON p.program = COALESCE(d.program, 'Unknown') AND p.term = COALESCE(d.term, 'Unknown') AND p.policy_type = COALESCE(d.policy_type, 'Not applicable')
LEFT JOIN gold.dim_product pr ON pr.naics_sic_code = COALESCE(d.naics_sic_code, 'Unknown') AND pr.product_description = COALESCE(d.product_description, 'Unknown') AND pr.naics_match_status = COALESCE(d.naics_match_status, 'no_code')
LEFT JOIN gold.dim_exporter_location loc ON loc.city = COALESCE(d.primary_exporter_city, 'Unknown') AND loc.state_code = COALESCE(d.primary_exporter_state_code, 'Unknown') AND loc.state_name = COALESCE(d.primary_exporter_state_name, 'Unknown')
LEFT JOIN gold.dim_company lc ON lc.company_name = d.primary_lender
LEFT JOIN gold.dim_company ac ON ac.company_name = d.primary_applicant
LEFT JOIN gold.dim_company ec ON ec.company_name = d.primary_exporter
LEFT JOIN gold.dim_company bc ON bc.company_name = d.primary_borrower;