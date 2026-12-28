from typing import Any

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.metrics import adjusted_rand_score, davies_bouldin_score, silhouette_score
from sklearn.pipeline import Pipeline

from ..data import validate_dataset


def cluster_stability(
    estimator: Any, x: pd.DataFrame, *, preprocess: Any, draws: int = 30, seed: int = 0
) -> tuple[Pipeline, dict[str, float | int]]:
    """Refit all transforms per bootstrap and reassign the reference rows with predict."""
    validate_dataset(x)
    if draws < 1 or not hasattr(estimator, "predict"):
        raise ValueError("Specify positive draws and a clusterer with predict")
    pipeline = Pipeline([("preprocess", clone(preprocess)), ("cluster", clone(estimator))])
    labels = pipeline.fit(x).predict(x)
    matrix = pipeline[:-1].transform(x)
    _, counts = np.unique(labels, return_counts=True)
    if not 1 < len(counts) < len(x):
        raise ValueError("Need between two and n-1 clusters")
    rng = np.random.default_rng(seed)
    stability = []
    collapsed = 0
    for _ in range(draws):
        sample = x.iloc[rng.integers(0, len(x), size=len(x))]
        other = clone(pipeline).fit(sample).predict(x)
        collapsed += int(len(np.unique(other)) < len(counts))
        stability.append(adjusted_rand_score(labels, other))
    return pipeline, dict(
        clusters=len(counts),
        minimum_size=int(counts.min()),
        dimensions=int(matrix.shape[1]),
        silhouette=float(silhouette_score(matrix, labels)),
        davies_bouldin=float(davies_bouldin_score(matrix, labels)),
        mean_ari=float(np.mean(stability)),
        p10_ari=float(np.quantile(stability, 0.1)),
        collapsed=collapsed,
    )
