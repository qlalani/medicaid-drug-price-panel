-- Step 5. When did the first generic of each brand arrive, and was another version already selling?
-- This gives dates and counts. It sets no cut-off, so a study can choose its own.
create or replace table first_generics as
with entry as (                             -- the earliest Medicaid market date of any generic. FDA approval dates are never used.
    select market_id, min(market_q) as e from on_market
    where class = 'anda' and market_id in (from markets select market_id) and market_q is not null group by 1),
first_sales as (                            -- the best of the generics' first three quarters
    select market_id, max(rx) as rx from (
        select market_id, q, sum(rx) as rx from entry join on_market o using (market_id) join rx using (ndc9)
        where o.class = 'anda' and q between e and e + 2 group by all) group by 1),
earlier as (                                -- the best quarter of other versions before that, in the same form
    select market_id, max(this_form) as this_form, max(ruled) filter (k <= -2) as ruled from (
        select market_id, o.class, q - e as k, sum(rx) filter (same_form) as this_form,
            sum(rx) filter (could_be_same_form and ruled_other_form) as ruled
        from entry join alternatives using (market_id) join on_market o using (ndc9) join rx using (ndc9) where q < e group by all) group by 1),
other_form as (                             -- and in other forms
    select market_id, max(rx) as rx from (
        select market_id, q, sum(rx) as rx from entry join alternatives using (market_id) join rx using (ndc9)
        where not same_form and q <= e - 2 group by all) group by 1)
select m.market_id, m.ingredient, m.base_ingredient, m.form, m.route, m.route_group, m.form_kind, e.e as first_generic_q,
    f.rx as first_generic_rx, b.this_form as earlier_rx, b.ruled as earlier_ruled_out_rx, o.rx as earlier_other_form_rx
from markets m left join entry e using (market_id) left join first_sales f using (market_id)
left join earlier b using (market_id) left join other_form o using (market_id);
