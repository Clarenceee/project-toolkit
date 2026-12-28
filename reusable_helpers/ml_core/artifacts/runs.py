import hashlib
import json
import platform
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Literal
from uuid import uuid4

import joblib
import numpy as np
import pandas as pd
from sklearn.utils.validation import check_is_fitted

from ..data import validate_dataset
from ..evaluation.calibration import ScoreCalibrator


@dataclass(frozen=True)
class ModelBundle:
    """A fitted estimator and the exact input and decision contract it uses."""

    model: Any
    features: tuple[str, ...]
    task: Literal["binary", "regression", "clustering", "anomaly"]
    threshold: float | None = None
    calibrator: ScoreCalibrator | None = None

    def __post_init__(self) -> None:
        if (
            not self.features
            or len(set(self.features)) != len(self.features)
            or not all(isinstance(name, str) and name for name in self.features)
        ):
            raise ValueError("Expected unique feature names")
        if not np.array_equal(
            getattr(self.model, "feature_names_in_", self.features), self.features
        ):
            raise ValueError("Feature names or order differ from the fitted model")
        if getattr(self.model, "n_features_in_", len(self.features)) != len(self.features):
            raise ValueError("Feature count differs from the fitted model")
        if self.task not in ("binary", "regression", "clustering", "anomaly"):
            raise ValueError("Unsupported task")
        operation = {"binary": "predict_proba", "anomaly": "score_samples"}.get(
            self.task, "predict"
        )
        if not hasattr(self.model, operation):
            raise ValueError(f"Model does not provide {operation}")
        check_is_fitted(self.model)
        if self.task == "binary":
            if self.calibrator is not None and not hasattr(self.calibrator, "model_"):
                raise ValueError("Expected a fitted calibrator")
            if self.threshold is None or not 0 <= self.threshold <= 1:
                raise ValueError("Binary scoring requires an explicit threshold in [0,1]")
        elif self.threshold is not None or self.calibrator is not None:
            raise ValueError("Thresholds and calibrators require binary scoring")


def save_run(
    root: Path,
    bundle: ModelBundle,
    *,
    training_features: pd.DataFrame,
    metrics: dict[str, Any],
    parameters: dict[str, Any],
    revision: str,
    metadata: dict[str, Any] | None = None,
) -> Path:
    """Publish a unique local directory only after the model and strict JSON manifest succeed."""
    validate_dataset(training_features)
    if tuple(training_features.columns) != bundle.features or not revision.strip():
        raise ValueError("Expected the training schema in fitted order and a code revision")
    digest = hashlib.sha256()
    digest.update(json.dumps(list(bundle.features)).encode())
    digest.update(pd.util.hash_pandas_object(training_features, index=False).to_numpy().tobytes())
    run_id = uuid4().hex
    manifest = dict(
        id=run_id,
        created=datetime.now(UTC).isoformat(),
        revision=revision,
        task=bundle.task,
        features=bundle.features,
        dtypes=training_features.dtypes.astype(str).to_dict(),
        train_rows=len(training_features),
        feature_fingerprint=digest.hexdigest(),
        threshold=bundle.threshold,
        calibration=bundle.calibrator.method if bundle.calibrator else None,
        parameters=parameters,
        metrics=metrics,
        metadata=metadata or {},
        python=platform.python_version(),
        versions={lib: version(lib) for lib in ("numpy", "pandas", "scikit-learn", "joblib")},
    )
    contents = json.dumps(manifest, allow_nan=False, indent=2)
    root.mkdir(parents=True, exist_ok=True)
    dest = root / run_id
    with TemporaryDirectory(dir=root, prefix=".staging-") as tmp:
        pending = Path(tmp) / "run"
        pending.mkdir()
        joblib.dump(bundle, pending / "model.joblib", compress=3)
        (pending / "manifest.json").write_text(contents + "\n", encoding="utf-8")
        pending.rename(dest)
    return dest


def load_trusted_run(path: Path) -> ModelBundle:
    """Only open trusted local artifacts. Joblib deserialization can execute code."""
    manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
    bundle = joblib.load(path / "model.joblib")
    if (
        not isinstance(bundle, ModelBundle)
        or list(bundle.features) != manifest["features"]
        or bundle.task != manifest["task"]
        or bundle.threshold != manifest["threshold"]
        or (bundle.calibrator.method if bundle.calibrator else None) != manifest["calibration"]
    ):
        raise ValueError("Model and manifest do not agree")
    return bundle


def list_runs(root: Path) -> pd.DataFrame:
    """Compare recorded settings and scores without opening any serialized models."""
    rows = [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(root.glob("*/manifest.json"))
        if not path.parent.name.startswith(".")
    ]
    return pd.json_normalize(rows)
