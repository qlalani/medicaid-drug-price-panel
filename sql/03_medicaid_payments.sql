-- 03: One row per state, program, drug package and quarter.

CREATE OR REPLACE TABLE medicaid_payments AS
SELECT
    NDC                                                       AS ndc,
    State                                                     AS state,
    CASE "Utilization Type" WHEN 'FFSU' THEN 'fee-for-service'
                            WHEN 'MCOU' THEN 'managed care' END AS program,
    "Year"::SMALLINT                                          AS year,
    "Quarter"::TINYINT                                        AS quarter,
    "Units Reimbursed"::DOUBLE                                AS units,
    "Number of Prescriptions"::INTEGER                        AS prescriptions,
    "Total Amount Reimbursed"::DECIMAL(14, 2)                 AS amount_paid
FROM raw_medicaid
WHERE lower("Suppression Used") = 'false'   -- Medicaid hides counts under 11 prescriptions
  AND State <> 'XX'                         -- XX repeats the national total, so it double counts
ORDER BY ndc, state, program, year, quarter;
