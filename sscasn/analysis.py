"""Derived columns and per-position / per-agency summaries."""

import pandas as pd

from .config import CROWD_TIER_BINS, CROWD_TIER_LABELS, EAST_JAVA_PATTERN
from .filters import MAJOR_SEPARATOR


def add_major_count(detail):
    detail = detail.copy()
    detail["major_count"] = (
        detail["nama_pendidikan"].str.split(MAJOR_SEPARATOR, regex=True).str.len()
    )
    return detail


def flag_east_java(detail):
    detail = detail.copy()
    detail["in_east_java"] = detail["lokasi_formasi"].str.contains(
        EAST_JAVA_PATTERN, case=False, na=False
    )
    detail["east_java_quota"] = detail["jumlah"].where(detail["in_east_java"], 0)
    return detail


def summarize_positions(detail):
    # needs major_count and east_java_quota: run add_major_count and flag_east_java first
    return (
        detail.groupby(["instansi", "nama_jabatan"])
        .agg(
            quota=("jumlah", "sum"),
            east_java_quota=("east_java_quota", "sum"),
            location_count=("lokasi_formasi", "nunique"),
            location=("lokasi_formasi", lambda values: "; ".join(sorted(values.dropna().unique()))),
            salary_min=("penghasilan_min", "min"),
            salary_max=("penghasilan_max", "max"),
            major_count=("major_count", "max"),
        )
        .reset_index()
    )


def compare_agencies(df, detail, bkn):
    total_quota = df.groupby("instansi")["jumlah"].sum().rename("total_quota")
    major_quota = detail.groupby("instansi")["jumlah"].sum().rename("major_quota")
    east_java_quota = detail.groupby("instansi")["east_java_quota"].sum().rename("east_java_quota")

    table = (
        total_quota.to_frame()
        .join([major_quota, east_java_quota])
        .join(bkn.set_index("instansi"))
        .fillna({"major_quota": 0, "east_java_quota": 0})
        .astype(
            {
                "total_quota": int,
                "major_quota": int,
                "east_java_quota": int,
                "applicants": "Int64",
                "submitted": "Int64",
            }
        )
    )
    table["submitted_per_quota"] = (table["submitted"] / table["total_quota"]).round(1)
    return table


def add_competition(positions, agencies):
    ratios = agencies[["submitted_per_quota"]].reset_index()
    return positions.merge(ratios, on="instansi", how="left")


def add_crowd_tier(positions):
    positions = positions.copy()
    positions["crowd_tier"] = pd.cut(
        positions["submitted_per_quota"].astype(float),
        bins=CROWD_TIER_BINS,
        labels=CROWD_TIER_LABELS,
    )
    return positions
