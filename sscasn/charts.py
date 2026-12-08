"""Plotly figures (returned, not shown)."""

import plotly.express as px

from .reporting import shorten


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
