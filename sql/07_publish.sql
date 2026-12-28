-- Step 7. The published tables, with plain names. Quarters are written as 2017Q2.
create or replace table drugs as
select l.ndc9, case l.class_ when 'anda' then 'generic' when 'authorized_generic' then 'authorized generic'
        when 'other_nda' then 'NDA under a generic name' when 'unlinked' then 'unknown' when 'excluded' then l.excluded_as else l.class_ end as drug_type,
    l.name, l.base_ingredient as ingredient, l.route_group, l.form, l.form_kind, l.units as unit_types, l.application, l.market_id,
    quarter_label(o.market_q) as first_sale, quarter_label(o.end_q) as last_sale, quarter_label(o.first_seen) as first_seen,
    o.generic_like, l.matched_on, l.cod_status
from link l left join on_market o using (ndc9) order by ndc9;

create or replace table fda_products as
select p.*, case when o.Approval_Date like 'Approved Prior%' then date '1981-12-31' else strptime(o.Approval_Date, '%b %d, %Y')::date end as approval_date
from products p left join orange_book o on o.Appl_No::int = p.application and o.Product_No = p.product order by application, product;

create or replace table drug_products as from link_products order by ndc9, application, product;

create or replace table listings as
select distinct ndc9, quarter_label(q) as quarter, category, unit from mdrp order by all;

create or replace table brand_markets as
select market_id, ingredient, base_ingredient as ingredient_no_salt, form, route, route_group, form_kind, quarter_label(first_generic_q) as first_generic,
    first_generic_rx, earlier_rx, earlier_ruled_out_rx, earlier_other_form_rx
from first_generics order by market_id;

create or replace table national_payments as
select ndc11 as ndc, (q // 4)::smallint as year, (q % 4 + 1)::tinyint as quarter, rx::int as prescriptions, paid::decimal(14, 2) as amount_paid,
    units::decimal(16, 3) as units, rx_priced::int as prescriptions_priced
from national order by ndc, year, quarter;

-- How much of Medicaid's spending is on a product we can identify?
create or replace table link_quality as
select year, count(*) as payment_rows, round(sum(amount_paid) / 1e9, 1) as billions_paid,
    round(100.0 * count(*) filter (known) / count(*), 1) as pct_rows_matched,
    round(100.0 * sum(prescriptions) filter (known) / sum(prescriptions), 1) as pct_prescriptions_matched,
    round(100.0 * sum(amount_paid) filter (known) / sum(amount_paid), 1) as pct_dollars_matched
from (select s.*, coalesce(drug_type, 'unknown') <> 'unknown' as known from state_payments s left join drugs d on d.ndc9 = left(s.ndc, 9))
group by year order by year;
