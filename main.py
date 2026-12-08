import json
from sys import prefix

import pandas as pd
import plotly.express as px

JSON_PATH = "./assets/formasi_full.json"

KEYWORD_JTEAM = [
    "Jawa Timur", "Jatim", "Surabaya", "Malang", "Sidoarjo", "Gresik", "Mojokerto",
    "Kediri", "Blitar", "Madiun", "Pasuruan", "Probolinggo", "Jember", "Banyuwangi",
    "Bojonegoro", "Tuban", "Lamongan", "Jombang", "Nganjuk", "Ngawi", "Magetan",
    "Ponorogo", "Pacitan", "Trenggalek", "Tulungagung", "Lumajang", "Bondowoso",
    "Situbondo", "Bangkalan", "Sampang", "Pamekasan", "Sumenep",
]
PATTERN = "|".join(KEYWORD_JTEAM)

# BKN infographic as of 4 Dec 2026: (agency, applicants, submitted)
BKN_DATA = [
    ("Kementerian Kehutanan", 97788, 36262),
    ("Kementerian Hukum", 67288, 28817),
    ("Kementerian Hak Asasi Manusia", 51403, 21761),
    ("Kementerian Imigrasi dan Pemasyarakatan", 62059, 20454),
    ("Badan Pengawasan Keuangan dan Pembangunan", 29724, 11784),
    ("Kementerian Koperasi", 27315, 11208),
    ("Kementerian Pertanian", 26942, 9456),
    ("Badan Pusat Statistik", 28378, 9191),
    ("Badan Pemeriksa Keuangan", 25861, 7770),
    ("Kementerian Kelautan dan Perikanan", 16415, 6169),
    ("Badan Gizi Nasional", 21353, 5639),
    ("Kementerian Keuangan", 11426, 4093),
    ("Mahkamah Agung RI", 29982, 4013),
    ("Kementerian Kesehatan", 12074, 3577),
    ("Kementerian Pendidikan Dasar dan Menengah", 18442, 3242),
    ("Kementerian Agama", 8395, 3049),
    ("Kepolisian Negara", 8329, 1698),
    ("Badan Siber dan Sandi Negara", 16337, 1426),
    ("Kementerian Kependudukan Dan Pembangunan Keluarga/BKKBN", 4641, 1024),
    ("Kejaksaan Republik Indonesia", 2811, 345),
    ("Kementerian Luar Negeri", 1620, 294),
    ("Badan Intelijen Negara", 1963, 154),
]

# name in BKN infographic -> name in the JSON (only the ones that differ)
BKN_NAME_FIXES = {
    "Kementerian Kependudukan Dan Pembangunan Keluarga/BKKBN":
    "Kementerian Kependudukan Dan Pembangunan Keluarga/Badan Kependudukan Dan Keluarga Berencana Nasional",
}


# ---------- loading ----------

