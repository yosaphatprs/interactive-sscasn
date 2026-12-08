"""Public-perception notes per agency: curated, sourced notes summarised as counts, not a score.

Each note is one public source (news, forum, social, blog) about one agency, with a topic, a
stance and an own-words summary. The summary is agency-level and counts only reviewed notes:
rows with an empty stance, or with collected_by == "auto" (stance suggested by a model and not
yet reviewed), are counted as n_unreviewed only. See README "Perception notes: limits".

Summary of the notes file: uv run python -m sscasn.perception
Suggest missing stances (optional model, downloads from Hugging Face on first use):
    uv run --extra sentiment python -m sscasn.perception fill-stances OUTPUT.csv
"""

import sys
import warnings

import pandas as pd

PERCEPTION_COLUMNS = [
    "instansi", "topic", "stance", "source_url", "source_type", "published_date", "summary",
    "collected_by",
]
PERCEPTION_TOPICS = [
    "work_culture", "placement", "workload", "salary_benefits", "career", "selection_process",
    "other",
]
STANCES = ["positive", "neutral", "negative", "mixed"]
PERCEPTION_SOURCE_TYPES = ["news", "forum", "social", "blog"]
AUTO_COLLECTED_BY = "auto"
DATE_FORMAT = "%Y-%m-%d"

MAX_SUMMARY_LENGTH = 280  # own-words summary or a short snippet, never copied paragraphs
TOP_TOPICS_COUNT = 3

# evidence level by number of reviewed notes: < MIN_NOTES_FOR_EVIDENCE -> "insufficient",
# < MIN_NOTES_FOR_MODERATE -> "limited", otherwise "moderate" (never "strong": see README)
MIN_NOTES_FOR_EVIDENCE = 5
MIN_NOTES_FOR_MODERATE = 15
EVIDENCE_INSUFFICIENT = "insufficient"
EVIDENCE_LIMITED = "limited"
EVIDENCE_MODERATE = "moderate"

COUNT_COLUMNS = ["n_notes", "n_unreviewed"] + [f"n_{stance}" for stance in STANCES]
SUMMARY_COLUMNS = COUNT_COLUMNS + ["share_negative", "top_topics", "latest_date", "evidence_level"]

# optional sentiment model: https://huggingface.co/w11wo/indonesian-roberta-base-sentiment-classifier
# (RoBERTa fine-tuned on IndoNLU SmSA, MIT). config.json id2label: 0 positive, 1 neutral, 2 negative
SENTIMENT_MODEL = "w11wo/indonesian-roberta-base-sentiment-classifier"
SENTIMENT_LABEL_MAP = {
    "positive": "positive", "neutral": "neutral", "negative": "negative",
    "LABEL_0": "positive", "LABEL_1": "neutral", "LABEL_2": "negative",
}


# ---- load / validate ----------------------------------------------------------------------

def load_perception_notes(path):
    """Read the notes CSV (header-only is fine); published_date becomes datetime (NaT if empty)."""
    notes = pd.read_csv(path, dtype=str)
    missing = [c for c in PERCEPTION_COLUMNS if c not in notes.columns]
    if missing:
        raise ValueError(f"{path}: missing columns {missing}")
    notes = notes[PERCEPTION_COLUMNS].copy()
    for col in ["instansi", "topic", "stance", "source_type", "collected_by"]:
        notes[col] = notes[col].str.strip()
    raw_dates = notes["published_date"]
    notes["published_date"] = pd.to_datetime(raw_dates, format=DATE_FORMAT, errors="coerce")
    for value in raw_dates[raw_dates.notna() & notes["published_date"].isna()]:
        warnings.warn(f"perception_notes: published_date {value!r} is not YYYY-MM-DD (set to NaT)")
    return notes


def _warn_invalid(notes, column, allowed, allow_empty):
    values = notes[column]
    bad = ~values.isin(allowed) if not allow_empty else values.notna() & ~values.isin(allowed)
    for name, value in zip(notes.loc[bad, "instansi"], values[bad]):
        warnings.warn(f"perception_notes: invalid {column} {value!r} for {name!r}")


def validate_perception_notes(notes, df):
    """Warn (do not raise) about rows that would mis-merge or break the curation rules."""
    known = set(df["instansi"].dropna())
    for name in notes.loc[~notes["instansi"].isin(known), "instansi"].unique():
        warnings.warn(f"perception_notes: instansi not in formation data: {name!r}")

    _warn_invalid(notes, "topic", PERCEPTION_TOPICS, allow_empty=False)
    _warn_invalid(notes, "stance", STANCES, allow_empty=True)  # empty = not reviewed yet
    _warn_invalid(notes, "source_type", PERCEPTION_SOURCE_TYPES, allow_empty=False)

    no_source = notes["source_url"].isna() | (notes["source_url"].str.strip() == "")
    for name in notes.loc[no_source, "instansi"]:
        warnings.warn(f"perception_notes: note without source_url for {name!r}")

    too_long = notes["summary"].str.len() > MAX_SUMMARY_LENGTH
    for name in notes.loc[too_long.fillna(False), "instansi"]:
        warnings.warn(
            f"perception_notes: summary longer than {MAX_SUMMARY_LENGTH} chars for {name!r} "
            "(write a short own-words summary, do not copy text)"
        )


# ---- summary ------------------------------------------------------------------------------

