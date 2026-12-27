-- 05: The finished panel. Payments joined to drug details, with price per unit.

CREATE OR REPLACE VIEW drug_price_panel AS
SELECT
    p.*,
    round(p.amount_paid / nullif(p.units, 0), 4) AS price_per_unit,
    d.brand_name,
    d.ingredient,
    d.route,
    d.dosage_form,
    d.drug_type,
    g.ingredient IS NOT NULL                     AS first_generic_2022,
    g.first_sale_date                            AS generic_first_sale_date
FROM medicaid_payments AS p
JOIN drugs AS d USING (ndc)
LEFT JOIN first_generic_markets AS g
       ON g.ingredient = d.ingredient
      AND g.route IS NOT DISTINCT FROM d.route;
