-- Step 6. State payments: one row per state, program, drug package and quarter.
create or replace view state_payments as
select "NDC" as ndc, "State" as state,
    case "Utilization Type" when 'FFSU' then 'fee-for-service' when 'MCOU' then 'managed care' end as program,
    "Year"::smallint as year, "Quarter"::tinyint as quarter, "Units Reimbursed"::double as units,
    "Number of Prescriptions"::integer as prescriptions, "Total Amount Reimbursed"::decimal(14, 2) as amount_paid
from read_parquet('data/raw/sdud_20??.parquet')
where lower("Suppression Used") = 'false'   -- Medicaid hides counts under 11 prescriptions
    and "State" <> 'XX';                    -- XX repeats the national total, so it double counts
