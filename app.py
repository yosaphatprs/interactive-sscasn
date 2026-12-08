"""Interactive Streamlit dashboard over the same pipeline main.py prints.

Run with: uv run streamlit run app.py
"""

import contextlib
import io
import re
import warnings

import pandas as pd
import streamlit as st

from sscasn.analysis import (
    add_competition,
    add_crowd_tier,
    add_major_count,
    compare_agencies,
    flag_east_java,
    summarize_positions,
)
from sscasn.charts import chart_agencies, chart_positions
from sscasn.checks import run_sanity_checks
from sscasn.config import (
    BASIC_SALARY_PATH,
    CPNS_SALARY_SHARE,
    CROWD_TIER_LABELS,
    FULL_CAT_POSITIONS_PATH,
    FUNCTIONAL_ALLOWANCE_PATH,
    JOB_CLASS_PATH,
    JSON_PATH,
    PERCEPTION_NOTES_PATH,
    PERFORMANCE_ALLOWANCE_PATH,
    SKB_METHOD_PATH,
    TUKIN_THRESHOLD,
)
from sscasn.filters import (
    filter_formations,
    filter_salary,
    filter_skb_method,
    list_education_levels,
    list_formation_types,
    list_majors,
    split_majors,
)
from sscasn.loading import load_bkn, load_data
from sscasn.perception import (
    add_perception,
    load_perception_notes,
    summarize_perception,
    validate_perception_notes,
)
from sscasn.reporting import (
    AGENCY_COLUMNS,
    PERCEPTION_DISPLAY_COLUMNS,
    format_requirements,
    format_share_negative,
    place_after,
)
from sscasn.salary import (
    ESTIMATE_DETAIL_COLUMNS,
    SALARY_BINS,
    SALARY_CHECK_AGENCIES,
    empty_tables,
    estimate_monthly_income,
    flag_tukin,
    load_basic_salary,
    load_functional_allowance,
    load_job_class,
    load_performance_allowance,
    salary_combinations,
    salary_distribution,
    salary_values_between,
)
from sscasn.skb import (
    SKB_METHODS,
    UNKNOWN_METHOD,
    add_full_cat_listings,
    add_skb_method,
    agencies_without_skb_row,
    load_skb_methods,
    validate_skb_methods,
)

# defaults = main.py's current settings
DEFAULT_LEVEL = "Diploma IV"
DEFAULT_MAJORS = ["D-IV TEKNIK INFORMATIKA"]
DEFAULT_EXCLUDE_TEXT = "Polisi Kehutanan"
DEFAULT_FORMATION_TYPE = "UMUM"
DEFAULT_MIN_SALARY_MAX = 7_000_000
SALARY_STEP = 500_000

NO_BKN_TIER = "no BKN data"  # crowd_tier is NaN when the agency is not in the BKN infographic
POSITION_SORT_COLUMNS = ["crowd_tier", "quota", "salary_max"]
POSITION_SORT_ASCENDING = [True, False, False]
MONEY_COLUMNS = ["salary_min", "estimated_income", "salary_max", "penghasilan_min", "penghasilan_max"]
FORMATION_ROW_COLUMNS = [
    "lokasi_formasi", "jumlah", "jenis_formasi", "jabatan_kode", "group_pendidikan",
    "penghasilan_min", "penghasilan_max", "in_east_java", "major_count",
]
MARKDOWN_SPECIAL = re.compile(r"([\\`*_\[\]#<>|~$])")

BKN_SNAPSHOT_NOTE = (
    "Applicant figures (`submitted`, `submitted_per_quota`, crowd tier) come from the BKN "
    "infographic snapshot of **4 Dec 2026**; agencies not in that infographic have no figures "
    "(shown empty, crowd tier = no BKN data)."
)
SOURCES_CAPTION = (
    "Sources: SSCASN CPNS 2026 formation data (`assets/formasi_full.json`); BKN applicant "
    "infographic (4 Dec 2026, in `sscasn/config.py`). SKB methods (`data/skb_method.csv`) and "
    "perception notes (`data/perception_notes.csv`) are hand-curated; salary templates in "
    "`data/` are filled by hand from regulations. Empty cells mean UNKNOWN, not zero."
)


# ---- cached loading -----------------------------------------------------------------------

@st.cache_data(show_spinner="Loading formation data (70 MB JSON)...")
def load_formations():
    return load_data(JSON_PATH)


