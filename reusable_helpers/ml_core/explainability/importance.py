from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance

from ..data import validate_dataset


def permutation_report(
    model: Any, x: pd.DataFrame, y: pd.Series, *, scoring: str, repeats: int = 10, seed: int = 0
) -> pd.DataFrame:
    """Measure mean score loss and variation on held-out named inputs."""
    validate_dataset(x)
    if not x.index.equals(y.index):
        raise ValueError("Misaligned validation labels")
    result = permutation_importance(
        model, x, y, scoring=scoring, n_repeats=repeats, random_state=seed
    )
    return pd.DataFrame(
        {"importance": result.importances_mean, "std": result.importances_std}, index=x.columns
    ).sort_values("importance", ascending=False)


def shap_report(values: Any, features: Sequence[str], *, output: int | None = None) -> pd.DataFrame:
    """Summarize caller-computed SHAP values for one output with explicit feature order."""
    arr = np.asarray(getattr(values, "values", values), dtype=float)
    names = list(features)
    source_names = getattr(values, "feature_names", None)
    if isinstance(values, pd.DataFrame):
        source_names = values.columns
    if source_names is not None and list(source_names) != names:
        raise ValueError("Feature order differs from supplied explanations")
    if output is not None:
        if arr.ndim != 3 or not 0 <= output < arr.shape[2]:
            raise ValueError("Expected a valid output index for (rows,features,outputs)")
        arr = arr[:, :, output]
    if (
        arr.ndim != 2
        or not arr.size
        or len(set(names)) != len(names)
        or arr.shape[1] != len(names)
        or not np.isfinite(arr).all()
    ):
        raise ValueError("Expected finite contributions for one output and unique feature names")
    return pd.DataFrame(
        {"importance": np.abs(arr).mean(axis=0), "mean_signed": arr.mean(axis=0)}, index=names
    ).sort_values("importance", ascending=False)


def importance_stability(windows: Mapping[str, pd.Series]) -> pd.DataFrame:
    """Compare per-feature rank across windows, recording support for missing features."""
    if len(windows) < 2:
        raise ValueError("Supply at least two windows")
    ranks = pd.DataFrame(windows).rank(ascending=False)
    return pd.DataFrame(
        {
            "windows": ranks.count(axis=1),
            "mean_rank": ranks.mean(axis=1),
            "rank_std": ranks.std(axis=1),
        }
    ).sort_values("mean_rank")
