from collections.abc import Sequence

import numpy as np
import pandas as pd

from ..data.validation import duration, utc, validate_dataset


def history_features(
    frame: pd.DataFrame, *, groups: Sequence[str], time: str, value: str, windows: Sequence[str]
) -> pd.DataFrame:
    """Compute per-entity statistics using only earlier timestamps, in input row order."""
    keys = list(groups)
    if not keys or len(set([*keys, time, value])) != len(keys) + 2:
        raise ValueError("Specify distinct grouping, time and value columns")
    validate_dataset(frame, required=[*keys, time, value], numeric=[value])
    periods = {name: duration(name) for name in windows}
    if (
        not periods
        or len(set(periods.values())) != len(windows)
        or min(periods.values()) <= pd.Timedelta(0)
    ):
        raise ValueError("Expected unique positive windows")
    data = frame[[*keys, time, value]].reset_index(drop=True)
    data[time] = utc(data[time])
    blocks = []
    for _, group in data.sort_values(time, kind="stable").groupby(keys, observed=True, sort=False):
        values = group.set_index(time)[value].astype(float)
        # All events at a timestamp share the history of that timestamp's first row.
        _, first, inverse = np.unique(values.index.asi8, return_index=True, return_inverse=True)
        prior = values.shift().expanding()
        features = pd.DataFrame(index=group.index)
        features["prior_count"] = first[inverse]
        features["age_seconds"] = (values.index - values.index[0]).total_seconds()
        features["since_last_seconds"] = (
            values.index.to_series().diff().dt.total_seconds().to_numpy()[first][inverse]
        )
        mean = prior.mean().to_numpy()[first][inverse]
        std = prior.std().replace(0, np.nan).to_numpy()[first][inverse]
        features[f"{value}_zscore"] = (values.to_numpy() - mean) / std
        for window, size in periods.items():
            rolled = values.rolling(size, closed="left").agg(["count", "mean", "median", "std"])
            for agg in rolled:
                column = rolled[agg]
                features[f"{value}_{agg}_{window}"] = (
                    column.fillna(0) if agg == "count" else column
                ).to_numpy()[first][inverse]
        blocks.append(features)
    result = pd.concat(blocks).sort_index()
    result.index = frame.index
    return result
