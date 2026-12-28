from typing import Any, Literal

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss

from .metrics import binary_inputs


def calibration_report(
    y: Any, scores: Any, *, bins: int = 10
) -> tuple[dict[str, float], pd.DataFrame]:
    """Return Brier score, log loss and reliability by occupied probability bin."""
    labels, p, _ = binary_inputs(y, scores)
    if type(bins) is not int or bins < 1:
        raise ValueError("bins must be a positive integer")
    frame = pd.DataFrame({"probability": p, "observed": labels})
    groups = frame.groupby(np.minimum((p * bins).astype(int), bins - 1))
    summary = groups.agg(
        rows=("observed", "size"),
        positives=("observed", "sum"),
        predicted=("probability", "mean"),
        observed=("observed", "mean"),
    )
    return {
        "brier": float(np.mean((labels - p) ** 2)),
        "log_loss": float(log_loss(labels, p, labels=[0, 1])),
    }, summary


class ScoreCalibrator:
    """Fit on held-out probabilities from an already fitted binary model."""

    def __init__(self, method: Literal["sigmoid", "isotonic"] = "sigmoid"):
        if method not in ("sigmoid", "isotonic"):
            raise ValueError("Unknown calibration method")
        self.method = method

    def fit(self, y: Any, scores: Any) -> "ScoreCalibrator":
        labels, p, _ = binary_inputs(y, scores)
        if len(np.unique(labels)) != 2:
            raise ValueError("Calibration requires both classes")
        self.model_: Any = (
            IsotonicRegression(out_of_bounds="clip").fit(p, labels)
            if self.method == "isotonic"
            else LogisticRegression().fit(p[:, None], labels)
        )
        return self

    def transform(self, scores: Any) -> np.ndarray:
        if not hasattr(self, "model_"):
            raise ValueError("Calibrator must be fitted first")
        p = np.asarray(scores, dtype=float)
        if p.ndim != 1 or not len(p) or not np.isfinite(p).all() or np.any((p < 0) | (p > 1)):
            raise ValueError("Expected a vector of finite probabilities in [0,1]")
        return (
            self.model_.predict(p)
            if self.method == "isotonic"
            else self.model_.predict_proba(p[:, None])[:, 1]
        )
