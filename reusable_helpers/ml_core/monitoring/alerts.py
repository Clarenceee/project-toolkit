from collections.abc import Mapping

import numpy as np
import pandas as pd


def check_limits(
    metrics: Mapping[str, float | None],
    *,
    minimum: Mapping[str, float] | None = None,
    maximum: Mapping[str, float] | None = None,
) -> pd.DataFrame:
    """Report missing measurements separately from breached project-owned limits."""
    lower = minimum or {}
    upper = maximum or {}
    names = sorted(set(lower) | set(upper))
    if not names:
        raise ValueError("Supply at least one metric limit")
    rows = []
    for name in names:
        lo, hi = lower.get(name), upper.get(name)
        if any(v is not None and not np.isfinite(v) for v in (lo, hi)) or (
            lo is not None and hi is not None and lo > hi
        ):
            raise ValueError(f"Invalid limits for {name}")
        value = metrics.get(name)
        if value is None or not np.isfinite(value):
            status = "unavailable"
        elif (lo is not None and value < lo) or (hi is not None and value > hi):
            status = "breach"
        else:
            status = "ok"
        rows.append(dict(metric=name, minimum=lo, maximum=hi, value=value, status=status))
    return pd.DataFrame(rows)
