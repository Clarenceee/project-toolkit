from typing import Literal

from sklearn.decomposition import PCA, TruncatedSVD
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .selection import CorrelationFilter


def numeric_pipeline(
    *,
    correlation: float | None = None,
    reduction: Literal["pca", "svd"] | None = None,
    components: int | float | None = None,
    seed: int = 0,
) -> Pipeline:
    """Build an unfitted numeric transformer. SVD preserves sparsity without centering."""
    steps: list[tuple[str, object]] = []
    if reduction not in (None, "pca", "svd"):
        raise ValueError("Unknown reduction method")
    if (reduction is None) != (components is None):
        raise ValueError("Provide both reduction and components or neither")
    if correlation is not None:
        if reduction == "svd":
            raise ValueError("Correlation filtering needs a dense DataFrame")
        steps.append(("select", CorrelationFilter(correlation)))
    steps.extend(
        [
            ("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
            ("scale", StandardScaler(with_mean=reduction != "svd")),
        ]
    )
    if components is not None:
        count = type(components) is int and components >= 1
        if reduction == "pca" and (count or 0 < components < 1):
            steps.append(("pca", PCA(n_components=components, svd_solver="full")))
        elif reduction == "svd" and count:
            steps.append(("svd", TruncatedSVD(n_components=components, random_state=seed)))
        else:
            raise ValueError("Specify a positive integer component count or PCA variance in (0,1)")
    return Pipeline(steps)