def is_reviewed(notes):
    """True when a person set (or kept) the stance: valid stance and collected_by != 'auto'."""
    return notes["stance"].isin(STANCES) & (notes["collected_by"] != AUTO_COLLECTED_BY)


def evidence_level(n_notes):
    if n_notes < MIN_NOTES_FOR_EVIDENCE:
        return EVIDENCE_INSUFFICIENT
    if n_notes < MIN_NOTES_FOR_MODERATE:
        return EVIDENCE_LIMITED
    return EVIDENCE_MODERATE


def top_topics(topics, top=TOP_TOPICS_COUNT):
    """Most frequent topics, ties broken alphabetically, joined with ', '."""
    counts = topics.dropna().value_counts()
    if counts.empty:
        return ""
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return ", ".join(topic for topic, _ in ranked[:top])


def summarize_perception(notes):
    """One row per instansi (index) with counts of reviewed notes by stance; not a score."""
    reviewed_mask = is_reviewed(notes)
    reviewed = notes[reviewed_mask]
    names = pd.Index(notes["instansi"].dropna().unique(), name="instansi")

    stance_counts = (
        pd.crosstab(reviewed["instansi"], reviewed["stance"])
        .reindex(index=names, columns=STANCES, fill_value=0)
        .add_prefix("n_")
        .rename_axis(columns=None)
    )
    summary = stance_counts.copy()
    summary["n_notes"] = stance_counts.sum(axis=1)
    summary["n_unreviewed"] = (
        notes[~reviewed_mask].groupby("instansi").size().reindex(names, fill_value=0)
    )
    summary["share_negative"] = (
        summary["n_negative"] / summary["n_notes"].where(summary["n_notes"] > 0)
    ).round(2)
    by_agency = reviewed.groupby("instansi")
    summary["top_topics"] = by_agency["topic"].agg(top_topics).reindex(names).fillna("")
    summary["latest_date"] = by_agency["published_date"].max().reindex(names)
    summary["evidence_level"] = summary["n_notes"].map(evidence_level)
    return summary[SUMMARY_COLUMNS].astype({c: int for c in COUNT_COLUMNS})


def add_perception(agencies, perception_summary):
    """Join the summary onto the agency table (index = instansi); no notes -> n_notes 0."""
    result = agencies.join(perception_summary[SUMMARY_COLUMNS], how="left")
    assert len(result) == len(agencies), (
        f"add_perception: row count changed {len(agencies)} -> {len(result)} (duplicated instansi?)"
    )
    result[COUNT_COLUMNS] = result[COUNT_COLUMNS].fillna(0).astype(int)
    result["top_topics"] = result["top_topics"].fillna("")
    result["evidence_level"] = result["evidence_level"].fillna(EVIDENCE_INSUFFICIENT)
    return result


# ---- optional stance suggestion (needs the `sentiment` extra) -----------------------------

def load_sentiment_classifier(model=SENTIMENT_MODEL):
    """Lazily import transformers and build the pipeline (downloads the model on first use)."""
    try:
        from transformers import pipeline
    except ImportError as error:
        raise ImportError(
            "suggest_stance needs the optional 'sentiment' extra: "
            "uv run --extra sentiment python -m sscasn.perception fill-stances OUTPUT.csv"
        ) from error
    return pipeline("text-classification", model=model)


def suggest_stance(text, classifier=None):
    """positive / neutral / negative for one text (never 'mixed'); None for empty text.

    classifier: callable like a transformers pipeline, text -> [{"label": ..., "score": ...}].
    None loads the default model (slow: pass one in when classifying many texts).
    """
    if not isinstance(text, str) or not text.strip():
        return None
    if classifier is None:
        classifier = load_sentiment_classifier()
    result = classifier(text)
    label = (result[0] if isinstance(result, list) else result)["label"]
    if label not in SENTIMENT_LABEL_MAP:
        raise ValueError(f"suggest_stance: unknown model label {label!r}")
    return SENTIMENT_LABEL_MAP[label]


def fill_missing_stances(notes, classifier=None):
    """Suggest a stance from summary for rows with an empty stance; marks them collected_by='auto'.

    Filled rows still count as unreviewed until a person checks the stance and changes
    collected_by. Rows that already have a stance are never touched.
    """
    notes = notes.copy()
    empty = notes["stance"].isna() | (notes["stance"].str.strip() == "")
    todo = empty & notes["summary"].notna() & (notes["summary"].str.strip() != "")
    if not todo.any():
        return notes
    if classifier is None:
        classifier = load_sentiment_classifier()
    notes.loc[todo, "stance"] = notes.loc[todo, "summary"].map(
        lambda text: suggest_stance(text, classifier)
    )
    notes.loc[todo, "collected_by"] = AUTO_COLLECTED_BY
    return notes


def save_perception_notes(notes, path):
    notes = notes.copy()
    notes["published_date"] = notes["published_date"].dt.strftime(DATE_FORMAT)
    notes[PERCEPTION_COLUMNS].to_csv(path, index=False)


if __name__ == "__main__":
    from .config import PERCEPTION_NOTES_PATH

    loaded = load_perception_notes(PERCEPTION_NOTES_PATH)
    if sys.argv[1:2] == ["fill-stances"] and len(sys.argv) == 3:
        save_perception_notes(fill_missing_stances(loaded), sys.argv[2])
        print(f"wrote {sys.argv[2]} (auto stances marked collected_by={AUTO_COLLECTED_BY!r})")
    else:
        print(summarize_perception(loaded).to_string())
