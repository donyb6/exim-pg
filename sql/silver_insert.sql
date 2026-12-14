INSERT INTO silver.policy_type_lookup (policy_type, policy_type_description) 
VALUES
    ('ASB', 'Short Term Exporter Held Single Buyer'),
    ('ASB-A', 'Short Term Exporter Held Single Buyer'),
    ('ASP', 'Not documented in EXIM data dictionary'),
    ('EBM', 'Short Term Bank Held Multibuyer'),
    ('EBS', 'Short Term Bank Held Multibuyer'),
    ('EDS', 'Not documented in EXIM data dictionary'),
    ('ELC', 'Short Term Bank Held Multibuyer'),
    ('ELF', 'Medium Term Single Buyer'),
    ('ENB', 'Short Term Exporter Held Multibuyer'),
    ('ENV', 'Short Term Exporter Held Multibuyer'),
    ('ESC', 'Short Term Exporter Held Multibuyer'),
    ('ESP', 'Short Term Exporter Held Multibuyer'),
    ('ESS', 'Short Term Exporter Held Single Buyer'),
    ('ESS-A', 'Short Term Exporter Held Single Buyer'),
    ('ESSP', 'Short Term Exporter Held Single Buyer'),
    ('EXP', 'Short Term Exporter Held Multibuyer'),
    ('FB', 'Short Term Bank Held Single Buyer'),
    ('FB-A', 'Short Term Bank Held Single Buyer'),
    ('FBIC', 'Short Term Bank Held Single Buyer'),
    ('FV', 'Short Term Bank Held Single Buyer'),
    ('GCE', 'Not documented in EXIM data dictionary'),
    ('MDF', 'Single Buyer'),
    ('MSC', 'Single Buyer'),
    ('MSC-E', 'Single Buyer'),
    ('MSM', 'Medium Term Single Buyer'),
    ('MTA', 'Medium Term Single Buyer'),
    ('MTR', 'Medium Term Single Buyer'),
    ('MTS', 'Medium Term Single Buyer'),
    ('QLC', 'Short Term Bank Held Multibuyer'),
    ('SCF', 'Not documented in EXIM data dictionary')
ON CONFLICT (policy_type) DO UPDATE
SET policy_type_description = EXCLUDED.policy_type_description;

