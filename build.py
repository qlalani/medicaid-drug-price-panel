"""Build the panel: run each SQL file in order, check the result, then save it.

    uv run build.py                    # reads data/raw
    uv run build.py --raw /other/path  # reads the raw files from another folder
"""

import argparse
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).parent
PUBLISHED = ROOT / "data" / "published"

# Every query must return zero rows.
CHECKS = {
    "drug codes are unique": "SELECT ndc FROM drugs GROUP BY ndc HAVING count(*) > 1",
    "drug codes have 11 digits": r"SELECT ndc FROM drugs WHERE NOT regexp_full_match(ndc, '\d{11}')",
    "one payment row per state, program, drug and quarter": """
        SELECT ndc FROM medicaid_payments
        GROUP BY ndc, state, program, year, quarter HAVING count(*) > 1""",
    "no missing keys or programs": """
        SELECT ndc FROM medicaid_payments
        WHERE ndc IS NULL OR state IS NULL OR program IS NULL OR year IS NULL OR quarter IS NULL""",
    "all eight quarters are present": """
        SELECT count(DISTINCT (year, quarter)) AS n FROM medicaid_payments HAVING n <> 8""",
    "the join adds no rows": """
        SELECT 1 WHERE (SELECT count(*) FROM drug_price_panel)
                    <> (SELECT count(*) FROM medicaid_payments SEMI JOIN drugs USING (ndc))""",
}


def build(raw: Path, con: duckdb.DuckDBPyConnection) -> None:
    for path in sorted((ROOT / "sql").glob("*.sql")):
        start = time.time()
        sql = path.read_text().replace("{raw}", str(raw))
        con.execute(sql.replace("{reference}", str(ROOT / "data" / "reference")))
        print(f"{path.name:<32}{time.time() - start:5.1f}s")


def check(con: duckdb.DuckDBPyConnection) -> None:
    for name, sql in CHECKS.items():
        bad = len(con.execute(sql).fetchall())
        if bad:
            raise SystemExit(f"FAILED: {name} ({bad} rows)")
        print(f"ok: {name}")


def publish(con: duckdb.DuckDBPyConnection) -> None:
    PUBLISHED.mkdir(parents=True, exist_ok=True)
    options = "(FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 19)"
    for table in ("drugs", "first_generic_markets"):
        con.execute(f"COPY {table} TO '{PUBLISHED / table}.parquet' {options}")
    for year in (2022, 2023):
        con.execute(f"""COPY (SELECT * FROM medicaid_payments WHERE year = {year}
                              ORDER BY ndc, state, program, quarter)
                        TO '{PUBLISHED}/medicaid_payments_{year}.parquet' {options}""")
    con.execute(f"COPY link_quality TO '{PUBLISHED}/link_quality.csv' (HEADER)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, default=ROOT / "data" / "raw")
    raw = parser.parse_args().raw
    with duckdb.connect() as con:
        build(raw, con)
        check(con)
        publish(con)
        print(con.sql("SELECT * FROM link_quality"))
