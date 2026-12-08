# sscasn

Analysis of SSCASN formations (quota, agency crowdedness, East Java seats) for a given education level and major.

Run with `uv run main.py` (opens Plotly charts in the browser). Sanity checks alone: `uv run python -m sscasn.checks`.

## Dashboard

Interactive version of what `main.py` prints, with your own filter choices:

```
uv run streamlit run app.py
```

Sidebar inputs default to `main.py`'s settings (Diploma IV, D-IV TEKNIK INFORMATIKA, exclude "Polisi Kehutanan", UMUM, salary_max >= 7,000,000; 0 turns the salary filter off) plus SKB method, crowd tier, East Java only and tukin-known only filters. Tabs:

- **Positions** - sortable positions table (salary_min, has_tukin and estimated_income side by side, crowd tier, SKB method, quota, East Java quota), the quota chart, and per position its formation rows, accepted majors, job descriptions and requirements.
- **Agencies** - `compare_agencies` with perception `n_notes` / `evidence_level` (`share_negative` hidden when evidence is insufficient), the agency chart and the BKN snapshot date.
- **Salary** - `penghasilan_min` distribution and combinations for chosen agencies, the `CPNS_SALARY_SHARE` warning, estimate assumptions and which salary templates are still empty.
- **Data quality** - SKB and perception validation warnings, SKB coverage (UNKNOWN counts), sanity check status.
- **Full CAT snapshot** - the dated, third-party D-IV Teknik Informatika / Umum listing snapshot, with position, agency, location, quota and reported income range.

The JSON is loaded once and cached (`st.cache_data`); the curated CSVs are re-read on every interaction, so edits show up after a rerun. `.streamlit/config.toml` keeps the server on localhost with usage statistics off. The education level filter uses the same substring rule as `filter_formations` ("Diploma IV" also matches "Diploma IV | S-1/Sarjana"; "SLTA" also matches "SLTA Kejuruan"). Exclude terms are comma-separated literal substrings.

## Project layout

- `main.py` - thin orchestrator: load, filter, summarize, print, chart.
- `app.py` - Streamlit dashboard (see Dashboard).
- `sscasn/config.py` - constants: `JSON_PATH`, `EAST_JAVA_KEYWORDS` / `EAST_JAVA_PATTERN`, `BKN_DATA`, `BKN_NAME_FIXES`, `CROWD_TIER_BINS` / `CROWD_TIER_LABELS`.
- `sscasn/loading.py` - `load_data`, `load_bkn`.
- `sscasn/filters.py` - `filter_formations`, `filter_salary`, `filter_skb_method`; option helpers `level_mask`, `split_majors`, `list_education_levels`, `list_majors`, `list_formation_types`.
- `sscasn/analysis.py` - `add_major_count`, `flag_east_java`, `summarize_positions`, `compare_agencies`, `add_competition`, `add_crowd_tier`.
- `sscasn/reporting.py` - `shorten`, `print_agencies`, `print_positions`, `format_requirements` (persyaratan -> readable lines).
- `sscasn/charts.py` - `chart_agencies`, `chart_positions` (return figures; `main.py` calls `.show()`).
- `sscasn/skb.py` - `load_skb_methods`, `validate_skb_methods`, `add_skb_method`, `agencies_without_skb_row` (SKB test method per agency).
- `sscasn/salary.py` - salary diagnostics (`salary_distribution`, `salary_combinations`), `flag_tukin`, CSV loaders, `empty_tables`, `estimate_monthly_income`. Run `uv run python -m sscasn.salary` for the threshold report.
- `sscasn/perception.py` - `load_perception_notes`, `validate_perception_notes`, `summarize_perception`, `add_perception` (public-perception notes per agency); optional `suggest_stance` / `fill_missing_stances` (needs the `sentiment` extra).
- `sscasn/checks.py` - `run_sanity_checks` (expected row/position counts), run at startup by `main()`; `check_income_estimate` (synthetic test, standalone run only).
- `assets/formasi_full.json` - source data (large; not in git).
- `data/skb_method.csv` - curated SKB test method per agency (see below).
- `data/full_cat_positions.csv` - 166 full-CAT position/location rows (757 seats) from the D-IV Teknik Informatika / Umum filtered snapshot, checked 2026-12-08; third-party source, not official verification.
- `data/perception_notes.csv` - curated public-perception notes per agency (header-only template; see below).
- `data/basic_salary.csv`, `data/performance_allowance.csv`, `data/job_class.csv`, `data/functional_allowance.csv` - salary inputs (header-only templates; see below).

