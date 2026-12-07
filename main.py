import json
import pandas as pd

PATH_JSON = "./assets/formasi_full.json"

KEYWORD_JTEAM = [
    "Jawa Timur", "Jatim", "Surabaya", "Malang", "Sidoarjo", "Gresik", "Mojokerto",
    "Kediri", "Blitar", "Madiun", "Pasuruan", "Probolinggo", "Jember", "Banyuwangi",
    "Bojonegoro", "Tuban", "Lamongan", "Jombang", "Nganjuk", "Ngawi", "Magetan",
    "Ponorogo", "Pacitan", "Trenggalek", "Tulungagung", "Lumajang", "Bondowoso",
    "Situbondo", "Bangkalan", "Sampang", "Pamekasan", "Sumenep",
]
PATTERN = "|".join(KEYWORD_JTEAM)

# Last update: 4 Desember 2026 (IG BKN)
DATA_BKN = [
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

NAMA_BKN_KE_JSON = {
    "Kementerian Kependudukan Dan Pembangunan Keluarga/BKKBN":
    "Kementerian Kependudukan Dan Pembangunan Keluarga/Badan Kependudukan Dan Keluarga Berencana Nasional",
}


def muat_data(path):
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return pd.DataFrame(data["data"])


def muat_bkn():
    bkn = pd.DataFrame(DATA_BKN, columns=["instansi", "pelamar", "submit"])
    bkn["instansi"] = bkn["instansi"].replace(NAMA_BKN_KE_JSON)
    return bkn


def saring_formasi(df, jenjang, prodi, jenis_formasi="UMUM", buang_jabatan=None):
    hasil = df[df["group_pendidikan"].str.contains(jenjang, case=False, na=False)]
    hasil = hasil[hasil["jenis_formasi"] == jenis_formasi]

    if buang_jabatan:
        pola = "|".join(buang_jabatan)
        hasil = hasil[~hasil["nama_jabatan"].str.contains(pola, case=False, na=False)]

    daftar = hasil["nama_pendidikan"].str.split(r"\s*\|\s*", regex=True)
    cocok = daftar.apply(lambda d: any(p in d for p in prodi))
    return hasil[cocok]


def ringkas_formasi(hasil):
    return (
        hasil.groupby(["instansi", "nama_jabatan"])
        .agg(
            kuota=("jumlah", "sum"),
            jml_lokasi=("lokasi_formasi", "nunique"),
            gaji_min=("penghasilan_min", "min"),
            gaji_max=("penghasilan_max", "max"),
        )
        .reset_index()
        .sort_values("gaji_max", ascending=False)
    )


def tandai_jatim(detail):
    detail = detail.copy()
    detail["di_jatim"] = detail["lokasi_formasi"].str.contains(PATTERN, case=False, na=False)
    return detail


def bandingkan_instansi(df, detail, bkn):
    kuota_total = df.groupby("instansi")["jumlah"].sum().rename("kuota_total")
    kuota_prodi = detail.groupby("instansi")["jumlah"].sum().rename("kuota_prodi")
    kuota_jatim = (
        detail[detail["di_jatim"]].groupby("instansi")["jumlah"].sum().rename("kuota_jatim")
    )

    banding = (
        bkn.set_index("instansi")
        .join([kuota_total, kuota_prodi, kuota_jatim])
        .fillna({"kuota_prodi": 0, "kuota_jatim": 0})
        .astype(
            {"pelamar": int, "submit": int, "kuota_total": int,
             "kuota_prodi": int, "kuota_jatim": int}
        )
    )
    banding["submit_per_kuota"] = (banding["submit"] / banding["kuota_total"]).round(1)
    return banding


def tampilkan(banding, hanya_relevan=True):
    tampil = banding
    if hanya_relevan:
        tampil = tampil[tampil["kuota_prodi"] > 0]

    tampil = tampil[
        ["submit", "kuota_total", "submit_per_kuota", "kuota_prodi", "kuota_jatim"]
    ].copy()
    tampil.index = tampil.index.str.replace("Kementerian", "Kem.", regex=False).str.slice(0, 34)
    tampil.index.name = None

    print(tampil.sort_values("submit_per_kuota").to_string())


def main():
    df = muat_data(PATH_JSON)
    bkn = muat_bkn()

    detail = saring_formasi(
        df,
        jenjang="Diploma IV",
        prodi=["D-IV TEKNIK INFORMATIKA"],
        buang_jabatan=["Polisi Kehutanan"],
    )
    detail = tandai_jatim(detail)

    banding = bandingkan_instansi(df, detail, bkn)
    tampilkan(banding)


if __name__ == "__main__":
    main()