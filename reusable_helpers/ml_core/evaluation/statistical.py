from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd


def group_bootstrap(
    frame: pd.DataFrame,
    group: str,
    metric: Callable[[pd.DataFrame], float | None],
    *,
    draws: int = 1000,
    confidence: float = 0.95,
    seed: int = 0,
) -> dict[str, Any]:
    """Resample entire independent groups and report undefined replicates explicitly."""
    groups = list(frame.groupby(group, dropna=False, observed=True).indices.values())
    if frame[group].isna().any() or len(groups) < 2 or not 0 < confidence < 1 or draws < 2:
        raise ValueError("Need at least two observed groups and draws, and confidence in (0,1)")
    rng = np.random.default_rng(seed)
    values = []
    for _ in range(draws):
        sample = np.concatenate([groups[i] for i in rng.integers(0, len(groups), size=len(groups))])
        value = metric(frame.iloc[sample])
        if value is not None and np.isfinite(value):
            values.append(float(value))
    alpha = (1 - confidence) / 2
    limits = np.quantile(values, [alpha, 1 - alpha]).tolist() if len(values) == draws else None
    return dict(
        estimate=metric(frame),
        groups=len(groups),
        valid_draws=len(values),
        draws=draws,
        interval=limits,
    )
