-- 06: How much of Medicaid's data found a match in the FDA directory?

CREATE OR REPLACE TABLE link_quality AS
SELECT
    p.year,
    count(*)                                                         AS payment_rows,
    round(100.0 * count(d.ndc) / count(*), 1)                        AS pct_rows_matched,
    round(100.0 * sum(p.prescriptions) FILTER (d.ndc IS NOT NULL)
                / sum(p.prescriptions), 1)                           AS pct_prescriptions_matched,
    round(100.0 * sum(p.amount_paid) FILTER (d.ndc IS NOT NULL)
                / sum(p.amount_paid), 1)                             AS pct_dollars_matched
FROM medicaid_payments AS p
LEFT JOIN drugs AS d USING (ndc)
GROUP BY p.year
ORDER BY p.year;
