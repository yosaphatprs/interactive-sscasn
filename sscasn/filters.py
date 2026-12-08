"""Row filters for formations and summarized positions."""

MAJOR_SEPARATOR = r"\s*\|\s*"


def level_mask(df, level):
    # same rule filter_formations uses: case-insensitive regex match inside group_pendidikan
    return df["group_pendidikan"].str.contains(level, case=False, na=False)


def filter_formations(
    df, level, majors, formation_type="UMUM", exclude_positions=None, jabatan_category=None
):
    result = df[level_mask(df, level)]
    result = result[result["jenis_formasi"] == formation_type]
    if jabatan_category:
        result = result[
            result["jabatan_kode"].astype("string").str.startswith(jabatan_category, na=False)
        ]

    if exclude_positions:
        pattern = "|".join(exclude_positions)
        result = result[~result["nama_jabatan"].str.contains(pattern, case=False, na=False)]

    major_lists = result["nama_pendidikan"].str.split(MAJOR_SEPARATOR, regex=True)
    matches = major_lists.apply(lambda lst: any(m in lst for m in majors))
    return result[matches]


def filter_salary(positions, salary_max_at_least):
    return positions[positions["salary_max"] >= salary_max_at_least]


def filter_skb_method(positions, methods=None):
    # methods=None means no filter; otherwise keep rows whose skb_method is in methods
    if methods is None:
        return positions
    return positions[positions["skb_method"].isin(methods)]


def split_majors(names):
    """'A | B' -> ['A', 'B'] per row (NaN stays NaN)."""
    return names.str.split(MAJOR_SEPARATOR, regex=True)


def list_education_levels(df):
    """Distinct single levels in group_pendidikan ('Diploma IV | S-1/Sarjana' -> both), sorted."""
    levels = split_majors(df["group_pendidikan"]).explode().dropna().str.strip()
    return sorted(levels[levels != ""].unique())


def list_majors(df, level=None):
    """Distinct majors in nama_pendidikan, only from rows matching `level` (None = all rows)."""
    rows = df if level is None else df[level_mask(df, level)]
    majors = split_majors(rows["nama_pendidikan"]).explode().dropna().str.strip()
    return sorted(majors[majors != ""].unique())


def list_formation_types(df):
    return sorted(df["jenis_formasi"].dropna().unique())
