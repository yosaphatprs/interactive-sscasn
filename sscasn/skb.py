"""SKB (Seleksi Kompetensi Bidang) test method per agency, from a curated CSV."""

import warnings

import pandas as pd

UNKNOWN_METHOD = "UNKNOWN"
SKB_METHODS = ["CAT_CONFIRMED", "CAT_REPORTED", "CAT_PLUS_OTHER", "NON_CAT", UNKNOWN_METHOD]
SKB_SOURCE_TYPES = ["official", "news"]
SKB_COLUMNS = [
    "instansi", "method", "additional_tests", "source_url", "source_type", "checked_date", "notes",
]


def load_skb_methods(path):
    return pd.read_csv(path, dtype=str)[SKB_COLUMNS]


def validate_skb_methods(skb, df):
    """Warn (do not raise) about rows that would silently mis-merge or are not curated properly."""
    known = set(df["instansi"].dropna())
    for name in skb.loc[~skb["instansi"].isin(known), "instansi"]:
        warnings.warn(f"skb_method: instansi not in formation data: {name!r}")

    for name in skb.loc[skb["instansi"].duplicated(), "instansi"].unique():
        warnings.warn(f"skb_method: duplicated instansi: {name!r}")

    bad_method = skb[~skb["method"].isin(SKB_METHODS)]
    for name, value in zip(bad_method["instansi"], bad_method["method"]):
        warnings.warn(f"skb_method: invalid method {value!r} for {name!r}")

    bad_source = skb[skb["source_type"].notna() & ~skb["source_type"].isin(SKB_SOURCE_TYPES)]
    for name, value in zip(bad_source["instansi"], bad_source["source_type"]):
        warnings.warn(f"skb_method: invalid source_type {value!r} for {name!r}")

    curated = skb[skb["method"] != UNKNOWN_METHOD]
    missing_source = curated[curated["source_url"].isna() | curated["checked_date"].isna()]
    for name in missing_source["instansi"]:
        warnings.warn(f"skb_method: curated row without source_url/checked_date: {name!r}")


def agencies_without_skb_row(skb, df):
    """instansi in the formation data with no row in the SKB CSV (they merge as UNKNOWN)."""
    return sorted(set(df["instansi"].dropna()) - set(skb["instansi"].dropna()))


def add_skb_method(positions, skb):
    columns = skb[["instansi", "method", "additional_tests"]].rename(
        columns={"method": "skb_method", "additional_tests": "skb_additional_tests"}
    )
    result = positions.merge(columns, on="instansi", how="left")
    assert len(result) == len(positions), (
        f"add_skb_method: row count changed {len(positions)} -> {len(result)} (duplicated instansi?)"
    )
    result["skb_method"] = result["skb_method"].fillna(UNKNOWN_METHOD)
    return result


def add_full_cat_listings(positions, full_cat):
    """Use position-level full-CAT listings without changing unrelated agency methods."""
    listed = full_cat[["instansi", "nama_jabatan"]].drop_duplicates().copy()
    listed["full_cat_listed"] = True
    result = positions.merge(
        listed, on=["instansi", "nama_jabatan"], how="left", validate="many_to_one"
    )
    matched = result["full_cat_listed"].fillna(False)
    result.loc[matched, "skb_method"] = "CAT_REPORTED"
    guru_only = result["skb_additional_tests"].str.contains("JF Guru", case=False, na=False)
    non_guru = ~result["nama_jabatan"].str.contains("Guru", case=False, na=False)
    result.loc[matched & guru_only & non_guru, "skb_additional_tests"] = pd.NA
    return result.drop(columns="full_cat_listed")
