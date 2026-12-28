from collections.abc import Mapping
from html import escape
from pathlib import Path

import pandas as pd

from .charts import bar_chart


def compare_folds(results: pd.DataFrame, metric: str) -> pd.DataFrame:
    """Pair candidates by fold, excluding incomplete folds from all means."""
    if metric not in results and not results.empty and (results["status"] != "evaluated").all():
        results = results.assign(**{metric: float("nan")})
    table = results.pivot(index="fold", columns="candidate", values=metric)
    common = table.dropna()
    return pd.DataFrame(
        {"valid": table.count(), "paired": len(common), "mean": common.mean(), "std": common.std()}
    )


def save_report(
    path: Path,
    tables: Mapping[str, pd.DataFrame],
    *,
    title: str,
    charts: Mapping[str, pd.Series] | None = None,
) -> None:
    """Write a self-contained, escaped HTML report."""
    if not tables:
        raise ValueError("No report tables")
    head = f'<!doctype html><meta charset="utf-8"><title>{escape(title)}</title>'
    style = "<style>body{font:15px system-ui;margin:3rem;color:#183650}table{border-collapse:collapse}td,th{padding:.45rem;border-bottom:1px solid #ccd6dd;text-align:right}th{background:#e2ecf4}h2{margin-top:2rem}</style>"
    sections = [head, style, f"<h1>{escape(title)}</h1>"]
    for label, series in (charts or {}).items():
        sections.append(bar_chart(series, label=label))
    for name, table in tables.items():
        sections.extend(
            [f"<h2>{escape(name)}</h2>", table.to_html(escape=True, na_rep="—", border=0)]
        )
    path.write_text("\n".join(sections), encoding="utf-8")