INSERT INTO silver.exim_deals (
    unique_identifier, fiscal_year, deal_number, decision, decision_date, effective_date, expiration_date,
    is_brokered, is_deal_cancelled, country, program, policy_type, decision_authority, naics_sic_code,
    product_description_raw, product_description, naics_match_status, term,
    primary_applicant_raw, primary_applicant, primary_lender_raw, primary_lender,
    primary_exporter_raw, primary_exporter, primary_exporter_city, primary_exporter_state_code,
    primary_exporter_state_name, primary_borrower_raw, primary_borrower,
    primary_source_of_repayment_raw, primary_source_of_repayment, is_wc_delegated_authority,
    approved_declined_amount, disbursed_shipped_amount, undisbursed_exposure_amount,
    outstanding_exposure_amount, small_business_authorized_amount, woman_owned_authorized_amount,
    minority_owned_authorized_amount, loan_interest_rate, is_multiyear_wc_extension
)
SELECT
    TRIM(b.unique_identifier),
    NULLIF(TRIM(b.fiscal_year), '')::INTEGER,
    NULLIF(TRIM(b.deal_number), ''),
    INITCAP(NULLIF(TRIM(b.decision), '')),
    TO_DATE(NULLIF(TRIM(b.decision_date), ''), 'MM/DD/YYYY'),
    TO_DATE(NULLIF(TRIM(b.effective_date), ''), 'MM/DD/YYYY'),
    TO_DATE(NULLIF(TRIM(b.expiration_date), ''), 'MM/DD/YYYY'),
    CASE UPPER(TRIM(b.brokered)) WHEN 'YES' THEN TRUE WHEN 'NO' THEN FALSE END,
    CASE UPPER(TRIM(b.deal_cancelled)) WHEN 'YES' THEN TRUE WHEN 'NO' THEN FALSE END,
    NULLIF(TRIM(b.country), ''),
    NULLIF(TRIM(b.program), ''),
    UPPER(NULLIF(TRIM(b.policy_type), '')),
    NULLIF(TRIM(b.decision_authority), ''),
    NULLIF(TRIM(b.primary_export_product_naics_sic_code), ''),
    b.pd_raw,
    CASE
        WHEN b.pd_raw IS NOT NULL AND t.naics_title IS NOT NULL AND UPPER(LEFT(t.naics_title, LENGTH(b.pd_raw))) = UPPER(b.pd_raw)
        THEN t.naics_title
        ELSE b.pd_raw
    END,
    CASE
        WHEN NULLIF(TRIM(b.primary_export_product_naics_sic_code), '') IS NULL THEN 'no_code'
        WHEN LENGTH(TRIM(b.primary_export_product_naics_sic_code)) = 4 THEN 'sic_code'
        WHEN t.naics_code IS NULL THEN 'not_found_in_naics_2022'
        WHEN b.pd_raw IS NOT NULL AND UPPER(LEFT(t.naics_title, LENGTH(b.pd_raw))) <> UPPER(b.pd_raw) THEN 'description_mismatch'
        ELSE 'matched'
    END,
    NULLIF(TRIM(b.term), ''),
    b.applicant_raw,
    COALESCE(ma.canonical_value, b.applicant_raw),
    b.lender_raw,
    COALESCE(ml.canonical_value, b.lender_raw),
    b.exporter_raw,
    COALESCE(me.canonical_value, b.exporter_raw),
    NULLIF(TRIM(b.primary_exporter_city), ''),
    UPPER(NULLIF(TRIM(b.primary_exporter_state_code), '')),
    NULLIF(TRIM(b.primary_exporter_state_name), ''),
    b.borrower_raw,
    COALESCE(mb.canonical_value, b.borrower_raw),
    b.psor_raw,
    COALESCE(mp.canonical_value, b.psor_raw),
    CASE UPPER(TRIM(b.working_capital_delegated_authority)) WHEN 'YES' THEN TRUE WHEN 'NO' THEN FALSE END,
    NULLIF(REGEXP_REPLACE(b.approved_declined_amount, '[^0-9.\-]', '', 'g'), '')::NUMERIC(18,2),
    NULLIF(REGEXP_REPLACE(b.disbursed_shipped_amount, '[^0-9.\-]', '', 'g'), '')::NUMERIC(18,2),
    NULLIF(REGEXP_REPLACE(b.undisbursed_exposure_amount, '[^0-9.\-]', '', 'g'), '')::NUMERIC(18,2),
    NULLIF(REGEXP_REPLACE(b.outstanding_exposure_amount, '[^0-9.\-]', '', 'g'), '')::NUMERIC(18,2),
    NULLIF(REGEXP_REPLACE(b.small_business_authorized_amount, '[^0-9.\-]', '', 'g'), '')::NUMERIC(18,2),
    NULLIF(REGEXP_REPLACE(b.woman_owned_authorized_amount, '[^0-9.\-]', '', 'g'), '')::NUMERIC(18,2),
    NULLIF(REGEXP_REPLACE(b.minority_owned_authorized_amount, '[^0-9.\-]', '', 'g'), '')::NUMERIC(18,2),
    NULLIF(REGEXP_REPLACE(b.loan_interest_rate, '[^0-9.\-]', '', 'g'), '')::NUMERIC(6,3),
    COALESCE(TRIM(b.multiyear_working_capital_extension) = '*', FALSE)
