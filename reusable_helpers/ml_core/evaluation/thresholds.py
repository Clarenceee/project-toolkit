from typing import Any

import numpy as np
import pandas as pd

from .metrics import binary_inputs


def threshold_table(y: Any, scores: Any, *, eligible: Any = None) -> pd.DataFrame:
    """Count all attainable nonempty decisions, keeping tied scores together."""
    labels, p, mask = binary_inputs(y, scores, eligible)
    idx = np.flatnonzero(mask)
    order = idx[np.argsort(-p[idx], kind="stable")]
    cutoffs, counts = np.unique(p[order], return_counts=True)
    alerts = counts[::-1].cumsum()
    tp = labels[order].cumsum()[alerts - 1]
    positives = int(labels.sum())
    return pd.DataFrame(
        {
            "threshold": cutoffs[::-1],
            "alerts": alerts,
            "tp": tp,
            "fp": alerts - tp,
            "fn": positives - tp,
            "recall": tp / positives if positives else np.nan,
            "precision": tp / alerts,
        }
    )


def select_threshold(
    y: Any,
    scores: Any,
    *,
    min_recall: float,
    max_alerts: int | None = None,
    eligible: Any = None,
    miss_cost: float = 0.0,
    false_alarm_cost: float = 1.0,
) -> float | None:
    """Minimize validation cost subject to recall and a total alert budget. None means infeasible."""
    if not 0 < min_recall <= 1 or (
        max_alerts is not None and (type(max_alerts) is not int or max_alerts < 0)
    ):
        raise ValueError("Specify recall in (0,1] and an optional nonnegative integer budget")
    if min(miss_cost, false_alarm_cost) < 0 or not np.isfinite([miss_cost, false_alarm_cost]).all():
        raise ValueError("Costs must be finite and nonnegative")
    table = threshold_table(y, scores, eligible=eligible)
    if max_alerts is not None:
        table = table[table.alerts <= max_alerts]
    feasible = table[table.recall >= min_recall].copy()
    if feasible.empty:
        return None
    feasible["cost"] = feasible.fp * false_alarm_cost + feasible.fn * miss_cost
    best = feasible.sort_values(["cost", "fp", "tp"], ascending=[True, True, False]).iloc[0]
    return float(best.threshold)
