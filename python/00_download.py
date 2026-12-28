"""Step 0. Download the raw files into data/raw/ (about 6 GB in total, kept as 1.5 GB). Files already there are skipped.

FDA and Medicaid replace these files over time. This build used the versions of 28 December 2026, so a later download
can give slightly different lists. Give names to fetch only some files: python python/00_download.py ob 2024
"""
import pathlib
import subprocess
import sys
import zipfile

import duckdb

RAW = pathlib.Path("data/raw")
MEDICAID = "https://download.medicaid.gov/data/"
ZIPS = {"ob": "https://www.fda.gov/media/76860/download",                    # Orange Book
        "daf": "https://www.fda.gov/media/89850/download",                   # Drugs@FDA
        "ndc": "https://www.accessdata.fda.gov/cder/ndctext.zip"}            # NDC directory
SALES = {str(y): f"StateDrugUtilizationData-{y}.csv" for y in range(2011, 2020)}
SALES |= {"2020": "sdud2020_updatedJuly2026.csv"} | {str(y): f"sdud{y}_updated11242026.csv" for y in range(2021, 2027)}


def fetch(url, path):
    print("downloading", url, flush=True)
    part = path.with_suffix(".part")
    subprocess.run(["curl", "-sfL", "--retry", "3", "-o", part, url], check=True)
    part.rename(path)


wanted = set(sys.argv[1:]) or {*ZIPS, *SALES, "mdrp"}
RAW.mkdir(exist_ok=True)
for name, url in ZIPS.items():
    if name in wanted and not (RAW / name).exists():
        fetch(url, RAW / f"{name}.zip")
        zipfile.ZipFile(RAW / f"{name}.zip").extractall(RAW / name)
if "mdrp" in wanted and not (RAW / "mdrp_q3_2026.csv").exists():             # Medicaid drug rebate product file
    fetch(MEDICAID + "drugproducts-q3-2026.csv", RAW / "mdrp_q3_2026.csv")
for year, name in SALES.items():                                             # State Drug Utilization Data, one large file a year
    out, csv = RAW / f"sdud_{year}.parquet", RAW / f"sdud_{year}.csv"
    if year in wanted and not out.exists():
        fetch(MEDICAID + name, csv)
        source = f"read_csv('{csv}', header = true, all_varchar = true)"
        duckdb.sql(f"copy (from {source}) to '{out}' (format parquet, compression zstd)")
        rows = duckdb.sql(f"select (select count(*) from {source}), (select count(*) from '{out}')").fetchone()
        assert rows[0] == rows[1] > 1e6, f"{year}: the copy does not match the download"
        csv.unlink()
