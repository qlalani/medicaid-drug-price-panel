"""Run the example queries on the published files."""

from pathlib import Path

import duckdb

ROOT = Path(__file__).parent.parent


def connect() -> duckdb.DuckDBPyConnection:
    """Open the published tables and create the joined panel view."""
    con = duckdb.connect()
    data = ROOT / "data" / "published"
    for table, files in {"drugs": "drugs", "first_generic_markets": "first_generic_markets",
                         "medicaid_payments": "medicaid_payments_*"}.items():
        con.execute(f"CREATE VIEW {table} AS SELECT * FROM '{data}/{files}.parquet'")
    con.execute((ROOT / "sql" / "05_drug_price_panel.sql").read_text())
    return con


if __name__ == "__main__":
    con = connect()
    for query in (ROOT / "examples" / "queries.sql").read_text().split(";"):
        question = [line for line in query.splitlines() if line[:4] in ("-- 1", "-- 2", "-- 3")]
        if question:
            print(question[0].removeprefix("-- "))
            print(con.sql(query))
