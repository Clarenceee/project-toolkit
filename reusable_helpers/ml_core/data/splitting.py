from collections.abc import Iterator

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

from .validation import duration, utc, validate_dataset


def chronological_split(
    frame: pd.DataFrame, time: str, *, train: float = 0.7, validation: float = 0.15
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return ordered copies, keeping equal timestamps on the same side of each cut."""
    if not (0 < train < train + validation < 1):
        raise ValueError("Each partition needs a positive fraction")
    validate_dataset(frame, required=[time])
    t = utc(frame[time])
    a, b = t.quantile([train, train + validation])
    order = np.argsort(t.array.asi8, kind="stable")
    sorted_t = t.iloc[order]
    i, j = sorted_t.searchsorted([a, b], side="right")
    if not 0 < i < j < len(frame):
        raise ValueError("Timestamp ties or insufficient data leave an empty partition")
    return frame.iloc[order[:i]].copy(), frame.iloc[order[i:j]].copy(), frame.iloc[order[j:]].copy()


def grouped_split(
    frame: pd.DataFrame, group: str, *, test: float = 0.2, seed: int = 0
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Hold out entire groups, independent of time."""
    validate_dataset(frame, required=[group])
    if not 0 < test < 1:
        raise ValueError("test must be a fraction in (0,1)")
    a, b = next(
        GroupShuffleSplit(n_splits=1, test_size=float(test), random_state=seed).split(
            frame, groups=frame[group]
        )
    )
    return frame.iloc[a].copy(), frame.iloc[b].copy()


def walk_forward(
    development: pd.DataFrame,
    time: str,
    *,
    windows: int,
    label_time: str | None = None,
    gap: str = "0s",
) -> Iterator[tuple[np.ndarray, np.ndarray]]:
    """Yield positional train and validation indices over blocks of unique timestamps."""
    validate_dataset(development, required=[time])
    t = utc(development[time])
    known = utc(development[label_time]) if label_time is not None else t
    if (known < t).any():
        raise ValueError("Label time precedes event time")
    delta = duration(gap)
    times = t.sort_values().unique()
    if (
        not isinstance(windows, int)
        or not 1 <= windows < len(times)
        or pd.isna(delta)
        or delta < pd.Timedelta(0)
    ):
        raise ValueError("Need a nonnegative gap and enough unique times for all windows")
    order = np.argsort(t.array.asi8, kind="stable")
    for block in np.array_split(np.arange(len(times)), windows + 1)[1:]:
        start, end = times[block[0]], times[block[-1]]
        past = (t < start - delta) & (known < start)
        fit = order[past.to_numpy()[order]]
        if not len(fit):
            raise ValueError("No eligible training rows before validation")
        yield fit, order[t.between(start, end).to_numpy()[order]]
