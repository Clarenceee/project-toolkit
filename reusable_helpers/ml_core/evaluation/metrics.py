from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    mean_absolute_error,
    mean_squared_error,
    r2_score,
    roc_auc_score,
)


def binary_inputs(
    y: Any, scores: Any, eligible: Any = None
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Validate positional observation arrays before computing scores or decisions."""
    indexed = [v.index for v in (y, scores, eligible) if isinstance(v, pd.Series)]
    if any(not indexed[0].equals(idx) for idx in indexed):
        raise ValueError("Series indices must match")
    labels = np.asarray(y)
    p = np.asarray(scores, dtype=float)
    if labels.ndim != 1 or not labels.size or not np.isin(labels, [0, 1]).all():
        raise ValueError("Expected a nonempty vector of binary labels")
    if p.shape != labels.shape or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
        raise ValueError("Expected one probability in [0,1] per label")
    mask = np.ones(len(labels), bool) if eligible is None else np.asarray(eligible)
    if mask.shape != labels.shape or mask.dtype.kind != "b":
        raise ValueError("Expected an aligned boolean eligibility mask")
    return labels.astype(int), p, mask


def classification_metrics(
    y: Any, scores: Any, *, threshold: float = 0.5, eligible: Any = None
) -> dict[str, float | int | None]:
    """Evaluate raw rankings and final binary decisions, retaining ineligible positives."""
    labels, p, mask = binary_inputs(y, scores, eligible)
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must be in [0,1]")
    flags = mask & (p >= threshold)
    positives = int(labels.sum())
    tp = int(labels[flags].sum())
    fp = int(flags.sum()) - tp
    fn = positives - tp
    both = 0 < positives < len(p)
    return dict(
        rows=len(p),
        positives=positives,
        alerts=tp + fp,
        tp=tp,
        fp=fp,
        tn=len(p) - positives - fp,
        fn=fn,
        precision=tp / (tp + fp) if tp + fp else None,
        recall=tp / positives if positives else None,
        f1=2 * tp / (2 * tp + fp + fn) if tp + fp + fn else None,
        average_precision=float(average_precision_score(labels, p)) if both else None,
        roc_auc=float(roc_auc_score(labels, p)) if both else None,
    )


def slice_metrics(
    y: Any, scores: Any, groups: Any, *, threshold: float = 0.5, eligible: Any = None
) -> pd.DataFrame:
    """Evaluate each caller-defined cohort, retaining null and single-class groups."""
    labels, p, mask = binary_inputs(y, scores, eligible)
    if np.shape(groups) != labels.shape:
        raise ValueError("Expected one group per observation")
    if isinstance(groups, pd.Series) and any(
        isinstance(a, pd.Series) and not groups.index.equals(a.index) for a in (y, scores, eligible)
    ):
        raise ValueError("Series indices must match")
    series = pd.Series(np.asarray(groups))
    return pd.DataFrame(
        [
            {
                "group": key,
                **classification_metrics(
                    labels[idx], p[idx], threshold=threshold, eligible=mask[idx]
                ),
            }
            for key, idx in series.groupby(series, dropna=False, sort=False).indices.items()
        ]
    )


def regression_metrics(y: Any, predictions: Any) -> dict[str, float | None]:
    if (
        isinstance(y, pd.Series)
        and isinstance(predictions, pd.Series)
        and not y.index.equals(predictions.index)
    ):
        raise ValueError("Series indices must match")
    if np.ndim(y) != 1 or np.shape(y) != np.shape(predictions):
        raise ValueError("Expected one prediction per regression target")
    return {
        "mae": float(mean_absolute_error(y, predictions)),
        "rmse": float(np.sqrt(mean_squared_error(y, predictions))),
        "r2": (
            float(r2_score(y, predictions))
            if len(y) > 1 and np.ptp(np.asarray(y, dtype=float)) > 0
            else None
        ),
    }
