-- 04: Ingredients and routes whose first generic was approved in 2022.
-- Approval and sale are different events, so keep the date the generic went on sale.

CREATE OR REPLACE TABLE first_generic_markets AS
SELECT
    d.ingredient,
    d.route,
    min(d.first_sale_date)           AS first_sale_date,
    count(DISTINCT d.application_no) AS generic_applications
FROM drugs AS d
WHERE d.drug_type = 'generic'
  -- Compare as numbers: one list writes 090384 and the other 90384.
  AND try_cast(d.application_no AS INTEGER) IN (
      SELECT Appl_No::INTEGER FROM raw_first_generics
  )
GROUP BY d.ingredient, d.route
ORDER BY d.ingredient, d.route;
