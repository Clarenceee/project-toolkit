import pandas as pd


def check_parity(
    batch: pd.DataFrame, online: pd.DataFrame, *, rtol: float = 1e-7, atol: float = 1e-10
) -> None:
    """Assert the same records, ordered columns, missing values and results on both paths."""
    if batch.empty or not batch.index.is_unique or not batch.columns.is_unique:
        raise ValueError("Parity checks need a nonempty frame with unique row keys and columns")
    pd.testing.assert_frame_equal(
        batch, online, check_dtype=False, check_exact=False, rtol=rtol, atol=atol
    )
