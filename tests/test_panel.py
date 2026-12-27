"""Checks on the code conversion and the published files. Run: uv run pytest"""

import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from examples.run import connect  # noqa: E402


@pytest.fixture(scope="module")
def con():
    return connect()


@pytest.fixture(scope="module")
def macro():
    """Load only the code-conversion macro from the SQL file."""
    con = duckdb.connect()
    con.execute((ROOT / "sql" / "02_drugs.sql").read_text().split(";")[0])
    return lambda code: con.execute("SELECT to_ndc11(?)", [code]).fetchone()[0]


@pytest.mark.parametrize("fda, medicaid", [
    ("0002-0152-01", "00002015201"),   # 4-4-2
    ("12345-678-90", "12345067890"),   # 5-3-2
    ("12345-6789-1", "12345678901"),   # 5-4-1
    ("1234-567-89", None),             # too short
    ("not a code", None),
    (None, None),
])
def test_code_conversion(macro, fda, medicaid):
    assert macro(fda) == medicaid


def one(con, sql):
    return con.execute(sql).fetchone()[0]


def test_keys_are_unique(con):
    assert one(con, "SELECT count(*) - count(DISTINCT ndc) FROM drugs") == 0
    assert one(con, """SELECT count(*) - count(DISTINCT (ndc, state, program, year, quarter))
                       FROM medicaid_payments""") == 0


def test_join_does_not_change_totals(con):
    direct = one(con, "SELECT sum(amount_paid) FROM medicaid_payments SEMI JOIN drugs USING (ndc)")
    assert one(con, "SELECT sum(amount_paid) FROM drug_price_panel") == direct


def test_national_totals_are_excluded(con):
    assert one(con, "SELECT count(*) FROM medicaid_payments WHERE state = 'XX'") == 0
    assert one(con, "SELECT count(DISTINCT state) FROM medicaid_payments") == 52


def test_most_dollars_match_an_fda_drug(con):
    file = ROOT / "data" / "published" / "link_quality.csv"
    assert one(con, f"SELECT min(pct_dollars_matched) FROM '{file}'") > 95


def test_first_generics_include_known_case(con):
    assert one(con, """SELECT count(*) FROM first_generic_markets
                       WHERE ingredient = 'pemetrexed disodium'""") == 1
