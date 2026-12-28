import numpy as np
import pandas as pd

from ..artifacts import ModelBundle
from ..data import validate_dataset
from ..training import positive_scores


def predict(
    bundle: ModelBundle, frame: pd.DataFrame, *, eligible: pd.Series | None = None
) -> pd.DataFrame:
    """Enforce the recorded schema and apply the same fitted transforms and decision rule."""
    validate_dataset(frame)
    if set(frame) != set(bundle.features):
        raise ValueError("Unexpected or missing feature columns")
    x = frame.loc[:, list(bundle.features)]
    result = pd.DataFrame(index=x.index)
    if bundle.task == "binary":
        raw = positive_scores(bundle.model, x)
        scores = bundle.calibrator.transform(raw) if bundle.calibrator is not None else raw
        result["raw_score"] = raw
        result["score"] = scores
        if bundle.threshold is None:
            raise ValueError("Missing binary threshold")
        result["prediction"] = scores >= bundle.threshold
        if eligible is not None:
            if (
                not x.index.equals(eligible.index)
                or not pd.api.types.is_bool_dtype(eligible)
                or eligible.isna().any()
            ):
                raise ValueError("Eligibility requires one aligned boolean per row")
            result["prediction"] &= eligible.to_numpy(dtype=bool)
    elif eligible is not None:
        raise ValueError("Eligibility only applies to binary decisions")
    elif bundle.task == "anomaly":
        result["score"] = -np.asarray(bundle.model.score_samples(x))
    else:
        result["prediction"] = bundle.model.predict(x)
    return result
