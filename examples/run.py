"""Run the example queries on the published files."""

from pathlib import Path

import duckdb

ROOT = Path(__file__).parent.parent
TABLES = ("drugs", "brand_markets", "national_payments", "fda_products", "drug_products", "listings", "same_strength")


def connect() -> duckdb.DuckDBPyConnection:
    """Open the published tables and create the joined panel view. State payments are 2022 and 2023, the years kept in the repo."""
    con = duckdb.connect()
    data = ROOT / "data" / "published"
    for table in TABLES:
        con.execute(f"create view {table} as from '{data}/{table}.parquet'")
    con.execute(f"create view state_payments as from '{data}/medicaid_payments_*.parquet'")
    con.execute((ROOT / "sql" / "08_panel.sql").read_text())
    return con


if __name__ == "__main__":
    con = connect()
    for query in (ROOT / "examples" / "queries.sql").read_text().split(";"):
        question = [line for line in query.splitlines() if line[:4] in ("-- 1", "-- 2", "-- 3")]
        if question:
            print(question[0].removeprefix("-- "))
            print(con.sql(query))