@st.cache_data
def load_full_cat_positions():
    return pd.read_csv(FULL_CAT_POSITIONS_PATH)


@st.cache_data
def cached_levels():
    return list_education_levels(load_formations())


@st.cache_data
def cached_majors(level):
    return list_majors(load_formations(), level)


@st.cache_data
def cached_formation_types():
    return list_formation_types(load_formations())


@st.cache_data
def cached_sanity_check():
    """None when main.py's default pipeline still gives the expected counts, else the message."""
    try:
        run_sanity_checks(load_formations())
    except AssertionError as error:
        return str(error)
    return None


# ---- small pure helpers -------------------------------------------------------------------

def collect_warnings(func, *args):
    """Run func and return (result, [warning messages]) instead of printing the warnings."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = func(*args)
    return result, [str(w.message) for w in caught]


def capture_stdout(func, *args):
    """Run func and return (result, printed text)."""
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        result = func(*args)
    return result, buffer.getvalue().strip()


def parse_exclude_text(text):
    """'a, b' -> ['a', 'b'] as literal (regex-escaped) terms; empty -> None."""
    terms = [term.strip() for term in text.split(",") if term.strip()]
    return [re.escape(term) for term in terms] or None


def methods_or_none(selected, all_methods=SKB_METHODS):
    # selecting every method is the same as main.py's SKB_METHOD_FILTER = None
    return None if set(selected) == set(all_methods) else list(selected)


def filter_crowd_tier(positions, tiers):
    tier = positions["crowd_tier"].astype(object)
    keep = tier.isin(tiers) | (tier.isna() & (NO_BKN_TIER in tiers))
    return positions[keep]


def filter_east_java(positions, enabled):
    return positions[positions["east_java_quota"] > 0] if enabled else positions


def filter_tukin_known(positions, enabled):
    return positions[positions["has_tukin"]] if enabled else positions


def escape_markdown(text):
    return MARKDOWN_SPECIAL.sub(r"\\\1", str(text))


def position_label(instansi, nama_jabatan):
    return f"{instansi} | {nama_jabatan}"


def formation_rows(detail, instansi, nama_jabatan):
    rows = detail[(detail["instansi"] == instansi) & (detail["nama_jabatan"] == nama_jabatan)]
    return rows.sort_values("jumlah", ascending=False)


def distinct_majors(rows):
    return sorted(split_majors(rows["nama_pendidikan"]).explode().dropna().str.strip().unique())


def distinct_texts(values):
    """Distinct non-empty texts with how many rows carry each, most frequent first."""
    counts = values.fillna("UNKNOWN").astype(str).value_counts()
    return list(counts.items())


def distinct_requirement_sets(rows):
    """Distinct persyaratan lists (as readable lines) with row counts, most frequent first."""
    sets = rows["persyaratan"].map(lambda value: tuple(format_requirements(value)))
    return list(sets.value_counts().items())


def money_column_config(columns):
    return {
        col: st.column_config.NumberColumn(col, format="localized")
        for col in columns if col in MONEY_COLUMNS
    }


def positions_view(positions):
    view = positions.drop(columns=[c for c in ESTIMATE_DETAIL_COLUMNS if c in positions.columns])
    view = place_after(view, "nama_jabatan", ["location"])
    view = place_after(view, "salary_min", ["has_tukin", "estimated_income"])
    return view.sort_values(POSITION_SORT_COLUMNS, ascending=POSITION_SORT_ASCENDING)


def agencies_view(agencies, only_relevant):
    # same columns and share_negative rule as reporting.print_agencies, full agency names
    view = agencies[agencies["major_quota"] > 0] if only_relevant else agencies
    perception = [c for c in PERCEPTION_DISPLAY_COLUMNS if c in view.columns]
    view = view[AGENCY_COLUMNS + perception].copy()
    if "share_negative" in perception:
        view["share_negative"] = format_share_negative(view)
    return view.sort_values("submitted_per_quota")


# ---- pipeline (same steps and order as main.py) -------------------------------------------

def load_curated_inputs(df):
    skb = load_skb_methods(SKB_METHOD_PATH)
    _, skb_warnings = collect_warnings(validate_skb_methods, skb, df)
    notes, load_warnings = collect_warnings(load_perception_notes, PERCEPTION_NOTES_PATH)
    _, note_warnings = collect_warnings(validate_perception_notes, notes, df)
    salary_tables = {
        BASIC_SALARY_PATH: load_basic_salary(BASIC_SALARY_PATH),
        PERFORMANCE_ALLOWANCE_PATH: load_performance_allowance(PERFORMANCE_ALLOWANCE_PATH),
        JOB_CLASS_PATH: load_job_class(JOB_CLASS_PATH),
        FUNCTIONAL_ALLOWANCE_PATH: load_functional_allowance(FUNCTIONAL_ALLOWANCE_PATH),
    }
    return {
        "skb": skb,
        "skb_warnings": skb_warnings,
        "perception_summary": summarize_perception(notes),
        "perception_warnings": load_warnings + note_warnings,
        "salary_tables": salary_tables,
    }


def build_detail(df, level, majors, formation_type, exclude_positions, jabatan_category=None):
    detail = filter_formations(
        df, level=level, majors=majors, formation_type=formation_type,
        exclude_positions=exclude_positions, jabatan_category=jabatan_category,
    )
    return flag_east_java(add_major_count(detail))


def build_agencies(df, detail, perception_summary):
    return add_perception(compare_agencies(df, detail, load_bkn()), perception_summary)


def build_positions(detail, agencies, skb, full_cat, salary_tables, min_salary_max, skb_methods):
    """main.py's positions steps; returns (positions, printed estimate warning)."""
    positions = summarize_positions(detail)
    positions = add_competition(positions, agencies)
    positions = add_crowd_tier(positions)
    positions = add_skb_method(positions, skb)
    positions = add_full_cat_listings(positions, full_cat)
    if min_salary_max > 0:  # 0 = off (filter_salary would also drop NaN salary_max)
        positions = filter_salary(positions, salary_max_at_least=min_salary_max)
    positions = filter_skb_method(positions, skb_methods)
    positions = flag_tukin(positions)
    tables = [salary_tables[path] for path in (
        BASIC_SALARY_PATH, PERFORMANCE_ALLOWANCE_PATH, JOB_CLASS_PATH, FUNCTIONAL_ALLOWANCE_PATH
    )]
    return capture_stdout(estimate_monthly_income, positions, *tables)


