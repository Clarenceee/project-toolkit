from collections.abc import Mapping
from typing import Any

import numpy as np
from sklearn.ensemble import VotingClassifier


def soft_vote(
    models: Mapping[str, Any], weights: Mapping[str, float] | None = None
) -> VotingClassifier:
    """Match named weights to their estimators before fitting an unfitted soft voter."""
    if len(models) < 2 or (weights is not None and set(weights) != set(models)):
        raise ValueError("Provide at least two models and matching weight names")
    values = None
    if weights is not None:
        values = [weights[name] for name in models]
        if not np.isfinite(values).all() or min(values) < 0 or sum(values) <= 0:
            raise ValueError("Weights must be finite, nonnegative and have positive total")
    return VotingClassifier(estimators=list(models.items()), weights=values, voting="soft")
