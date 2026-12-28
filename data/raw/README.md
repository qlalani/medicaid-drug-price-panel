# Raw files

`uv run python/00_download.py` puts these files here. They take about 1.5 GB and are not stored in the repo.

| File | Source |
| :--- | :--- |
| `sdud_2011.parquet` to `sdud_2026.parquet` | Medicaid State Drug Utilization Data, one file a year |
| `mdrp_q3_2026.csv` | Medicaid Drug Rebate Program product file, 2014Q3 to 2026Q3 |
| `ob/` | FDA Orange Book |
| `daf/` | Drugs@FDA |
| `ndc/` | FDA National Drug Code directory |

The download addresses are in the script. This build used the files of 28 December 2026. Medicaid and the FDA replace them over time, so a later download can give slightly different results.
