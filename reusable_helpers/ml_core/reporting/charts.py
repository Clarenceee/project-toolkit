from html import escape

import numpy as np
import pandas as pd


def bar_chart(series: pd.Series, *, label: str) -> str:
    """Render labelled, zero-based bars for finite nonnegative metrics without external assets."""
    values = series.to_numpy(dtype=float)
    if not values.size or not np.isfinite(values).all() or values.min() < 0:
        raise ValueError("Charts require nonnegative finite values")
    maximum = float(values.max()) or 1.0
    parts = [f"<figure><figcaption>{escape(label)}</figcaption>"]
    for key, value in zip(series.index, values, strict=True):
        parts.append(
            f'<div><span>{escape(str(key))}</span> <meter aria-label="{escape(str(key))}" min="0" max="{maximum}" value="{value}"></meter> {value:.5g}</div>'
        )
    return "".join(parts) + "</figure>"
