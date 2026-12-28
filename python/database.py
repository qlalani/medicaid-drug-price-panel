"""Opens the working database and writes Python rows to a table."""
import duckdb


def connect():
    con = duckdb.connect("work/panel.duckdb")
    con.execute("set memory_limit='3GB'; set threads=4; set preserve_insertion_order=true")
    return con


def save(con, table, rows):
    """rows is a list of dictionaries with the same keys."""
    names = list(rows[0])
    con.execute(f"create or replace table {table} as select " + ", ".join(f'unnest(${i + 1}) as "{n}"' for i, n in enumerate(names)),
                [[r[n] for r in rows] for n in names])
