-- Step 8. The finished panel: state payments joined to what each drug is, with price per unit and the quarter its first generic arrived.
create or replace view drug_price_panel as
select p.*, round(p.amount_paid / nullif(p.units, 0), 4) as price_per_unit, d.name, d.ingredient, d.drug_type, d.market_id,
    m.form, m.route, m.first_generic
from state_payments p join drugs d on d.ndc9 = left(p.ndc, 9)
left join brand_markets m on m.market_id = d.market_id;