## SKB method data (`data/skb_method.csv`)

One row per agency, with the SKB (Seleksi Kompetensi Bidang) test method. It is merged onto the positions table as `skb_method` / `skb_additional_tests`. Agencies without a row show `UNKNOWN`. After that merge, agency/title pairs present in `data/full_cat_positions.csv` are marked `CAT_REPORTED`; this position-level listing takes precedence over the agency default. For matching non-Guru titles, an agency note explicitly limited to JF Guru tests is not shown as an additional test for that position.

Columns: `instansi,method,additional_tests,source_url,source_type,checked_date,notes`

- `instansi` - must match `df["instansi"]` exactly (copy the spelling from the data, do not retype it).
- `method` - one of `CAT_CONFIRMED` (official source says CAT only), `CAT_REPORTED` (news says CAT; other tests not ruled out), `CAT_PLUS_OTHER` (CAT plus other tests, listed in `additional_tests`), `NON_CAT`, `UNKNOWN`.
- `additional_tests` - other tests (e.g. interview, physical), leave empty if unknown.
- `source_type` - `official` or `news`.
- `source_url`, `checked_date` (YYYY-MM-DD) - required for every row whose method is not `UNKNOWN`. `UNKNOWN` rows leave these empty.

How to curate: edit the row for the agency (do not add a second row: duplicates break the merge), change `method` only when you have a source, fill in `source_url`, `source_type` and `checked_date`, and put caveats in `notes`. Prefer `official` sources; move a row from `CAT_REPORTED` to `CAT_CONFIRMED` only on an official announcement. `main()` runs `validate_skb_methods` and warns about unknown agency names, duplicates, invalid values and curated rows without a source.

To show only some methods, set `SKB_METHOD_FILTER` in `main.py` (e.g. `["CAT_CONFIRMED", "CAT_REPORTED"]`); `None` means no filter.

## Salary data

`penghasilan_min` is basic salary (plus tukin when the agency already set it), without family allowance; `penghasilan_max` may include family allowance. So a low `salary_min` often means "tukin not included", not "low pay".

Threshold finding (`uv run python -m sscasn.salary`): `penghasilan_min` values below 3M are exactly four PP 5/2024 basic salaries (2,184,000 = II/a MKG 0; 2,485,900 = II/c MKG 3; 2,785,700 = III/a MKG 0-1; 2,903,600 = III/b MKG 0), used by Kemenhut, Kementan, Kemdiktisaintek, BKKBN and 3 MA rows. Nothing lies between 2,903,600 and 4,500,000. Values from 4.5M to 5M are agency figures that already include tukin (BIN 4.5M, Kemenkop 4.98M, Imigrasi 4.94M), so the cut is `TUKIN_THRESHOLD = 3_000_000` (in `config.py`), not 5M. `has_tukin = salary_min >= TUKIN_THRESHOLD`; `False` means real income is UNKNOWN.

`estimate_monthly_income` adds `basic_salary_used`, `tukin_used`, `functional_allowance_used`, `estimated_income` and `estimate_assumptions` (single, golongan III/a, 0 years, CPNS share). `estimated_income` is basic + tukin + functional allowance and is NaN unless all three are known. `print_positions` shows `salary_min`, `has_tukin` and `estimated_income` side by side. While the templates are empty, `estimated_income` is all NaN.

- `CPNS_SALARY_SHARE` (`config.py`, default 1.0 = not applied): a CPNS may get only part of the basic salary (often quoted as 80%). This is unverified, so a WARNING is printed every time estimates are computed.
- Functional allowance is looked up by `nama_jabatan_base` + `level`, split from `nama_jabatan` ("Pranata Komputer Ahli Pertama" -> "Pranata Komputer" / "Ahli Pertama"). Levels: Ahli Pertama/Muda/Madya/Utama, Pemula, Terampil, Mahir, Penyelia, only at the end of the name. Executor (JP) positions such as "PENELAAH TEKNIS KEBIJAKAN", and names with a suffix after the level ("Dokter Ahli Pertama - Dokter (Umum)"), get no match, so their `estimated_income` is NaN.

How to fill the templates (one row per key; duplicate keys fail the row-count assert in the merges; never invent values, copy them from the regulation):

