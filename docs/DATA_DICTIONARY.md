# Data dictionary

Files are in `data/published/`. The view `drug_price_panel` joins them; see `sql/05_drug_price_panel.sql`.

## `medicaid_payments_2022.parquet`, `medicaid_payments_2023.parquet`

One row per drug package, state, program and quarter.

| Column | Meaning |
| :--- | :--- |
| `ndc` | 11-digit drug code |
| `state` | Two-letter state code, including DC, and PR for 2023 |
| `program` | `fee-for-service` or `managed care` |
| `year`, `quarter` | When the payment was made |
| `units` | Units paid for, such as tablets, milliliters or vials |
| `prescriptions` | Number of prescriptions |
| `amount_paid` | Total paid in dollars, before rebates, by Medicaid and other payers |

## `drugs.parquet`

One row per drug package in the FDA directory.

| Column | Meaning |
| :--- | :--- |
| `ndc` | 11-digit drug code |
| `brand_name` | Name on the label. Generics often repeat the ingredient. |
| `ingredient` | Active ingredient, in lowercase |
| `route`, `dosage_form` | How it is taken, and its form |
| `drug_type` | `brand`, `generic`, `authorized generic`, `biologic` or `other` |
| `application_no` | FDA application number, without its letter prefix |
| `first_sale_date` | Date this package went on sale, as reported to the FDA |

## `first_generic_markets.parquet`

One row per ingredient and route whose first generic was approved in 2022.

| Column | Meaning |
| :--- | :--- |
| `ingredient`, `route` | The market |
| `first_sale_date` | Earliest sale date among the first generics |
| `generic_applications` | Number of first-generic applications found |

## `link_quality.csv`

Share of Medicaid rows, prescriptions and dollars that matched an FDA drug, by year.
