-- Questions the panel can answer. Run them all with: uv run examples/run.py

-- 1. How do brands and generics compare in prescriptions and dollars?
SELECT
    drug_type,
    round(100.0 * sum(prescriptions) / sum(sum(prescriptions)) OVER (), 1) AS pct_prescriptions,
    round(100.0 * sum(amount_paid)   / sum(sum(amount_paid))   OVER (), 1) AS pct_dollars
FROM drug_price_panel
GROUP BY drug_type
ORDER BY pct_dollars DESC;

-- 2. Which brand drugs with a 2022 first generic had the most Medicaid spending?
SELECT
    brand_name,
    min(generic_first_sale_date)          AS generic_on_sale,
    round(sum(amount_paid) / 1e6, 1)      AS paid_millions,
    sum(prescriptions)                    AS prescriptions
FROM drug_price_panel
WHERE drug_type = 'brand' AND first_generic_2022
GROUP BY brand_name
ORDER BY paid_millions DESC
LIMIT 5;

-- 3. How did the average price of one brand move after its generic arrived in May 2022?
WITH by_quarter AS (
    SELECT year, quarter, sum(amount_paid) / sum(units) AS price
    FROM drug_price_panel
    WHERE brand_name = 'Alimta'
    GROUP BY year, quarter
)
SELECT
    year,
    quarter,
    round(price)                                                                  AS price_per_unit,
    round(100.0 * (price / first_value(price) OVER (ORDER BY year, quarter) - 1)) AS pct_change
FROM by_quarter
ORDER BY year, quarter;