def apply_view_filters(positions, crowd_tiers, east_java_only, tukin_known_only):
    positions = filter_crowd_tier(positions, crowd_tiers)
    positions = filter_east_java(positions, east_java_only)
    return filter_tukin_known(positions, tukin_known_only)


# ---- sidebar ------------------------------------------------------------------------------

def default_index(options, value):
    return options.index(value) if value in options else 0


def sidebar_inputs():
    sidebar = st.sidebar
    sidebar.header("Filters")
    levels = cached_levels()
    level = sidebar.selectbox(
        "Education level", levels, index=default_index(levels, DEFAULT_LEVEL),
        help="Matched inside group_pendidikan, e.g. 'Diploma IV' also matches "
             "'Diploma IV | S-1/Sarjana' rows (same rule as filter_formations).",
    )
    major_options = cached_majors(level)
    majors = sidebar.multiselect(
        "Majors", major_options,
        default=[m for m in DEFAULT_MAJORS if m in major_options],
        key=f"majors_{level}",
    )
    exclude_text = sidebar.text_input(
        "Exclude positions (comma-separated, substring)", DEFAULT_EXCLUDE_TEXT
    )
    types = cached_formation_types()
    formation_type = sidebar.selectbox(
        "Formation type", types, index=default_index(types, DEFAULT_FORMATION_TYPE)
    )
    jabatan_categories = {
        "All jabatan types": None,
        "Jabatan Fungsional (JF)": "JF",
        "Jabatan Pelaksana (JP)": "JP",
    }
    jabatan_category_label = sidebar.selectbox("Jabatan category", list(jabatan_categories))
    min_salary_max = sidebar.number_input(
        "Min salary_max (IDR, 0 = off)", min_value=0, value=DEFAULT_MIN_SALARY_MAX,
        step=SALARY_STEP,
    )
    skb_selected = sidebar.multiselect("SKB method", SKB_METHODS, default=SKB_METHODS)
    tier_options = CROWD_TIER_LABELS + [NO_BKN_TIER]
    crowd_tiers = sidebar.multiselect("Crowd tier", tier_options, default=tier_options)
    east_java_only = sidebar.toggle("East Java only (east_java_quota > 0)", value=False)
    tukin_known_only = sidebar.toggle(
        f"Tukin known only (salary_min >= {TUKIN_THRESHOLD:,})", value=False
    )
    return {
        "level": level,
        "majors": majors,
        "exclude_positions": parse_exclude_text(exclude_text),
        "formation_type": formation_type,
        "jabatan_category": jabatan_categories[jabatan_category_label],
        "min_salary_max": int(min_salary_max),
        "skb_methods": methods_or_none(skb_selected),
        "crowd_tiers": crowd_tiers,
        "east_java_only": east_java_only,
        "tukin_known_only": tukin_known_only,
    }