def load_data(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return pd.DataFrame(data["data"])


def load_bkn():
    bkn = pd.DataFrame(BKN_DATA, columns=["instansi", "applicants", "submitted"])
    bkn["instansi"] = bkn["instansi"].replace(BKN_NAME_FIXES)
    return bkn


# ---------- filtering and summarizing ----------

def shorten(name, max_len=34):
    return name.replace("Kementerian", "Kem.")[:max_len]

def add_crowd_tier(positions):
    positions = positions.copy()
    positions["crowd_tier"] = pd.cut(
        positions["submitted_per_quota"].astype(float),
        bins=[0, 2, 6, float("inf")],
        labels=["low", "medium", "high"],
    )
    return positions

def add_major_count(detail):
    detail = detail.copy()
    detail["major_count"] = (
        detail["nama_pendidikan"].str.split(r"\s*\|\s*", regex=True).str.len()
    )
    return detail

def filter_formations(df, level, majors, formation_type="UMUM", exclude_positions=None):
    result = df[df["group_pendidikan"].str.contains(level, case=False, na=False)]
    result = result[result["jenis_formasi"] == formation_type]

    if exclude_positions:
        pattern = "|".join(exclude_positions)
        result = result[~result["nama_jabatan"].str.contains(pattern, case=False, na=False)]

    major_lists = result["nama_pendidikan"].str.split(r"\s*\|\s*", regex=True)
    matches = major_lists.apply(lambda lst: any(m in lst for m in majors))
    return result[matches]


def flag_east_java(detail):
    detail = detail.copy()
    detail["in_east_java"] = detail["lokasi_formasi"].str.contains(
        PATTERN, case=False, na=False
    )
    detail["east_java_quota"] = detail["jumlah"].where(detail["in_east_java"], 0)
    return detail


def summarize_positions(detail):
    # needs the east_java_quota column, so run flag_east_java first
    return (
        detail.groupby(["instansi", "nama_jabatan"])
        .agg(
            quota=("jumlah", "sum"),
            east_java_quota=("east_java_quota", "sum"),
            location_count=("lokasi_formasi", "nunique"),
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


def filter_salary(positions, salary_max_at_least):
    return positions[positions["salary_max"] >= salary_max_at_least]


# ---------- printing ----------

def print_agencies(agencies, only_relevant=True):
    view = agencies
    if only_relevant:
        view = view[view["major_quota"] > 0]

    view = view[
        ["submitted", "total_quota", "submitted_per_quota", "major_quota", "east_java_quota"]
    ].copy()
    view.index = view.index.map(shorten)
    view.index.name = None

    print(view.sort_values("submitted_per_quota").to_string())


def print_positions(positions, sort_by="salary_max", ascending=False, top=50):
    view = positions.sort_values(sort_by, ascending=ascending).head(top).copy()
    view["instansi"] = view["instansi"].map(shorten)
    view["nama_jabatan"] = view["nama_jabatan"].str.slice(0, 40)
    for col in ["salary_min", "salary_max"]:
        view[col] = (view[col] / 1_000_000).round(1)
    view = view.rename(
        columns={"salary_min": "salary_min(IDR mn)", "salary_max": "salary_max(IDR mn)"}
    )
    print(view.to_string(index=False))


# ---------- charts ----------

def chart_agencies(agencies):
    data = agencies[
        (agencies["major_quota"] > 0) & agencies["submitted_per_quota"].notna()
    ].copy()
    data = data.astype({"submitted": float, "submitted_per_quota": float})
    data["name"] = data.index.map(shorten)

    fig = px.scatter(
        data,
        x="major_quota",
        y="submitted_per_quota",
        text="name",
        hover_data=["submitted", "total_quota", "east_java_quota"],
        title="Quota for your major vs. agency crowdedness",
        labels={
            "major_quota": "Quota for your major",
            "submitted_per_quota": "Submitted per seat (agency average)",
        },
    )
    fig.update_traces(textposition="top center")
    return fig


def chart_positions(positions, top=15):
    data = positions.sort_values("quota", ascending=False).head(top).copy()
    data["label"] = data["instansi"].map(shorten) + " | " + data["nama_jabatan"].str.slice(0, 30)

    fig = px.bar(
        data.sort_values("quota"),
        x="quota",
        y="label",
        orientation="h",
        color="salary_max",
        title="Largest positions by quota (color = max salary)",
        labels={"quota": "Quota", "label": "", "salary_max": "Max salary"},
    )
    return fig


# ---------- main ----------

def main():
    df = load_data(JSON_PATH)
    bkn = load_bkn()

    detail = filter_formations(
        df,
        level="Diploma IV",
        majors=["D-IV TEKNIK INFORMATIKA"],
        exclude_positions=["Polisi Kehutanan"],
    )
    detail = add_major_count(detail)
    detail = flag_east_java(detail)

    agencies = compare_agencies(df, detail, bkn)
    print_agencies(agencies)
    print()

    # positions = summarize_positions(detail)
    # positions = add_competition(positions, agencies)
    # positions = add_crowd_tier(positions)
    # positions = filter_salary(positions, salary_max_at_least=7_000_000)
    # print_positions(
    #     positions,
    #     sort_by=["crowd_tier", "quota", "salary_max"],
    #     ascending=[True, False, False],
    #     top=50,
    # )

    # chart_agencies(agencies).show()
    # chart_positions(positions).show()

    prefix = df["jabatan_kode"].str[:2]
    print(prefix.value_counts())
    for p in prefix.unique():
        print(p, df.loc[prefix == p, "nama_jabatan"].drop_duplicates().head(20).tolist())


if __name__ == "__main__":
    main()