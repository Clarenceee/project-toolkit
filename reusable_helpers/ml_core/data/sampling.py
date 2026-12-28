import numpy as np
import pandas as pd


def hard_negatives(target: pd.Series, anomaly: pd.Series, *, fraction: float) -> np.ndarray:
    """Keep all positives and a fraction of the highest ranked negatives by position."""
    if (
        not target.index.equals(anomaly.index)
        or not target.isin([0, 1]).all()
        or target.nunique() != 2
    ):
        raise ValueError("Expected aligned scores and both target classes 0 and 1")
    if (
        not 0 < fraction <= 1
        or not np.isfinite(anomaly.to_numpy(dtype=float, na_value=np.nan)).all()
    ):
        raise ValueError("Expected finite scores and fraction in (0,1]")
    keep = target.to_numpy(dtype=bool, copy=True)
    neg = np.flatnonzero(~keep)
    order = np.argsort(-anomaly.to_numpy(dtype=float)[neg], kind="stable")
    keep[neg[order[: max(1, int(len(neg) * fraction))]]] = True
    return np.flatnonzero(keep)