# ---- tabs ---------------------------------------------------------------------------------

def render_metrics(detail, positions):
    cols = st.columns(4)
    cols[0].metric("Formation rows matched", f"{len(detail):,}")
    cols[1].metric("Positions shown", f"{len(positions):,}")
    cols[2].metric("Total quota (shown)", f"{int(positions['quota'].sum()):,}")
    cols[3].metric("East Java quota (shown)", f"{int(positions['east_java_quota'].sum()):,}")


def render_position_detail(detail, positions):
    labels = [position_label(i, j) for i, j in zip(positions["instansi"], positions["nama_jabatan"])]
    choice = st.selectbox("Show formation rows for position", labels)
    if choice is None:
        return
    row = positions.iloc[labels.index(choice)]
    rows = formation_rows(detail, row["instansi"], row["nama_jabatan"])
    st.dataframe(
        rows[FORMATION_ROW_COLUMNS], hide_index=True,
        column_config=money_column_config(FORMATION_ROW_COLUMNS),
    )
    majors = distinct_majors(rows)
    with st.expander(f"Accepted majors ({len(majors)})"):
        st.markdown("\n".join(f"- {escape_markdown(m)}" for m in majors))
    st.markdown("**Job description**")
    for text, count in distinct_texts(rows["jobdesc"]):
        st.markdown(f"*{count} row(s):* {escape_markdown(text)}")
    st.markdown("**Requirements (persyaratan)**")
    for lines, count in distinct_requirement_sets(rows):
        with st.expander(f"{len(lines)} requirement(s), used by {count} row(s)"):
            body = "\n".join(f"- {escape_markdown(line)}" for line in lines)
            st.markdown(body or "UNKNOWN (no requirements listed)")


def render_positions_tab(detail, positions):
    if positions.empty:
        st.info("No positions match the current filters.")
        return
    view = positions_view(positions)
    st.dataframe(view, hide_index=True, column_config=money_column_config(view.columns))
    st.caption(
        "Click a column header to sort. salary_min is the reported penghasilan_min; "
        "has_tukin = False means real income is UNKNOWN (bare basic salary), not low. "
        "estimated_income is empty until all salary templates are filled."
    )
    st.plotly_chart(chart_positions(positions))
    render_position_detail(detail, positions)


def render_full_cat_tab(full_cat):
    metrics = st.columns(2)
    metrics[0].metric("Full-CAT listings", f"{len(full_cat):,}")
    metrics[1].metric("Total quota", f"{int(full_cat['quota'].sum()):,}")
    source_url = full_cat["source_url"].iloc[0]
    checked_date = full_cat["checked_date"].iloc[0]
    st.caption(
        f"Snapshot for D-IV Teknik Informatika, Umum; checked {checked_date}. "
        f"Source: [rekrutmencpns.id]({source_url}). This is a third-party listing; "
        "confirm final details through SSCASN."
    )
    view = full_cat.rename(columns={
        "nama_jabatan": "position",
        "instansi": "agency",
        "lokasi_formasi": "location",
    })
    columns = ["position", "agency", "location", "quota", "salary_min", "salary_max"]
    st.dataframe(
        view[columns], hide_index=True,
        column_config=money_column_config(columns),
    )


def render_agencies_tab(agencies):
    only_relevant = st.toggle("Only agencies with quota for the chosen majors", value=True)
    view = agencies_view(agencies, only_relevant)
    st.dataframe(view)
    st.caption(
        "share_negative is shown only when evidence_level is not 'insufficient' "
        "(same rule as reporting.print_agencies); n_notes counts reviewed notes only."
    )
    st.info(BKN_SNAPSHOT_NOTE)
    st.plotly_chart(chart_agencies(agencies))


