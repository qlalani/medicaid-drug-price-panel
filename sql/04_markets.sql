-- Step 4. What is needed to date entries: when each NDC9 was on sale, and which other products could replace each brand.

-- If a maker corrected a market date, its latest report counts. An NDC9 has ended when all of its packages have.
create or replace table on_market as
with packages as (
    select ndc9, ndc11, max_by(market_date, q) as market_date, max_by(end_date, q) as end_date, min(q) as first_listed
    from mdrp group by all),
listed as (
    select ndc9, min(market_date) as market_date, min(first_listed) as first_listed,
        case when count(*) = count(end_date) then max(end_date) end as end_date
    from packages group by 1)
select l.ndc9, l.class_ as class, l.market_id, l.base_ingredient, l.route_group, l.form_kind, l.units, l.name, l.application,
    quarter_of(market_date) as market_q, quarter_of(end_date) as end_q,
    -- an authorized generic often carries the brand's old market date, so its first listing or first sale is used instead
    least(first_listed, (select min(q) from rx where rx.ndc9 = l.ndc9)) as first_seen,
    l.class_ in ('anda', 'authorized_generic', 'other_nda')
        or (l.class_ = 'unlinked' and l.matched_on = 'ingredient name') as generic_like
from link l left join listed using (ndc9)
where l.class_ <> 'excluded';

-- Every market with a brand.
create or replace table markets as
select p.market_id, any_value(p.ingredient) as ingredient, any_value(p.base_ingredient) as base_ingredient, any_value(p.form) as form,
    any_value(p.route) as route, any_value(p.route_group) as route_group,
    coalesce(max(p.form_kind) filter (p.form_kind = 'POWDER'), max(p.form_kind)) as form_kind,
    list_distinct(flatten(list(o.units))) as units
from on_market o join link_products l using (ndc9, application) join products p on p.application = l.application and p.product = l.product
where o.class = 'brand' and o.market_id <> '' group by 1;

-- Every generic-like product of the same ingredient by the same route: does it have the same dosage form as the brand?
-- Another salt or equivalence group still counts as the same form. An unknown form counts against the brand.
create or replace table alternatives as
with named as (                             -- products without an FDA application: the name or the unit type may give the form
    select m.market_id, o.ndc9, m.form, m.units as brand_units, o.units, o.form_kind = '' and o.class = 'unlinked' as form_unknown,
        o.class <> 'unlinked' as linked, m.route_group = 'INJECTION' as injected,
        o.form_kind = '' or m.form_kind = '' or o.form_kind = m.form_kind
            or (not injected and split_part(o.form_kind, ',', 1) = split_part(m.form_kind, ',', 1)
                and contains(o.form_kind, 'EXTENDED') = contains(m.form_kind, 'EXTENDED')
                and contains(o.form_kind, 'DELAYED') = contains(m.form_kind, 'DELAYED')) as directory_form_fits,
        (select bool_or(p.form_kind = m.form_kind or p.form_kind = '' or m.form_kind = '')
            from link_products l join products p using (application, product) where l.ndc9 = o.ndc9) as fda_form_fits,
        regexp_extract_all(o.name, '\b(TAB|CAP|CREAM|OINT|GEL|LOTION|SUSP|SOL|SYRUP|SPRAY|FOAM|SUPP)') as said,
        regexp_matches(o.name, '\b(ER|XR|SR|CR|XL)\b') as says_extended
    from markets m join on_market o using (base_ingredient)
    where o.generic_like and o.route_group in ('UNKNOWN', m.route_group))
select n.market_id, n.ndc9,
    -- ruled by hand: these old products without a form were another form of the drug
    form_unknown and r.market_id is not null as ruled_other_form,
    case when linked then fda_form_fits
         when not form_unknown then directory_form_fits
         when says_extended and not contains(form, 'EXTENDED') then false
         when len(said) > 0 and not injected then len(list_filter(said, lambda s: contains(form, s))) > 0
         when units = ['TAB'] then form like 'TABLET%'
         when units = ['CAP'] then form like 'CAPSULE%'
         else len(units) = 0 or list_has_any(units, brand_units) or list_contains(units, 'EA') end as could_be_same_form,
    could_be_same_form and not ruled_other_form as same_form
from named n left join rulings r on r.action = 'other_form' and r.market_id = n.market_id;
