# Medicaid Drug Price Panel

What did Medicaid pay for each prescription drug, what is that drug, and when did its first generic arrive? Medicaid publishes the payments. The FDA publishes what each drug is. This project links them into one tested dataset, from 2011 to mid-2026.

| | |
| :--- | :--- |
| **Size** | 73.7 million raw rows become 34.7 million: $1.09 trillion in payments and 10.7 billion prescriptions |
| **Coverage** | 50 states and Washington, D.C. for every quarter from 2011Q1 to 2026Q2, plus Puerto Rico from 2023 |
| **Match rate** | 99.4% of dollars matched to a known product |
| **First generics** | The quarter each brand's first generic went on sale |
| **Tools** | SQL (DuckDB) and Python, pytest |

## The problem

Medicaid's payment file has a drug code and a shortened name. It does not say whether a drug is a brand or a generic, or which generic copies which brand. The link is a chain of two keys:

**drug code → FDA application number → ingredient, form, strength, brand or generic**

| | Strattera 40 mg | Teva's generic |
| :--- | :--- | :--- |
| Drug code in Medicaid's payments | `00002-3229` | `00093-3545` |
| FDA application number, from Medicaid's product list | `021411` | `079022` |
| What the FDA approved | Brand, atomoxetine capsule | Generic, atomoxetine capsule |

They meet at the same ingredient, form and route, so they are one market. The generic's first sale, 2017Q2, dates the launch. The FDA had approved a generic in 2010, but nobody could buy one for almost seven years.

Three things go wrong in the crosswalk:

- **The same code is written two ways.** Medicaid writes `00002322930`. The FDA writes `0002-3229`.
- **Zeros come and go.** One application appears as 21411, 0021411 and 021411. They are compared as whole numbers.
- **Some numbers are wrong.** Medicaid's list gave one phenytoin tablet the number of a U.S. Army inhaler until 2018. So the drug name has to fit the application too.

## How it is built

| Step | File | What it does |
| :--- | :--- | :--- |
| 1 | [`sql/01_load.sql`](sql/01_load.sql) | Loads the raw files as text, and adds up the national totals |
| 2 | [`python/02_products.py`](python/02_products.py) | One row per FDA product, with its market: ingredient, form, route and equivalence group |
| 3 | [`python/03_link.py`](python/03_link.py) | The crosswalk: links each drug code to one FDA application and says what it is |
| 4 | [`sql/04_markets.sql`](sql/04_markets.sql) | When each drug was on sale, and which products could replace each brand |
| 5 | [`sql/05_first_generics.sql`](sql/05_first_generics.sql) | Dates each brand's first generic, and counts what sold before it |
| 6 | [`sql/06_payments.sql`](sql/06_payments.sql) | State payments, without hidden rows or the national totals that would double count |
| 7 | [`sql/07_publish.sql`](sql/07_publish.sql) | The published tables, and how much of the money matched |
| 8 | [`sql/08_panel.sql`](sql/08_panel.sql) | The finished panel: payments joined to drugs, with price per unit |

The build stops if a key repeats, a quarter is missing, a join adds rows, or a national count is below the states.

## What it can answer

**Brands are 9% of prescriptions and 57% of dollars.** Generics are 76% of prescriptions and 10% of dollars (2025). Biologics such as Humira are counted separately.

**Alimta, a cancer drug, fell 64% in average price.** Generics arrived in May 2022.

| Quarter | Price per unit | Change since 2022 Q1 |
| :--- | ---: | ---: |
| 2022 Q1 | $1,483 | |
| 2022 Q4 | $1,082 | −27% |
| 2023 Q2 | $915 | −38% |
| 2023 Q4 | $539 | −64% |

One drug is an example, not a trend. My study of [first generics and brand prices](https://github.com/qlalani/first-generic-brand-prices) uses this panel to follow 157 brands. Most did not get cheaper.

The queries are in [`examples/queries.sql`](examples/queries.sql).

## Run it

You need [uv](https://docs.astral.sh/uv/). The finished files are included, so this works without any downloads:

```bash
uv run examples/run.py   # example queries
uv run pytest            # checks
```

To rebuild everything (about 6 GB of downloads, then a minute and a half):

```bash
uv run python/00_download.py
uv run build.py
```

National payments for all years are in the repo. State payments are kept for 2022 and 2023 only, because all years take 280 MB. The build writes the others to `data/states/`.

## Limits

- **Prices are before rebates.** Medicaid rebates on brand drugs are large and are not published by drug.
- **Small counts are hidden by state.** Medicaid hides about half of its state rows, those with fewer than 11 prescriptions. The national totals include them.
- **Early years match less well.** Medicaid's product list starts in 2014. In 2011, 96.9% of dollars match. From 2014 on it is over 99%.
- **Some calls were made by hand.** They are listed with reasons in [`data/manual_rulings.csv`](data/manual_rulings.csv).
- **First-generic dates were checked by hand for the study's years only,** mid-2016 to 2022. Use the counts in `brand_markets` to judge the others.

Column definitions are in [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md).

## Versions

Version 1 (2022 and 2023 only) matched codes to an April 2024 copy of the FDA directory and used a list of 2022 approvals to find first generics. It matched 97.6% of dollars and missed launches such as Revlimid and Vimpat. Version 2 replaces both. The payment rows for 2022 and 2023 did not change. The linking code was rebuilt with AI tools and checked against FDA records.
