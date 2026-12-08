"""Constants: data paths, East Java keywords, BKN applicant figures, crowd tiers."""

JSON_PATH = "./assets/formasi_full.json"

EAST_JAVA_KEYWORDS = [
    "Jawa Timur", "Jatim", "Surabaya", "Malang", "Sidoarjo", "Gresik", "Mojokerto",
    "Kediri", "Blitar", "Madiun", "Pasuruan", "Probolinggo", "Jember", "Banyuwangi",
    "Bojonegoro", "Tuban", "Lamongan", "Jombang", "Nganjuk", "Ngawi", "Magetan",
    "Ponorogo", "Pacitan", "Trenggalek", "Tulungagung", "Lumajang", "Bondowoso",
    "Situbondo", "Bangkalan", "Sampang", "Pamekasan", "Sumenep",
]
EAST_JAVA_PATTERN = "|".join(EAST_JAVA_KEYWORDS)

# BKN infographic as of 4 Dec 2026: (agency, applicants, submitted)
BKN_DATA = [
    ("Kementerian Kehutanan", 146865, 64802),
    ("Kementerian Imigrasi dan Pemasyarakatan", 114674, 48644),
    ("Kementerian Hukum", 92694, 45923),
    ("Kementerian Hak Asasi Manusia", 73630, 36008),
    ("Badan Pusat Statistik", 59562, 24457),
    ("Kementerian Pertanian", 47054, 20119),
    ("Mahkamah Agung RI", 41532, 7781),
    ("Badan Pengawasan Keuangan dan Pembangunan", 41156, 18834),
    ("Kementerian Pendidikan Dasar dan Menengah", 37433, 9649),
    ("Kementerian Koperasi", 34138, 16193),
    ("Badan Gizi Nasional", 33413, 11234),
    ("Badan Pemeriksa Keuangan", 31255, 11451),
    ("Kementerian Kelautan dan Perikanan", 25172, 11084),
    ("Kementerian Kesehatan", 20608, 7843),
    ("Kementerian Keuangan", 19279, 8350),
    ("Badan Siber dan Sandi Negara", 18192, 2352),
    ("Kementerian Agama", 15234, 6748),
    ("Kepolisian Negara", 10646, 2760),
    ("Kementerian Kependudukan Dan Pembangunan Keluarga/Badan Kependudukan Dan Keluarga Berencana Nasional", 8549, 2745),
    ("Kementerian Pendidikan Tinggi, Sains, dan Teknologi", 4698, 573),
    ("Kejaksaan Republik Indonesia", 4211, 736),
    ("Badan Intelijen Negara", 3555, 399),
    ("Kementerian Luar Negeri", 3033, 766),
]

# name in BKN infographic -> name in the JSON (only the ones that differ)
BKN_NAME_FIXES = {
    "Kementerian Kependudukan Dan Pembangunan Keluarga/BKKBN":
    "Kementerian Kependudukan Dan Pembangunan Keluarga/Badan Kependudukan Dan Keluarga Berencana Nasional",
}

# submitted-per-quota bins (right-inclusive) and their tier labels
CROWD_TIER_BINS = [0, 2, 6, float("inf")]
CROWD_TIER_LABELS = ["low", "medium", "high"]

# curated SKB (Seleksi Kompetensi Bidang) test method per agency
SKB_METHOD_PATH = "./data/skb_method.csv"
FULL_CAT_POSITIONS_PATH = "./data/full_cat_positions.csv"

# curated salary inputs (header-only templates until filled in; see README)
BASIC_SALARY_PATH = "./data/basic_salary.csv"
PERFORMANCE_ALLOWANCE_PATH = "./data/performance_allowance.csv"
JOB_CLASS_PATH = "./data/job_class.csv"
FUNCTIONAL_ALLOWANCE_PATH = "./data/functional_allowance.csv"

# penghasilan_min below this = bare PP 5/2024 basic salary (II/a 2,184,000 .. III/b 2,903,600),
# i.e. tukin not included -> real income UNKNOWN (not low). No penghasilan_min value lies between
# 2,903,600 and 4,500,000; 5,000,000 would wrongly flag BIN (4.5M), Kemenkop (4.98M) and
# Imigrasi (4.94M) rows. See `uv run python -m sscasn.salary`.
TUKIN_THRESHOLD = 3_000_000

# share of basic salary paid to a CPNS (before becoming PNS). Commonly cited as 80%, but
# UNVERIFIED: 1.0 means "not applied". Change only with a source.
CPNS_SALARY_SHARE = 1.0

# curated public-perception notes per agency (header-only until filled in; see README)
PERCEPTION_NOTES_PATH = "./data/perception_notes.csv"
