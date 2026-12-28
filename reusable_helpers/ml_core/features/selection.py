import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.utils.validation import check_is_fitted

from ..data import validate_dataset


class CorrelationFilter(TransformerMixin, BaseEstimator):
    """Keep the first nonconstant representative in input order using training correlations."""

    def __init__(self, threshold: float = 0.95):
        self.threshold = threshold

    def fit(self, X: pd.DataFrame, y: object = None) -> "CorrelationFilter":
        if not 0 < self.threshold <= 1:
            raise ValueError("threshold must be in (0,1]")
        validate_dataset(X, numeric=list(X.columns))
        corr = X.corr().abs()
        keep: list[str] = []
        for col in X:
            if X[col].nunique() > 1 and not (corr.loc[col, keep] >= self.threshold).any():
                keep.append(col)
        if not keep:
            raise ValueError("All columns are constant or entirely missing")
        self.feature_names_in_ = X.columns.to_numpy(copy=True)
        self.n_features_in_ = len(X.columns)
        self.selected_ = keep
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        check_is_fitted(self, "selected_")
        if not np.array_equal(self.feature_names_in_, X.columns):
            raise ValueError("Input columns differ from training")
        return X[self.selected_].copy()

    def get_feature_names_out(self, input_features: object = None) -> np.ndarray:
        check_is_fitted(self, "selected_")
        return np.asarray(self.selected_, dtype=object)
