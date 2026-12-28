-- Step 1. Read the raw files. Quarters are whole numbers: year * 4 + quarter - 1, so 2019Q3 is 8078 and one quarter later is + 1.
create or replace macro quarter_label(q) as (q // 4) || 'Q' || (q % 4 + 1);
create or replace macro quarter_of(d) as year(d) * 4 + quarter(d) - 1;
-- The FDA writes a product code in two parts, 0002-3229 or 51672-414. Medicaid writes nine digits. Pad each part to its full length.
create or replace macro to_ndc9(code) as lpad(split_part(code, '-', 1), 5, '0') || lpad(split_part(code, '-', 2), 4, '0');
create or replace macro quarter_number(s) as left(s, 4)::int * 4 + right(s, 1)::int - 1;

-- National Medicaid totals by package (NDC11) and quarter. The XX rows are national and already hold the small counts
-- that are hidden for single states, so states are never added to them. Both payment types are summed.
create or replace table national as
select "NDC" as ndc11, left("NDC", 9) as ndc9, "Year"::int * 4 + "Quarter"::int - 1 as q,
    coalesce(sum("Number of Prescriptions"::double), 0) as rx,
    sum("Total Amount Reimbursed"::double) filter (priced) as paid,
    sum("Units Reimbursed"::double) filter (priced) as units,
    sum("Number of Prescriptions"::double) filter (priced) as rx_priced      -- prescriptions behind the priced rows
from (select *, "Total Amount Reimbursed"::double > 0 and "Units Reimbursed"::double > 0 as priced
      from read_parquet('data/raw/sdud_20??.parquet') where "State" = 'XX' and length("NDC") = 11)
group by all;
create or replace table rx as
select ndc9, q, sum(rx) as rx from national where rx > 0 group by all;

-- Product names, latest first. National rows often have no name, so these come from the state rows.
create or replace table sales_names as
select left("NDC", 9) as ndc9, upper(trim("Product Name")) as name, max("Year"::int * 4 + "Quarter"::int - 1) as q
from read_parquet('data/raw/sdud_20??.parquet') where length("NDC") = 11 and trim("Product Name") <> '' group by all;

-- Medicaid Drug Rebate Program product file: when each package was first sold, who sells it, under which FDA application.
create or replace table mdrp as
select "Year"::int * 4 + "Quarter"::int - 1 as q, "NDC" as ndc11, left("NDC", 9) as ndc9, "Labeler Name" as labeler,
    upper("FDA Product Name") as name, upper("Drug Category") as category, "Drug Type Indicator" = '2' as otc,
    upper("Unit Type") as unit, try_strptime("Market Date", '%m/%d/%Y')::date as market_date,
    try_strptime("Termination Date", '%m/%d/%Y')::date as end_date, "FDA Therapeutic Equivalence Code" as te_code,
    try_cast("COD Status" as int) as cod_status,
    -- whole numbers only: padding to six digits would turn 0214621 (Orgovyx) into 021462 (Alimta)
    nullif(try_cast(regexp_extract("FDA Application Number", '^A?0*([0-9]+)$', 1) as int), 0) as application
from read_csv('data/raw/mdrp_q3_2026.csv', header = true, all_varchar = true);

-- FDA files. Orange Book: products and equivalence codes. Drugs@FDA: also products no longer listed. NDC directory: labels.
create or replace table orange_book as
select * from read_csv('data/raw/ob/products.txt', delim = '~', header = true, all_varchar = true, quote = '');
create or replace table fda_products as
select * from read_csv('data/raw/daf/Products.txt', delim = '\t', header = true, all_varchar = true, quote = '', null_padding = true);
create or replace table fda_applications as
select * from read_csv('data/raw/daf/Applications.txt', delim = '\t', header = true, all_varchar = true, quote = '',
    null_padding = true, encoding = 'CP1252');
create or replace table fda_status as
select * from read_csv('data/raw/daf/MarketingStatus.txt', delim = '\t', header = true, all_varchar = true);
create or replace table ndc_directory as
select * from read_csv('data/raw/ndc/product.txt', delim = '\t', header = true, all_varchar = true, quote = '',
    null_padding = true, encoding = 'CP1252');

-- Every judgment made by hand in this pipeline, with its reason and source.
create or replace table rulings as
select * from read_csv('data/manual_rulings.csv', header = true, all_varchar = true);
