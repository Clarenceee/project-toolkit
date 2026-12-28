from collections.abc import Sequence

import numpy as np
import pandas as pd


def validate_dataset(
    frame: pd.DataFrame,
    *,
    required: Sequence[str] = (),
    key: Sequence[str] = (),
    numeric: Sequence[str] = (),
    target: str | None = None,
) -> None:
    """Check required values, optional composite uniqueness and finite observed numbers."""
    if frame.empty or not frame.columns.is_unique:
        raise ValueError("Expected nonempty data with unique columns")
    nonnull = set(required) | set(key)
    if target is not None:
        if target in numeric:
            raise ValueError("Target must be excluded from numeric predictors")
        nonnull.add(target)
    missing = (nonnull | set(numeric)).difference(frame.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")
    for col in nonnull:
        if frame[col].isna().any():
            raise ValueError(f"Missing values in {col}")
    if len(key) and frame.duplicated(list(key)).any():
        raise ValueError("Duplicate key")
    for col in numeric:
        if (
            not pd.api.types.is_numeric_dtype(frame[col])
            or np.isinf(frame[col].to_numpy(dtype=float, na_value=np.nan)).any()
        ):
            raise ValueError(f"Expected finite numeric observations in {col}")


def profile(frame: pd.DataFrame) -> pd.DataFrame:
    """Summarize every column without exposing individual records."""
    validate_dataset(frame)
    result = pd.DataFrame(
        {
            "dtype": frame.dtypes.astype(str),
            "missing": frame.isna().sum(),
            "missing_fraction": frame.isna().mean(),
            "distinct": frame.nunique(),
        }
    )
    numbers = frame.select_dtypes(include="number")
    if numbers.empty:
        return result
    return result.join(numbers.describe().T.drop(columns="count"))


def utc(values: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(values):
        raise ValueError("Use datetimes or datetime strings with explicit time units")
    times = pd.to_datetime(values, utc=True, format="mixed")
    if times.isna().any():
        raise ValueError("Missing timestamp")
    return times


def duration(frequency: str) -> pd.Timedelta:
    """Require a fixed-length duration and keep units explicit across NumPy versions."""
    offset = pd.tseries.frequencies.to_offset(frequency)
    if offset is None:
        raise ValueError("Missing duration")
    return pd.Timedelta(offset.nanos, unit="ns")


def check_availability(
    frame: pd.DataFrame, *, decision_time: str, available_at: Sequence[str]
) -> None:
    """Reject inputs whose availability at decision time cannot be established."""
    if not len(available_at):
        raise ValueError("Specify at least one availability column")
    validate_dataset(frame, required=[decision_time, *available_at])
    cutoff = utc(frame[decision_time])
    for col in available_at:
        late = utc(frame[col]) > cutoff
        if late.any():
            raise ValueError(f"{col} was unavailable for {int(late.sum())} decisions")
