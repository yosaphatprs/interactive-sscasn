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
    FUNCTIONAL_ALLOWANCE_PATH,
    JOB_CLASS_PATH,
    JSON_PATH,
    PERCEPTION_NOTES_PATH,
    PERFORMANCE_ALLOWANCE_PATH,
    SKB_METHOD_PATH,
)
from sscasn.filters import filter_formations, filter_salary, filter_skb_method
from sscasn.loading import load_bkn, load_data
from sscasn.perception import (
    add_perception,
    load_perception_notes,
    summarize_perception,
    validate_perception_notes,
)
from sscasn.reporting import print_agencies, print_positions
from sscasn.salary import (
    ESTIMATE_DETAIL_COLUMNS,
    estimate_monthly_income,
    flag_tukin,
    load_basic_salary,
    load_functional_allowance,
    load_job_class,
    load_performance_allowance,
)
from sscasn.skb import add_skb_method, load_skb_methods, validate_skb_methods

# e.g. ["CAT_CONFIRMED", "CAT_REPORTED"]; None = no SKB method filter
SKB_METHOD_FILTER = None


def main():
    df = load_data(JSON_PATH)
    bkn = load_bkn()
    run_sanity_checks(df)
    skb = load_skb_methods(SKB_METHOD_PATH)
    validate_skb_methods(skb, df)
    perception_notes = load_perception_notes(PERCEPTION_NOTES_PATH)
    validate_perception_notes(perception_notes, df)

    detail = filter_formations(
        df,
        level="Diploma IV",
        majors=["D-IV TEKNIK INFORMATIKA"],
        exclude_positions=["Polisi Kehutanan"],
    )
    detail = add_major_count(detail)
    detail = flag_east_java(detail)

    agencies = compare_agencies(df, detail, bkn)
    agencies = add_perception(agencies, summarize_perception(perception_notes))
    print_agencies(agencies)
    print()

    positions = summarize_positions(detail)
    positions = add_competition(positions, agencies)
    positions = add_crowd_tier(positions)
    positions = add_skb_method(positions, skb)
    positions = filter_salary(positions, salary_max_at_least=7_000_000)
    positions = filter_skb_method(positions, SKB_METHOD_FILTER)
    positions = flag_tukin(positions)
    positions = estimate_monthly_income(
        positions,
        load_basic_salary(BASIC_SALARY_PATH),
        load_performance_allowance(PERFORMANCE_ALLOWANCE_PATH),
        load_job_class(JOB_CLASS_PATH),
        load_functional_allowance(FUNCTIONAL_ALLOWANCE_PATH),
    )
    print("estimate assumptions:", positions["estimate_assumptions"].iloc[0] if len(positions) else "-")
    print_positions(
        positions.drop(columns=ESTIMATE_DETAIL_COLUMNS),
        sort_by=["crowd_tier", "quota", "salary_max"],
        ascending=[True, False, False],
        top=50,
    )

    chart_agencies(agencies).show()
    chart_positions(positions).show()

    prefix = df["jabatan_kode"].str[:2]
    print(prefix.value_counts())
    for p in prefix.unique():
        print(p, df.loc[prefix == p, "nama_jabatan"].drop_duplicates().head(20).tolist())


if __name__ == "__main__":
    main()
