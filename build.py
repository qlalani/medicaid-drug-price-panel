"""Build the panel: run each step in order, check the result, then save it.

    uv run python/00_download.py   # fetch the raw files (about 6 GB, kept as 1.5 GB)
    uv run build.py                # about a minute
"""
import os
import pathlib
import runpy
import sys
import time

ROOT = pathlib.Path(__file__).parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / "python"))
from database import connect  # noqa: E402

START = time.time()
IN_REPO = (2022, 2023)              # state files kept in the repo. The other years are built in data/states/ but are too large to store.
SMALL = ("drugs", "fda_products", "drug_products", "same_strength", "listings", "brand_markets", "national_payments")

# Every query must return zero rows.
CHECKS = {
    "each product code has one row": "select ndc9 from drugs group by 1 having count(*) > 1",
    "product codes have 9 digits": r"select ndc9 from drugs where not regexp_full_match(ndc9, '\d{9}')",
    "each market has one row": "select market_id from brand_markets group by 1 having count(*) > 1",
    "one payment row per state, program, drug and quarter": """
        select ndc from state_payments group by ndc, state, program, year, quarter having count(*) > 1""",
    "no missing keys or programs": """
        select ndc from state_payments where ndc is null or state is null or program is null or year is null or quarter is null""",
    "every quarter from 2011Q1 to 2026Q2 is present": """
        select count(distinct (year, quarter)) as n from state_payments having n <> 62""",
    "the join adds no rows": """
        select 1 where (select count(*) from drug_price_panel)
            <> (select count(*) from state_payments where left(ndc, 9) in (select ndc9 from drugs))""",
    # The national rows hold the small counts hidden for single states, so they can never be below the visible states.
    "national counts are never below the states": """
        with s as (select ndc, year, quarter, sum(prescriptions) as rx from state_payments where length(ndc) = 11 group by all)
        select ndc from s left join national_payments n using (ndc, year, quarter) where coalesce(n.prescriptions, 0) < s.rx""",
}


def say(text):
    print(f"{time.time() - START:5.0f}s  {text}", flush=True)


def sql(name):
    with connect() as con:
        con.execute((ROOT / "sql" / f"{name}.sql").read_text())
    say(name)


def python(name):
    runpy.run_path(f"python/{name}.py")
    say(name)


def check():
    with connect() as con:
        for name, query in CHECKS.items():
            bad = len(con.execute(query).fetchall())
            if bad:
                raise SystemExit(f"FAILED: {name} ({bad} rows)")
            say("ok: " + name)


def publish():
    options = "(format parquet, compression zstd, compression_level 19)"
    with connect() as con:
        for table in SMALL:
            con.execute(f"copy (from {table}) to 'data/published/{table}.parquet' {options}")
        con.execute("copy link_quality to 'data/published/link_quality.csv' (header)")
        for (year,) in con.execute("select distinct year from link_quality order by 1").fetchall():
            folder, level = ("data/published", options) if year in IN_REPO else ("data/states", "(format parquet, compression zstd)")
            con.execute(f"""copy (from state_payments where year = {year} order by ndc, state, program, quarter)
                            to '{folder}/medicaid_payments_{year}.parquet' {level}""")
        say("published")
        print(con.sql("from link_quality"))


if __name__ == "__main__":
    for folder in ("work", "data/states", "data/published"):
        pathlib.Path(folder).mkdir(parents=True, exist_ok=True)
    sql("01_load")
    python("02_products")
    python("03_link")
    for step in ("04_markets", "05_first_generics", "06_payments", "07_publish", "08_panel"):
        sql(step)
    check()
    publish()
