# Data dictionary

Files are in `data/published/`. A drug code (NDC) has 11 digits: company (5), product and strength (4), and package size (2). The first nine are the product code, `ndc9`. Quarters are written `2017Q2`, or as `year` and `quarter`.

## `drugs.parquet`

One row per product code. This is the crosswalk's result.

| Column | Meaning |
| :--- | :--- |
| `ndc9` | Product code |
| `drug_type` | `brand`, `generic`, `authorized generic` (the brand's product without the brand name), `NDA under a generic name` (such as saline bags), `biologic`, `vitamin`, `over the counter`, or `unknown` |
| `name` | Latest name in Medicaid's files |
| `ingredient` | Active ingredient, without its salt |
| `application` | FDA application number, as a whole number |
| `market_id` | Ingredient with salt, form, route and equivalence group. A brand and its generics share it. |
| `first_sale`, `last_sale` | Market and end dates from Medicaid's product list |
| `first_seen` | First quarter listed or sold |
| `route_group`, `form`, `form_kind`, `unit_types` | How it is taken and measured. `form` is filled only when there is no FDA application. |
| `generic_like` | Could compete with a brand as a generic |
| `matched_on` | For unknown products, whether the ingredient came from a brand name or an ingredient name |
| `cod_status` | Medicaid's covered-drug status code |

## `brand_markets.parquet`

One row per brand market, with its first generic. It sets no cut-off, so you can choose one. The study of brand prices needs `first_generic_rx` of 50 or more and `earlier_rx` under 50.

| Column | Meaning |
| :--- | :--- |
| `market_id`, `ingredient`, `ingredient_no_salt`, `form`, `route`, `route_group`, `form_kind` | The market |
| `first_generic` | Quarter the first generic went on sale. Empty if there is none. |
| `first_generic_rx` | National prescriptions for the generics in the best of their first three quarters |
| `earlier_rx` | Best quarter of any other version in the same form before that |
| `earlier_ruled_out_rx` | The same for old products that a hand ruling placed in another form |
| `earlier_other_form_rx` | The same for other forms of the drug |

## `national_payments.parquet`

One row per drug package and quarter, 2011Q1 to 2026Q2. Includes the small counts that are hidden for single states.

| Column | Meaning |
| :--- | :--- |
| `ndc`, `year`, `quarter` | Drug package and quarter |
| `prescriptions` | All prescriptions |
| `amount_paid`, `units` | Dollars before rebates, by Medicaid and other payers, and units paid for. Only rows with both. |
| `prescriptions_priced` | Prescriptions behind those rows |

## `medicaid_payments_2022.parquet`, `medicaid_payments_2023.parquet`

One row per drug package, state, program and quarter. Other years have the same columns and are built in `data/states/`.

| Column | Meaning |
| :--- | :--- |
| `ndc` | 11-digit drug code |
| `state` | Two-letter state code, including DC, and PR from 2023 |
| `program` | `fee-for-service` or `managed care` |
| `year`, `quarter` | When the payment was made |
| `units` | Units paid for, such as tablets, milliliters or vials |
| `prescriptions` | Number of prescriptions |
| `amount_paid` | Total paid in dollars, before rebates, by Medicaid and other payers |

## Supporting tables

| File | One row is |
| :--- | :--- |
| `fda_products.parquet` | An FDA product, with its market, strength and approval date |
| `drug_products.parquet` | A product code and an FDA product it can be |
| `listings.parquet` | A product code, quarter, category (`S` and `I` are brands, `N` is not) and unit type in Medicaid's product list |
| `same_strength.parquet` | Two strengths in one market that are the same but written differently, such as 1% and 10MG/ML |
| `link_quality.csv` | A year, with the share of rows, prescriptions and dollars on known products |

The view `drug_price_panel` ([`sql/08_panel.sql`](../sql/08_panel.sql)) joins the state payments to `drugs` and `brand_markets`.