FROM (
    SELECT
        r.*,
        NULLIF(TRIM(r.product_description), '') AS pd_raw,
        NULLIF(TRIM(r.primary_applicant), '') AS applicant_raw,
        NULLIF(TRIM(r.primary_lender), '') AS lender_raw,
        NULLIF(TRIM(r.primary_exporter), '') AS exporter_raw,
        NULLIF(TRIM(r.primary_borrower), '') AS borrower_raw,
        NULLIF(TRIM(r.primary_source_of_repayment_psor), '') AS psor_raw
    FROM bronze.raw_exim_fy26q3 r
) b
LEFT JOIN silver.naics_titles t ON t.naics_code = TRIM(b.primary_export_product_naics_sic_code) AND LENGTH(t.naics_code) = 6
LEFT JOIN silver.name_mappings ma ON ma.column_name = 'primary_applicant' AND ma.raw_value = b.applicant_raw
LEFT JOIN silver.name_mappings ml ON ml.column_name = 'primary_lender' AND ml.raw_value = b.lender_raw
LEFT JOIN silver.name_mappings me ON me.column_name = 'primary_exporter' AND me.raw_value = b.exporter_raw
LEFT JOIN silver.name_mappings mb ON mb.column_name = 'primary_borrower' AND mb.raw_value = b.borrower_raw
LEFT JOIN silver.name_mappings mp ON mp.column_name = 'primary_source_of_repayment_psor' AND mp.raw_value = b.psor_raw
WHERE true
ON CONFLICT (unique_identifier) DO UPDATE
SET
    fiscal_year = EXCLUDED.fiscal_year,
    deal_number = EXCLUDED.deal_number,
    decision = EXCLUDED.decision,
    decision_date = EXCLUDED.decision_date,
    effective_date = EXCLUDED.effective_date,
    expiration_date = EXCLUDED.expiration_date,
    is_brokered = EXCLUDED.is_brokered,
    is_deal_cancelled = EXCLUDED.is_deal_cancelled,
    country = EXCLUDED.country,
    program = EXCLUDED.program,
    policy_type = EXCLUDED.policy_type,
    decision_authority = EXCLUDED.decision_authority,
    naics_sic_code = EXCLUDED.naics_sic_code,
    product_description_raw = EXCLUDED.product_description_raw,
    product_description = EXCLUDED.product_description,
    term = EXCLUDED.term,
    primary_applicant_raw = EXCLUDED.primary_applicant_raw,
    primary_applicant = EXCLUDED.primary_applicant,
    primary_lender_raw = EXCLUDED.primary_lender_raw,
    primary_lender = EXCLUDED.primary_lender,
    primary_exporter_raw = EXCLUDED.primary_exporter_raw,
    primary_exporter = EXCLUDED.primary_exporter,
    primary_exporter_city = EXCLUDED.primary_exporter_city,
    primary_exporter_state_code = EXCLUDED.primary_exporter_state_code,
    primary_exporter_state_name = EXCLUDED.primary_exporter_state_name,
    primary_borrower_raw = EXCLUDED.primary_borrower_raw,
    primary_borrower = EXCLUDED.primary_borrower,
    primary_source_of_repayment_raw = EXCLUDED.primary_source_of_repayment_raw,
    primary_source_of_repayment = EXCLUDED.primary_source_of_repayment,
    is_wc_delegated_authority = EXCLUDED.is_wc_delegated_authority,
    approved_declined_amount = EXCLUDED.approved_declined_amount,
    disbursed_shipped_amount = EXCLUDED.disbursed_shipped_amount,
    undisbursed_exposure_amount = EXCLUDED.undisbursed_exposure_amount,
    outstanding_exposure_amount = EXCLUDED.outstanding_exposure_amount,
    small_business_authorized_amount = EXCLUDED.small_business_authorized_amount,
    woman_owned_authorized_amount = EXCLUDED.woman_owned_authorized_amount,
    minority_owned_authorized_amount = EXCLUDED.minority_owned_authorized_amount,
    loan_interest_rate = EXCLUDED.loan_interest_rate,
    is_multiyear_wc_extension = EXCLUDED.is_multiyear_wc_extension,
    loaded_at = NOW();