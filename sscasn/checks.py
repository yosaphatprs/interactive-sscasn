"""Sanity checks on the D-IV Teknik Informatika pipeline.

Run standalone with: uv run python -m sscasn.checks
"""

import contextlib
import io

import pandas as pd

from .analysis import add_major_count, flag_east_java, summarize_positions
from .config import JSON_PATH
from .filters import filter_formations
from .loading import load_data
from .salary import estimate_monthly_income
from .skb import add_full_cat_listings

EXPECTED_FORMATION_ROWS = 264
EXPECTED_POSITIONS = 31  # before the salary filter


def run_sanity_checks(df):
    detail = filter_formations(
        df,
        level="Diploma IV",
        majors=["D-IV TEKNIK INFORMATIKA"],
        exclude_positions=["Polisi Kehutanan"],
    )
    assert len(detail) == EXPECTED_FORMATION_ROWS, (
        f"filter_formations: expected {EXPECTED_FORMATION_ROWS} rows, got {len(detail)}"
    )

    positions = summarize_positions(flag_east_java(add_major_count(detail)))
    assert len(positions) == EXPECTED_POSITIONS, (
        f"summarize_positions: expected {EXPECTED_POSITIONS} positions, got {len(positions)}"
    )


def check_jabatan_category_filter():
    """JF and JP filters select code prefixes without changing the all-category default."""
    rows = pd.DataFrame({
        "group_pendidikan": ["Diploma IV"] * 3,
        "jenis_formasi": ["UMUM"] * 3,
        "jabatan_kode": ["JF001", "JP001", "JF002"],
        "nama_jabatan": ["Auditor", "Penelaah", "Analis"],
        "nama_pendidikan": ["D-IV TEKNIK INFORMATIKA"] * 3,
    })
    all_rows = filter_formations(rows, "Diploma IV", ["D-IV TEKNIK INFORMATIKA"])
    jf_rows = filter_formations(
        rows, "Diploma IV", ["D-IV TEKNIK INFORMATIKA"], jabatan_category="JF"
    )
    jp_rows = filter_formations(
        rows, "Diploma IV", ["D-IV TEKNIK INFORMATIKA"], jabatan_category="JP"
    )
    assert len(all_rows) == 3, f"all jabatan categories: expected 3 rows, got {len(all_rows)}"
    assert jf_rows["jabatan_kode"].tolist() == ["JF001", "JF002"]
    assert jp_rows["jabatan_kode"].tolist() == ["JP001"]


def check_location_aggregation():
    """Position summaries retain their distinct formation locations without duplicating quota."""
    detail = pd.DataFrame({
        "instansi": ["A", "A", "A"],
        "nama_jabatan": ["Pranata Komputer", "Pranata Komputer", "Pranata Komputer"],
        "jumlah": [1, 2, 1],
        "east_java_quota": [0, 1, 1],
        "lokasi_formasi": ["Unit B", "Unit A", "Unit A"],
        "penghasilan_min": [1, 1, 1],
        "penghasilan_max": [2, 2, 2],
        "major_count": [1, 1, 1],
    })
    position = summarize_positions(detail).iloc[0]
    assert position["location"] == "Unit A; Unit B", position["location"]
    assert position["location_count"] == 2, position["location_count"]
    assert position["quota"] == 4, position["quota"]


def check_full_cat_listing_method():
    """Only positions present in the full-CAT snapshot override the agency method."""
    positions = pd.DataFrame({
        "instansi": ["A", "B", "B"],
        "nama_jabatan": ["Pranata Komputer", "Guru Ahli Pertama", "Perencana Ahli Pertama"],
        "skb_method": ["UNKNOWN", "CAT_PLUS_OTHER", "CAT_PLUS_OTHER"],
        "skb_additional_tests": [pd.NA, "JF Guru: teaching practice", "JF Guru: teaching practice"],
    })
    full_cat = pd.DataFrame({
        "instansi": ["A", "B"],
        "nama_jabatan": ["Pranata Komputer", "Perencana Ahli Pertama"],
    })
    result = add_full_cat_listings(positions, full_cat)
    assert result["skb_method"].tolist() == ["CAT_REPORTED", "CAT_PLUS_OTHER", "CAT_REPORTED"]
    assert pd.isna(result.loc[2, "skb_additional_tests"])
    assert result.loc[1, "skb_additional_tests"] == "JF Guru: teaching practice"


def check_income_estimate():
    """estimate_monthly_income on synthetic inputs (fake numbers, no CSV files needed)."""
    positions = pd.DataFrame({
        "instansi": ["A", "A"],
        "nama_jabatan": ["Pranata Komputer Ahli Pertama", "PENELAAH TEKNIS KEBIJAKAN"],
        "salary_min": [1.0, 1.0],
    })
    basic = pd.DataFrame({"golongan": ["III/a"], "service_years_from": [0.0],
                          "service_years_to": [1.0], "basic_salary": [100.0]})
    tukin = pd.DataFrame({"instansi": ["A"], "job_class": ["8"], "amount": [10.0]})
    job_class = pd.DataFrame({"instansi": ["A", "A"], "nama_jabatan": positions["nama_jabatan"],
                              "job_class": ["8", "8"]})
    functional = pd.DataFrame({"nama_jabatan_base": ["Pranata Komputer"],
                               "level": ["Ahli Pertama"], "amount": [1.0]})
    with contextlib.redirect_stdout(io.StringIO()):
        result = estimate_monthly_income(positions, basic, tukin, job_class, functional)
    income = result["estimated_income"]
    # executor (JP) position has no functional allowance row -> NaN, not basic + tukin
    assert income.iloc[0] == 111.0 and pd.isna(income.iloc[1]), f"income estimate: {income.tolist()}"


if __name__ == "__main__":
    check_jabatan_category_filter()
    check_location_aggregation()
    check_full_cat_listing_method()
    check_income_estimate()
    run_sanity_checks(load_data(JSON_PATH))
    print(f"OK: {EXPECTED_FORMATION_ROWS} formation rows, {EXPECTED_POSITIONS} positions")
