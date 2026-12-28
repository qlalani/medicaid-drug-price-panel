-- Questions the panel can answer. Run them all with: uv run examples/run.py

-- 1. How do brands and generics compare in prescriptions and dollars? National, 2025.
select drug_type, round(100.0 * sum(prescriptions) / sum(sum(prescriptions)) over (), 1) as pct_prescriptions,
    round(100.0 * sum(amount_paid) / sum(sum(amount_paid)) over (), 1) as pct_dollars
from national_payments n join drugs d on d.ndc9 = left(n.ndc, 9)
where year = 2025 and drug_type <> 'unknown'
group by drug_type
order by pct_dollars desc;

-- 2. Which brands that got their first generic in 2022 had the most Medicaid spending the year before?
select split_part(min(d.name), ' ', 1) as brand, lower(m.ingredient) as ingredient, m.first_generic,
    round(sum(n.amount_paid) / 1e6) as millions_paid_2021
from brand_markets m join drugs d using (market_id) join national_payments n on left(n.ndc, 9) = d.ndc9 and n.year = 2021
where d.drug_type = 'brand' and m.first_generic like '2022%'
    and m.first_generic_rx >= 50 and coalesce(m.earlier_rx, 0) < 50     -- the launch shows up in real prescriptions, and it was the first
group by m.market_id, m.ingredient, m.first_generic
order by millions_paid_2021 desc
limit 5;

-- 3. How did the average price of one brand move after its generic arrived in May 2022?
with by_quarter as (
    select year, quarter, sum(amount_paid) / sum(units) as price
    from national_payments n join drugs d on d.ndc9 = left(n.ndc, 9)
    where d.drug_type = 'brand' and d.name = 'ALIMTA' and year in (2022, 2023)
    group by year, quarter)
select year, quarter, round(price) as price_per_unit,
    round(100.0 * (price / first_value(price) over (order by year, quarter) - 1)) as pct_change
from by_quarter
order by year, quarter;
