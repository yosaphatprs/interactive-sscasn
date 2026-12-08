"""Salary: reported-salary diagnostics, tukin flag and estimated monthly income.

penghasilan_min = basic salary (plus tukin when the agency already set it), without family
allowance; penghasilan_max may include family allowance. A penghasilan_min equal to a bare
PP 5/2024 basic salary means tukin is NOT included, so real income is UNKNOWN, not low.

Print the threshold diagnostics with: uv run python -m sscasn.salary
"""

import re

import numpy as np
import pandas as pd

from .config import CPNS_SALARY_SHARE, JSON_PATH, TUKIN_THRESHOLD

# penghasilan_min bins (left-inclusive); fine steps around the 3M-7M zone
SALARY_BINS = [0, 2_500_000, 3_000_000, 3_500_000, 4_000_000, 4_500_000, 5_000_000,
               5_500_000, 6_000_000, 7_000_000, 8_000_000, 10_000_000, float("inf")]
SALARY_CHECK_AGENCIES = [
    "Badan Pusat Statistik",
    "Badan Gizi Nasional",
    "Kementerian Hukum",
    "Badan Pengawasan Keuangan dan Pembangunan",
    "Kementerian Kehutanan",
]

BASIC_SALARY_COLUMNS = [
    "golongan", "service_years_from", "service_years_to", "basic_salary",
    "source_regulation", "source_url",
]
PERFORMANCE_ALLOWANCE_COLUMNS = [
    "instansi", "job_class", "amount", "source_regulation", "source_url", "checked_date",
]
JOB_CLASS_COLUMNS = ["instansi", "nama_jabatan", "job_class", "source_url", "checked_date"]
FUNCTIONAL_ALLOWANCE_COLUMNS = [
    "nama_jabatan_base", "level", "amount", "source_regulation", "source_url", "checked_date",
]

# functional position levels, matched only at the END of nama_jabatan (case-insensitive)
FUNCTIONAL_LEVELS = [
    "Ahli Pertama", "Ahli Muda", "Ahli Madya", "Ahli Utama",
    "Pemula", "Terampil", "Mahir", "Penyelia",
]
LEVEL_PATTERN = r"^(?P<base>.+?)\s+(?P<level>" + "|".join(FUNCTIONAL_LEVELS) + r")\s*$"

ESTIMATE_DETAIL_COLUMNS = [
    "basic_salary_used", "tukin_used", "functional_allowance_used", "estimate_assumptions",
]


# ---- step 1: diagnostics ------------------------------------------------------------------

def salary_distribution(df, bins=SALARY_BINS, column="penghasilan_min"):
    binned = pd.cut(df[column], bins=bins, right=False)
    table = binned.value_counts(sort=False, dropna=False).rename("rows").to_frame()
    table["distinct_values"] = df.groupby(binned, observed=False)[column].nunique()
    table["share_%"] = (table["rows"] / len(df) * 100).round(1)
    return table


def salary_values_between(df, low, high, column="penghasilan_min"):
    values = df[(df[column] >= low) & (df[column] < high)]
    return values.groupby([column, "instansi"]).size().rename("rows").reset_index()


def salary_combinations(df, agencies):
    subset = df[df["instansi"].isin(agencies)]
    return (
        subset.groupby(["instansi", "penghasilan_min", "penghasilan_max"], dropna=False)
        .size()
        .rename("rows")
        .reset_index()
    )


# ---- tukin flag ---------------------------------------------------------------------------

def flag_tukin(positions, threshold=TUKIN_THRESHOLD):
    """has_tukin = salary_min >= threshold. False means income UNKNOWN (bare basic salary), not low."""
    positions = positions.copy()
    positions["has_tukin"] = positions["salary_min"] >= threshold
    return positions


# ---- curated CSV loaders ------------------------------------------------------------------

def _load_curated(path, columns, numeric_columns):
    # dtype=str keeps empty (header-only) files and join keys consistent; numbers converted after
    table = pd.read_csv(path, dtype=str)
    missing = [c for c in columns if c not in table.columns]
    if missing:
        raise ValueError(f"{path}: missing columns {missing}")
    table = table[columns].copy()
    for col in numeric_columns:
        table[col] = pd.to_numeric(table[col], errors="raise").astype(float)
    return table


def load_basic_salary(path):
    return _load_curated(
        path, BASIC_SALARY_COLUMNS, ["service_years_from", "service_years_to", "basic_salary"]
    )


def load_performance_allowance(path):
    return _load_curated(path, PERFORMANCE_ALLOWANCE_COLUMNS, ["amount"])


def load_job_class(path):
    return _load_curated(path, JOB_CLASS_COLUMNS, [])


