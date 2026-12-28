from collections.abc import Mapping, Sequence
from typing import Any

import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import ParameterGrid, ParameterSampler

from ..training.benchmarking import Folds, benchmark, checked_folds
from ..training.supervised import Task


def parameter_trials(
    estimator: Any,
    x: pd.DataFrame,
    y: pd.Series,
    *,
    task: Task,
    folds: Folds,
    parameters: dict[str, Any],
    trials: int | None = None,
    seed: int = 0,
    preprocess: Any = None,
) -> pd.DataFrame:
    """Compare grid or randomized settings without selecting a winner or touching a test set."""
    if not parameters or (trials is not None and trials < 1):
        raise ValueError("Specify a parameter space and positive trial count")
    settings = (
        ParameterGrid(parameters)
        if trials is None
        else ParameterSampler(parameters, n_iter=trials, random_state=seed)
    )
    configs = {str(i): params for i, params in enumerate(settings)}
    candidates = {key: clone(estimator).set_params(**params) for key, params in configs.items()}
    result = benchmark(candidates, x, y, task=task, folds=folds, preprocess=preprocess)
    return result.assign(parameters=result.candidate.map(configs))


def ablation(
    estimator: Any,
    x: pd.DataFrame,
    y: pd.Series,
    *,
    task: Task,
    folds: Folds,
    groups: Mapping[str, Sequence[str]],
    preprocess: Any = None,
) -> pd.DataFrame:
    """Compare the complete feature set with one family omitted at a time."""
    if not groups or "baseline" in groups:
        raise ValueError("Specify named groups other than baseline")
    pairs = checked_folds(folds, len(x))
    results = []
    for name, columns in {"baseline": [], **groups}.items():
        if name != "baseline" and not len(columns):
            raise ValueError("Cannot ablate an empty group")
        subset = x.drop(columns=list(columns))
        results.append(
            benchmark({name: estimator}, subset, y, task=task, folds=pairs, preprocess=preprocess)
        )
    return pd.concat(results, ignore_index=True)
