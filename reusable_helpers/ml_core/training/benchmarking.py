from collections.abc import Iterable, Mapping
from typing import Any

import numpy as np
import pandas as pd

from ..evaluation import classification_metrics, regression_metrics
from .supervised import Task, check_target, fit_supervised, positive_scores

Folds = Iterable[tuple[np.ndarray, np.ndarray]]


def checked_folds(folds: Folds, size: int) -> list[tuple[np.ndarray, np.ndarray]]:
    pairs = []
    for train, val in folds:
        a, b = np.asarray(train), np.asarray(val)
        for indices in (a, b):
            if (
                indices.ndim != 1
                or indices.dtype.kind not in "iu"
                or not indices.size
                or indices.min() < 0
                or indices.max() >= size
                or len(np.unique(indices)) != len(indices)
            ):
                raise ValueError("Invalid fold indices")
        if np.intersect1d(a, b).size:
            raise ValueError("Training and validation rows overlap")
        pairs.append((a, b))
    if not pairs:
        raise ValueError("No validation folds supplied")
    return pairs


def benchmark(
    candidates: Mapping[str, Any],
    x: pd.DataFrame,
    y: pd.Series,
    *,
    task: Task,
    folds: Folds,
    preprocess: Any = None,
    balanced: bool = False,
    threshold: float = 0.5,
) -> pd.DataFrame:
    """Evaluate cloned models on identical development folds. Leave the final test out."""
    check_target(x, y, task)
    if not candidates:
        raise ValueError("Specify at least one candidate")
    rows: list[dict[str, Any]] = []
    for i, (train, val) in enumerate(checked_folds(folds, len(x))):
        for name, estimator in candidates.items():
            row: dict[str, Any] = dict(
                candidate=name, fold=i, train_rows=len(train), validation_rows=len(val)
            )
            if task == "binary" and y.iloc[train].nunique() < 2:
                rows.append({**row, "status": "single-class training"})
                continue
            model = fit_supervised(
                estimator,
                x.iloc[train],
                y.iloc[train],
                task=task,
                preprocess=preprocess,
                balanced=balanced,
            )
            if task == "binary":
                row.update(
                    classification_metrics(
                        y.iloc[val], positive_scores(model, x.iloc[val]), threshold=threshold
                    )
                )
            else:
                row.update(regression_metrics(y.iloc[val], model.predict(x.iloc[val])))
            rows.append({**row, "status": "evaluated"})
    return pd.DataFrame(rows)
