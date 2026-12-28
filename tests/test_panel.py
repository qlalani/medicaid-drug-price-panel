"""Checks on the code conversion and the published files. Run: uv run pytest

build.py runs its own checks on all years. These run on the files kept in the repo, without the raw downloads.
"""

import re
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


def one(con, sql):
    return con.execute(sql).fetchone()[0]


@pytest.mark.parametrize("fda, medicaid", [
    ("0002-3229", "000023229"),     # 4-4
    ("63323-450", "633230450"),     # 5-3
    ("51672-4146", "516724146"),    # 5-4
])
def test_code_conversion(fda, medicaid):
    macro = re.search(r"create or replace macro to_ndc9.*?;", (ROOT / "sql/01_load.sql").read_text(), re.S)[0]
    con = duckdb.connect()
    con.execute(macro)
    assert con.execute("select to_ndc9(?)", [fda]).fetchone()[0] == medicaid


def test_keys_are_unique(con):
    assert one(con, "select count(*) - count(distinct ndc9) from drugs") == 0
    assert one(con, "select count(*) - count(distinct market_id) from brand_markets") == 0
    assert one(con, "select count(*) - count(distinct (ndc, year, quarter)) from national_payments") == 0
    assert one(con, "select count(*) - count(distinct (ndc, state, program, year, quarter)) from state_payments") == 0


def test_join_does_not_change_totals(con):
    assert one(con, "select sum(amount_paid) from drug_price_panel") == one(
        con, "select sum(amount_paid) from state_payments where left(ndc, 9) in (select ndc9 from drugs)")


def test_national_totals_are_kept_apart_from_states(con):
    assert one(con, "select count(*) from state_payments where state = 'XX'") == 0
    assert one(con, "select count(distinct state) from state_payments") == 52


def test_every_quarter_is_present(con):
    assert con.execute("select count(distinct (year, quarter)), min(year), max(year) from national_payments").fetchone() == (62, 2011, 2026)


def test_most_dollars_match_a_known_product(con):
    file = ROOT / "data" / "published" / "link_quality.csv"
    assert one(con, f"select min(pct_dollars_matched) from '{file}' where year >= 2014") > 99


@pytest.mark.parametrize("ndc9, name, application", [
    ("516724146", "PHENYTOIN", 200565),     # Medicaid's file first said 20056, a U.S. Army atropine inhaler
    ("000023229", "ATOMOXETINE", 21411),    # Strattera
    ("000933545", "ATOMOXETINE", 79022),    # Teva's generic
])
def test_known_products_are_linked_correctly(con, ndc9, name, application):
    assert con.execute("select ingredient, application from drugs where ndc9 = ?", [ndc9]).fetchone() == (name, application)


def test_similar_numbers_are_not_confused(con):
    # Orgovyx is 214621 and Alimta is 21462
    assert one(con, "select count(*) from drugs where name like '%ORGOVYX%' and application = 21462") == 0


@pytest.mark.parametrize("market, quarter", [
    ("ATOMOXETINE HYDROCHLORIDE|CAPSULE|ORAL", "2017Q2"),       # approved in 2010, sold in 2017
    ("PEMETREXED DISODIUM|POWDER|INTRAVENOUS", "2022Q2"),       # Alimta
    ("LENALIDOMIDE|CAPSULE|ORAL", "2022Q1"),                    # Revlimid
])
def test_first_generics_have_the_right_quarter(con, market, quarter):
    assert one(con, f"select first_generic from brand_markets where market_id = '{market}'") == quarter
