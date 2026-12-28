from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline

from ..data import validate_dataset


def fit_anomaly(
    x: pd.DataFrame, *, preprocess: Any = None, seed: int = 0, trees: int = 100
) -> tuple[Pipeline, pd.Series]:
    """Fit only on history and return scores oriented so larger means more unusual."""
    validate_dataset(x)
    model = Pipeline(
        [
            ("transform", clone(preprocess) if preprocess is not None else "passthrough"),
            ("forest", IsolationForest(n_estimators=trees, random_state=seed)),
        ]
    )
    model.fit(x)
    return model, pd.Series(-np.asarray(model.score_samples(x)), index=x.index, name="anomaly")