def render_salary_tab(df, detail, positions, estimate_output, salary_tables):
    if estimate_output:
        st.warning(estimate_output)
    st.markdown(f"CPNS_SALARY_SHARE in use: **{CPNS_SALARY_SHARE}** (1.0 = not applied).")
    if len(positions):
        st.markdown(f"Estimate assumptions: {positions['estimate_assumptions'].iloc[0]}")
    missing = empty_tables(salary_tables)
    if missing:
        st.error("Salary templates still empty (estimated_income stays NaN): "
                 + ", ".join(f"`{path}`" for path in missing))

    scope = st.radio("Distribution over", ["matched formation rows", "all formation rows"],
                     horizontal=True)
    data = detail if scope == "matched formation rows" else df
    distribution = salary_distribution(data, SALARY_BINS)
    distribution.index = distribution.index.astype(str)
    st.dataframe(distribution)
    for threshold in sorted({TUKIN_THRESHOLD, 5_000_000}):
        below = int((data["penghasilan_min"] < threshold).sum())
        st.markdown(f"Rows with penghasilan_min < {threshold:,}: **{below:,}**")
    st.markdown(f"TUKIN_THRESHOLD in use: **{TUKIN_THRESHOLD:,}**")

    with st.expander("penghasilan_min values in [3M, 7M) by agency"):
        st.dataframe(salary_values_between(data, 3_000_000, 7_000_000), hide_index=True)

    agencies = sorted(df["instansi"].dropna().unique())
    chosen = st.multiselect(
        "Agencies for (penghasilan_min, penghasilan_max) combinations", agencies,
        default=[a for a in SALARY_CHECK_AGENCIES if a in agencies],
    )
    st.dataframe(salary_combinations(df, chosen), hide_index=True,
                 column_config=money_column_config(MONEY_COLUMNS))


def render_warning_list(title, messages):
    st.subheader(title)
    if not messages:
        st.success("No warnings.")
    for message in messages:
        st.warning(message)


def render_data_quality_tab(df, positions, curated):
    sanity_error = cached_sanity_check()
    if sanity_error:
        st.error(f"Sanity check (main.py default pipeline) failed: {sanity_error}")
    else:
        st.success("Sanity check (main.py default pipeline): expected row/position counts.")

    render_warning_list("SKB method validation", curated["skb_warnings"])
    render_warning_list("Perception notes validation", curated["perception_warnings"])

    st.subheader("SKB method coverage")
    skb = curated["skb"]
    cols = st.columns(3)
    cols[0].metric("UNKNOWN rows in skb_method.csv", int((skb["method"] == UNKNOWN_METHOD).sum()))
    missing = agencies_without_skb_row(skb, df)
    cols[1].metric("Agencies without an SKB row", len(missing))
    shown_unknown = int((positions["skb_method"] == UNKNOWN_METHOD).sum())
    cols[2].metric("Shown positions with UNKNOWN SKB", shown_unknown)
    st.dataframe(skb["method"].value_counts().rename("rows in CSV"))
    with st.expander("Agencies without an SKB row (merge as UNKNOWN)"):
        st.write(missing)


# ---- page ---------------------------------------------------------------------------------

def main():
    st.set_page_config(page_title="SSCASN CPNS 2026 formations", layout="wide")
    st.title("SSCASN CPNS 2026 formation explorer")
    st.caption(SOURCES_CAPTION)

    df = load_formations()
    inputs = sidebar_inputs()
    if not inputs["majors"]:
        st.info("Choose at least one major in the sidebar.")
        st.stop()

    curated = load_curated_inputs(df)
    detail = build_detail(
        df, inputs["level"], inputs["majors"], inputs["formation_type"],
        inputs["exclude_positions"], inputs["jabatan_category"],
    )
    agencies = build_agencies(df, detail, curated["perception_summary"])
    full_cat = load_full_cat_positions()
    positions, estimate_output = build_positions(
        detail, agencies, curated["skb"], full_cat, curated["salary_tables"],
        inputs["min_salary_max"], inputs["skb_methods"],
    )
    positions = apply_view_filters(
        positions, inputs["crowd_tiers"], inputs["east_java_only"], inputs["tukin_known_only"]
    )
    render_metrics(detail, positions)
    tabs = st.tabs(["Positions", "Agencies", "Salary", "Data quality", "Full CAT snapshot"])
    with tabs[0]:
        render_positions_tab(detail, positions)
    with tabs[1]:
        render_agencies_tab(agencies)
    with tabs[2]:
        render_salary_tab(df, detail, positions, estimate_output, curated["salary_tables"])
    with tabs[3]:
        render_data_quality_tab(df, positions, curated)
    with tabs[4]:
        render_full_cat_tab(full_cat)


main()
