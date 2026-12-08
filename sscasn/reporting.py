"""Plain-text table output."""

from .perception import EVIDENCE_INSUFFICIENT

AGENCY_COLUMNS = ["submitted", "total_quota", "submitted_per_quota", "major_quota", "east_java_quota"]
PERCEPTION_DISPLAY_COLUMNS = ["n_notes", "evidence_level", "share_negative"]


def shorten(name, max_len=34):
    return name.replace("Kementerian", "Kem.")[:max_len]


def print_agencies(agencies, only_relevant=True):
    view = agencies
    if only_relevant:
        view = view[view["major_quota"] > 0]

    perception = [c for c in PERCEPTION_DISPLAY_COLUMNS if c in view.columns]
    view = view[AGENCY_COLUMNS + perception].copy()
    if "share_negative" in perception:
        view["share_negative"] = format_share_negative(view)
    view.index = view.index.map(shorten)
    view.index.name = None

    print(view.sort_values("submitted_per_quota").to_string())


def format_share_negative(view):
    # never show a share computed from too few notes: "-" when evidence is insufficient
    shown = view["share_negative"].map(lambda v: "-" if v != v else f"{v:.2f}")
    return shown.where(view["evidence_level"] != EVIDENCE_INSUFFICIENT, "-")


def place_after(view, anchor, columns):
    # move the present `columns` right after `anchor`, keeping every other column's order
    moved = [c for c in columns if c in view.columns]
    rest = [c for c in view.columns if c not in moved]
    at = rest.index(anchor) + 1
    return view[rest[:at] + moved + rest[at:]]


def print_positions(positions, sort_by="salary_max", ascending=False, top=50):
    view = positions.sort_values(sort_by, ascending=ascending).head(top).copy()
    view["instansi"] = view["instansi"].map(shorten)
    view["nama_jabatan"] = view["nama_jabatan"].str.slice(0, 40)
    view = place_after(view, "salary_min", ["has_tukin", "estimated_income"])
    money = [c for c in ["salary_min", "salary_max", "estimated_income"] if c in view.columns]
    for col in money:
        view[col] = (view[col] / 1_000_000).round(1)
    view = view.rename(columns={col: f"{col}(IDR mn)" for col in money})
    print(view.to_string(index=False))


def format_requirements(requirements):
    """persyaratan (list of dicts) -> readable lines '[mandatory] nama'; non-list -> []."""
    if not isinstance(requirements, list):
        return []
    lines = []
    for item in requirements:
        name = str(item.get("nama") or "UNKNOWN").strip()
        tag = "mandatory" if item.get("mandatory") == 1 else "optional"
        scope = item.get("jenis_formasi_nama")
        suffix = f" (only for {scope})" if scope else ""
        lines.append(f"[{tag}] {name}{suffix}")
    return lines