def load_functional_allowance(path):
    return _load_curated(path, FUNCTIONAL_ALLOWANCE_COLUMNS, ["amount"])


def empty_tables(tables):
    """Names of the curated tables (name -> DataFrame) that have no rows yet."""
    return [name for name, table in tables.items() if table.empty]


# ---- estimate -----------------------------------------------------------------------------

def split_position_level(names):
    """'Pranata Komputer Ahli Pertama' -> ('Pranata Komputer', 'Ahli Pertama').

    Executor (JP) names without a trailing level, and names with a suffix after the level
    (e.g. 'Dokter Ahli Pertama - Dokter (Umum)'), give NaN for both.
    """
    parts = names.str.extract(LEVEL_PATTERN, flags=re.IGNORECASE)
    parts["level"] = parts["level"].str.title()
    return parts.rename(columns={"base": "nama_jabatan_base"})


def lookup_basic_salary(basic_salary, golongan, service_years):
    rows = basic_salary[
        (basic_salary["golongan"] == golongan)
        & (basic_salary["service_years_from"] <= service_years)
        & (basic_salary["service_years_to"] >= service_years)
    ]
    if len(rows) > 1:
        raise ValueError(f"basic_salary: {len(rows)} rows match {golongan} / {service_years} years")
    return rows["basic_salary"].iloc[0] if len(rows) == 1 else np.nan


def _merge_keep_rows(left, right, on, label):
    result = left.merge(right, on=on, how="left")
    assert len(result) == len(left), (
        f"{label}: row count changed {len(left)} -> {len(result)} (duplicated keys in CSV?)"
    )
    return result


def describe_assumptions(golongan, service_years, cpns_share):
    share = (
        f"CPNS share {cpns_share:.0%} of basic salary applied (UNVERIFIED)"
        if cpns_share != 1.0 else "CPNS share not applied (100% basic salary)"
    )
    return f"single (no family allowance), golongan {golongan}, {service_years} years service, {share}"


def estimate_monthly_income(positions, basic_salary, performance_allowance, job_class,
                            functional_allowance, golongan="III/a", service_years=0,
                            cpns_share=CPNS_SALARY_SHARE):
    """basic + tukin + functional allowance; NaN unless every component is known for the row."""
    print(f"WARNING: CPNS_SALARY_SHARE={cpns_share} is UNVERIFIED (commonly cited 80%); "
          "estimated_income is an estimate, not an official figure.")
    result = positions.copy()
    result["basic_salary_used"] = (
        lookup_basic_salary(basic_salary, golongan, service_years) * cpns_share
    )

    classes = job_class[["instansi", "nama_jabatan", "job_class"]]
    result = _merge_keep_rows(result, classes, ["instansi", "nama_jabatan"], "job_class")
    tukin = performance_allowance[["instansi", "job_class", "amount"]].rename(
        columns={"amount": "tukin_used"}
    )
    result = _merge_keep_rows(result, tukin, ["instansi", "job_class"], "performance_allowance")

    result = pd.concat([result, split_position_level(result["nama_jabatan"])], axis=1)
    functional = functional_allowance[["nama_jabatan_base", "level", "amount"]].rename(
        columns={"amount": "functional_allowance_used"}
    )
    result = _merge_keep_rows(
        result, functional, ["nama_jabatan_base", "level"], "functional_allowance"
    )

    result["estimated_income"] = (
        result["basic_salary_used"] + result["tukin_used"] + result["functional_allowance_used"]
    )
    result["estimate_assumptions"] = describe_assumptions(golongan, service_years, cpns_share)
    result = result.drop(columns=["job_class", "nama_jabatan_base", "level"])
    assert len(result) == len(positions)
    return result


def print_salary_report(df, bins=SALARY_BINS, agencies=SALARY_CHECK_AGENCIES):
    print("penghasilan_min distribution:")
    print(salary_distribution(df, bins).to_string())
    print("\npenghasilan_min values in [3M, 7M) by agency:")
    print(salary_values_between(df, 3_000_000, 7_000_000).to_string(index=False))
    print("\n(instansi, penghasilan_min, penghasilan_max) combinations:")
    print(salary_combinations(df, agencies).to_string(index=False))
    for threshold in sorted({TUKIN_THRESHOLD, 5_000_000}):
        below = (df["penghasilan_min"] < threshold).sum()
        print(f"\nrows with penghasilan_min < {threshold:,}: {below}")
    print(f"TUKIN_THRESHOLD in use: {TUKIN_THRESHOLD:,}")


if __name__ == "__main__":
    from .loading import load_data

    print_salary_report(load_data(JSON_PATH))
