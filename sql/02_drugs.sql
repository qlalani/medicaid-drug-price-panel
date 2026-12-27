-- 02: One row per drug package, with an 11-digit code that matches Medicaid.

-- The FDA writes a drug code as 10 digits in three parts: 4-4-2, 5-3-2 or 5-4-1.
-- Medicaid uses 11 digits (5-4-2) with no dashes. Pad each part to its full length.
CREATE OR REPLACE MACRO to_ndc11(code) AS
    CASE
        WHEN regexp_full_match(code, '\d{4}-\d{4}-\d{2}|\d{5}-\d{3}-\d{2}|\d{5}-\d{4}-\d{1}')
        THEN lpad(split_part(code, '-', 1), 5, '0')
          || lpad(split_part(code, '-', 2), 4, '0')
          || lpad(split_part(code, '-', 3), 2, '0')
    END;

CREATE OR REPLACE TABLE drugs AS
SELECT
    to_ndc11(pk.NDCPACKAGECODE)                               AS ndc,
    pr.PROPRIETARYNAME                                        AS brand_name,
    lower(trim(pr.NONPROPRIETARYNAME))                        AS ingredient,
    pr.ROUTENAME                                              AS route,
    pr.DOSAGEFORMNAME                                         AS dosage_form,
    CASE pr.MARKETINGCATEGORYNAME
        WHEN 'NDA'                   THEN 'brand'
        WHEN 'ANDA'                  THEN 'generic'
        WHEN 'NDA AUTHORIZED GENERIC' THEN 'authorized generic'
        WHEN 'BLA'                   THEN 'biologic'
        ELSE 'other'
    END                                                       AS drug_type,
    regexp_replace(pr.APPLICATIONNUMBER, '^[A-Za-z]+', '')    AS application_no,
    strptime(pk.STARTMARKETINGDATE, '%Y%m%d')::DATE           AS first_sale_date
FROM raw_package AS pk
JOIN raw_product AS pr USING (PRODUCTID)
WHERE to_ndc11(pk.NDCPACKAGECODE) IS NOT NULL
-- A few codes are listed twice. Keep one row for each.
QUALIFY row_number() OVER (
    PARTITION BY to_ndc11(pk.NDCPACKAGECODE)
    ORDER BY application_no, brand_name, pk.PRODUCTID
) = 1
ORDER BY ndc;
