# Medicaid Drug Price Panel

What did Medicaid pay for each prescription drug, in each state, in each quarter? Medicaid publishes the payments. The FDA publishes what each drug is. This project links the two into one tested dataset, built in SQL.

| | |
| :--- | :--- |
| **Size** | 4.8 million rows: $198 billion in payments and 1.5 billion prescriptions |
| **Coverage** | 50 states and Washington, D.C. for every quarter of 2022 and 2023, plus Puerto Rico in 2023 |
| **Match rate** | 97% to 98% of dollars matched to an FDA drug |
| **Tools** | SQL (DuckDB), Python to run it, pytest |

## The problem

The two sources write drug codes differently. The FDA uses 10 digits in three layouts, and Medicaid uses 11 digits with no dashes. A simple join misses most drugs, and it does so silently.

| FDA code | Layout | Medicaid code |
| :--- | :--- | :--- |
| `0002-0152-01` | 4-4-2 | `00002015201` |
| `12345-678-90` | 5-3-2 | `12345067890` |
| `12345-6789-1` | 5-4-1 | `12345678901` |

## How it is built

| Step | File | What it does |
| :--- | :--- | :--- |
| 1 | [`sql/01_load_raw.sql`](sql/01_load_raw.sql) | Loads 10.5 million raw rows as text, so codes keep their leading zeros |
| 2 | [`sql/02_drugs.sql`](sql/02_drugs.sql) | Converts drug codes and labels each drug as brand, generic or biologic |
| 3 | [`sql/03_medicaid_payments.sql`](sql/03_medicaid_payments.sql) | Drops hidden rows and the national totals that would double count |
| 4 | [`sql/04_first_generic_markets.sql`](sql/04_first_generic_markets.sql) | Finds drugs whose first generic was approved in 2022 |
| 5 | [`sql/05_drug_price_panel.sql`](sql/05_drug_price_panel.sql) | Joins it all and calculates price per unit |
| 6 | [`sql/06_link_quality.sql`](sql/06_link_quality.sql) | Measures how much of the data matched |

The build stops if a key repeats, a quarter is missing, a code has the wrong length, or a join adds rows.

## What it can answer

**Brand drugs are 10% of prescriptions and 53% of dollars.** Generics are 81% of prescriptions and 13% of dollars.

**Alimta, a cancer drug, fell 60% in average price.** Generics arrived in May 2022, partway through this table.

| Quarter | Price per unit | Change since 2022 Q1 |
| :--- | ---: | ---: |
| 2022 Q1 | $1,478 | |
| 2022 Q4 | $1,106 | −25% |
| 2023 Q2 | $946 | −36% |
| 2023 Q4 | $584 | −60% |

One drug is an example, not a trend. My study of [first generics and brand prices](https://github.com/qlalani/first-generic-brand-prices) uses this panel to test all the brands that faced a first generic, and finds no clear drop on average.

The queries are in [`examples/queries.sql`](examples/queries.sql).

## Run it

You need [uv](https://docs.astral.sh/uv/). The finished files are included, so this works without any downloads:

```bash
uv run examples/run.py   # example queries
uv run pytest            # checks
```

To rebuild from the raw files, see [`data/raw/README.md`](data/raw/README.md), then run `uv run build.py`.

## Limits

- **Prices are before rebates.** Medicaid rebates on brand drugs are large and are not published by drug.
- **Small counts are hidden.** Medicaid hides about half of its rows, those with fewer than 11 prescriptions.
- **The FDA list is from April 2024.** Drugs that had left the market by then do not match.
- **Sale dates come from the FDA list as written.** One Alimta generic shows 2018, before generics really arrived.

Column definitions are in [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md).
