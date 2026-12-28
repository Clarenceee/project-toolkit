from collections.abc import Iterable
from typing import Any

import numpy as np
import pandas as pd

from .metrics import binary_inputs, classification_metrics


def entity_report(
    entities: pd.Series,
    y: pd.Series,
    scores: pd.Series,
    *,
    seen: Iterable[Any],
    threshold: float,
    eligible: pd.Series | None = None,
) -> pd.DataFrame:
    """Assess generalization using membership frozen at the training cutoff."""
    if entities.isna().any() or not entities.index.equals(y.index):
        raise ValueError("Expected an aligned, nonmissing entity per observation")
    labels, p, mask = binary_inputs(y, scores, eligible)
    known = entities.isin(set(seen)).to_numpy()
    rows = []
    for cohort, idx in (("known", known), ("new", ~known)):
        if not idx.any():
            continue
        positive = entities[idx & (labels == 1)].value_counts()
        rows.append(
            dict(
                cohort=cohort,
                entities=entities[idx].nunique(),
                positive_entities=int((positive > 0).sum()),
                largest_positive_share=(
                    float(positive.max() / positive.sum()) if positive.sum() else None
                ),
                **classification_metrics(
                    labels[idx], p[idx], threshold=threshold, eligible=mask[idx]
                ),
            )
        )
    return pd.DataFrame(rows)


def errors(
    y: pd.Series, scores: pd.Series, *, threshold: float, eligible: pd.Series | None = None
) -> pd.DataFrame:
    """Return only incorrect decisions, indexed for a project-owned join to source records."""
    labels, p, mask = binary_inputs(y, scores, eligible)
    if not 0 <= threshold <= 1 or not y.index.is_unique:
        raise ValueError("Expected a threshold in [0,1] and unique record keys")
    raw = p >= threshold
    result = pd.DataFrame(
        {
            "score": p,
            "target": labels,
            "eligible": mask,
            "suppressed": raw & ~mask,
            "error": np.where(labels == 1, "false_negative", "false_positive"),
        },
        index=y.index,
    )
    return result[(raw & mask) != labels]
