from typing import Any, Literal

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.pipeline import Pipeline
from sklearn.utils.class_weight import compute_sample_weight

from ..data.validation import validate_dataset

Task = Literal["binary", "regression"]


def check_target(x: pd.DataFrame, y: pd.Series, task: Task) -> None:
    validate_dataset(x)
    if not y.index.equals(x.index) or y.isna().any():
        raise ValueError("Expected aligned nonmissing targets")
    if y.name is not None and y.name in x:
        raise ValueError("Remove target column from the feature frame")
    if task == "binary":
        if not y.isin([0, 1]).all():
            raise ValueError("Expected binary labels 0 and 1")
    elif task != "regression" or not np.isfinite(y.to_numpy(dtype=float)).all():
        raise ValueError("Expected binary or finite regression targets")


def fit_supervised(
    estimator: Any,
    x: pd.DataFrame,
    y: pd.Series,
    *,
    task: Task,
    preprocess: Any = None,
    balanced: bool = False,
) -> Pipeline:
    """Fit independent clones on a training partition and return the entire prediction pipeline."""
    check_target(x, y, task)
    if task == "binary" and not hasattr(estimator, "predict_proba"):
        raise ValueError("Binary models require predict_proba")
    if task == "binary" and y.nunique() != 2:
        raise ValueError("Binary training requires both classes")
    if task == "regression" and balanced:
        raise ValueError("Class balancing requires binary labels")
    steps = []
    if preprocess is not None:
        steps.append(("preprocess", clone(preprocess)))
    steps.append(("model", clone(estimator)))
    model = Pipeline(steps)
    params = {"model__sample_weight": compute_sample_weight("balanced", y)} if balanced else {}
    return model.fit(x, y, **params)


def positive_scores(model: Any, x: pd.DataFrame) -> np.ndarray:
    """Use the column for label 1 regardless of class ordering."""
    classes = np.asarray(model.classes_)
    if classes.shape != (2,) or set(classes) != {0, 1}:
        raise ValueError("Expected fitted classes 0 and 1")
    scores = np.asarray(model.predict_proba(x), dtype=float)
    if (
        scores.shape != (len(x), 2)
        or not np.isfinite(scores).all()
        or (scores < 0).any()
        or (scores > 1).any()
        or not np.allclose(scores.sum(axis=1), 1)
    ):
        raise ValueError("Invalid binary probability matrix")
    return scores[:, int(np.argmax(classes))]
