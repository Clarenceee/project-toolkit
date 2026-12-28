import pandas as pd

from ..data.validation import utc
from ..evaluation import slice_metrics


def performance_by_period(
    times: pd.Series,
    labels: pd.Series,
    scores: pd.Series,
    *,
    threshold: float,
    period: str = "W",
    eligible: pd.Series | None = None,
) -> pd.DataFrame:
    """Evaluate labelled periods in UTC. Only include outcomes that have matured."""
    groups = utc(times).dt.tz_localize(None).dt.to_period(period)
    return (
        slice_metrics(labels, scores, groups, threshold=threshold, eligible=eligible)
        .sort_values("group")
        .reset_index(drop=True)
    )


def alert_load(times: pd.Series, alerts: pd.Series, *, daily_capacity: int) -> pd.DataFrame:
    """Count calendar-day decisions, including zero-traffic days inside the observation span."""
    if (
        times.empty
        or not times.index.equals(alerts.index)
        or not pd.api.types.is_bool_dtype(alerts)
        or alerts.isna().any()
    ):
        raise ValueError("Expected aligned, complete boolean decisions")
    if type(daily_capacity) is not int or daily_capacity < 0:
        raise ValueError("daily_capacity must be a nonnegative integer")
    daily = pd.Series(alerts.to_numpy(dtype=int), index=utc(times)).resample("D").sum()
    return pd.DataFrame({"alerts": daily, "excess": (daily - daily_capacity).clip(lower=0)})