- `basic_salary.csv`: `golongan,service_years_from,service_years_to,basic_salary,source_regulation,source_url`, e.g. golongan `III/a`, years 0-1, from the PP 5/2024 Lampiran.
- `job_class.csv`: `instansi,nama_jabatan,job_class,source_url,checked_date` - `instansi`/`nama_jabatan` exactly as in the data; job class (kelas jabatan) from the agency's own regulation.
- `performance_allowance.csv`: `instansi,job_class,amount,source_regulation,source_url,checked_date` - tukin per job class from the agency's Perpres.
- `functional_allowance.csv`: `nama_jabatan_base,level,amount,source_regulation,source_url,checked_date` - from the Perpres on that functional position's allowance.

`checked_date` is YYYY-MM-DD.

## Perception notes (`data/perception_notes.csv`)

Short, sourced notes on how an agency is talked about in public. There is deliberately **no single score**: the agency table shows how many reviewed notes exist (`n_notes`) and how much that is worth (`evidence_level`), and `share_negative` only when evidence is not `insufficient`.

Columns: `instansi,topic,stance,source_url,source_type,published_date,summary,collected_by`

- `instansi` - exactly as in `df["instansi"]`.
- `topic` - `work_culture`, `placement`, `workload`, `salary_benefits`, `career`, `selection_process`, `other`.
- `stance` - `positive`, `neutral`, `negative`, `mixed`; leave empty if not reviewed yet.
- `source_url` - required for every note. `source_type` - `news`, `forum`, `social`, `blog`.
- `published_date` - YYYY-MM-DD of the source (empty if unknown).
- `summary` - your own words, at most `MAX_SUMMARY_LENGTH` (280) characters.
- `collected_by` - who added/reviewed the note (initials, not a username of the source). `auto` = stance suggested by the model and not reviewed.

`summarize_perception` gives per agency: `n_notes` (reviewed notes only), `n_positive/n_neutral/n_negative/n_mixed`, `n_unreviewed` (empty or invalid stance, or `collected_by == "auto"`), `share_negative` (n_negative / n_notes), `top_topics` (top 3), `latest_date`, `evidence_level`: `insufficient` below `MIN_NOTES_FOR_EVIDENCE = 5`, `limited` below `MIN_NOTES_FOR_MODERATE = 15`, else `moderate`. `main()` runs `validate_perception_notes`, which warns about unknown agency names, invalid topic/stance/source_type, missing `source_url`, unparseable dates and over-long summaries. Agencies with no notes get `n_notes = 0`, `evidence_level = insufficient`. Quick summary: `uv run python -m sscasn.perception`.

Curation rules:

- Public sources only. Respect each site's terms of service and robots.txt; no login bypass, no scraping of private or locked accounts, no automated bulk collection.
- No usernames, names or other personal data of posters in any column.
- No long copied text: summarise in your own words (a short quoted snippet at most).
- One note per source per topic; every note needs `source_url`. Never invent notes.

### Optional: suggested stances

`fill_missing_stances(notes, classifier=None)` suggests a stance from `summary` for rows with an empty stance only, and sets `collected_by = "auto"` on them, so they stay in `n_unreviewed` until a person checks the stance and puts their own initials in `collected_by`. The model never outputs `mixed`. `suggest_stance(text, classifier=None)` does one text; `classifier` is any callable that returns `[{"label": ..., "score": ...}]` (pass a fake one in tests).

The default classifier is [`w11wo/indonesian-roberta-base-sentiment-classifier`](https://huggingface.co/w11wo/indonesian-roberta-base-sentiment-classifier) (RoBERTa fine-tuned on IndoNLU SmSA, MIT). Its `config.json` labels are `positive` (0), `neutral` (1), `negative` (2), mapped 1:1 to stances. `transformers` and `torch` are an optional extra, imported only when the default classifier is used; `main.py` never needs them. The model is downloaded from Hugging Face on first use:

```
uv run --extra sentiment python -m sscasn.perception fill-stances data/perception_notes_suggested.csv
```

This writes a new file (the curated file is not overwritten); review it, then copy reviewed rows back.

### Perception notes: limits

- Small and biased samples: a handful of notes says little about an agency with thousands of employees; `evidence_level` is about the amount of notes, not their truth.
- Agency-level, not position-level: notes about one unit, region or role are pooled into the whole `instansi`.
- Self-selection: people post on forums and social media mostly when something is very good or very bad.
- News skews negative (scandals, complaints), so `share_negative` from news-heavy notes overstates problems.
- Dates matter: old notes may describe a previous structure (several agencies were split/renamed for 2026).
- Auto stances need review: the model was trained on general comments/reviews, not on job talk, misreads sarcasm, and cannot output `mixed`; `auto` rows are never counted in `n_notes`.
