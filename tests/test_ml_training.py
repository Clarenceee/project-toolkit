import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.tree import DecisionTreeClassifier

from reusable_helpers.ml_core.artifacts import ModelBundle, list_runs, load_trusted_run, save_run
from reusable_helpers.ml_core.evaluation.calibration import ScoreCalibrator
from reusable_helpers.ml_core.experiments import ablation, parameter_trials
from reusable_helpers.ml_core.explainability import (
    importance_stability,
    permutation_report,
    shap_report,
)
from reusable_helpers.ml_core.features import numeric_pipeline
from reusable_helpers.ml_core.inference import check_parity, predict
from reusable_helpers.ml_core.reporting import compare_folds, save_report
from reusable_helpers.ml_core.training import (
    benchmark,
    cluster_stability,
    fit_anomaly,
    fit_supervised,
    soft_vote,
)


class TrainingTests(unittest.TestCase):
    def setUp(self):
        self.x = pd.DataFrame({"a": [-1, 1] * 12, "b": range(24)})
        self.y = pd.Series([0, 1] * 12, name="label")
        self.folds = [(np.arange(8), np.arange(8, 16)), (np.arange(16), np.arange(16, 24))]
        self.est = LogisticRegression()

    def test_cross_validation_clones_estimators_and_transformers(self):
        pre = numeric_pipeline()
        models = {"log": self.est, "tree": DecisionTreeClassifier(random_state=0)}
        scores = benchmark(
            models,
            self.x,
            self.y,
            task="binary",
            folds=iter(self.folds),
            preprocess=pre,
            balanced=True,
        )
        self.assertFalse(hasattr(pre, "n_features_in_"))
        self.assertFalse(hasattr(self.est, "coef_"))
        self.assertEqual(len(scores), 4)
        self.assertTrue(scores.average_precision.eq(1).all())
        scores.loc[1, "average_precision"] = np.nan
        paired = compare_folds(scores, "average_precision")
        self.assertTrue(paired.paired.eq(1).all())

    def test_reject_leakage(self):
        with self.assertRaisesRegex(ValueError, "overlap"):
            benchmark(
                {"log": self.est},
                self.x,
                self.y,
                task="binary",
                folds=[(np.array([1, 2]), np.array([2]))],
            )
        with self.assertRaisesRegex(ValueError, "target"):
            fit_supervised(self.est, self.x.assign(label=self.y), self.y, task="binary")
        with self.assertRaisesRegex(ValueError, "aligned"):
            fit_supervised(self.est, self.x, self.y.iloc[::-1], task="binary")

    def test_single_class_windows_are_visible(self):
        y = self.y.copy()
        y.iloc[:8] = 0
        table = benchmark({"log": self.est}, self.x, y, task="binary", folds=self.folds)
        self.assertEqual(list(table.status), ["single-class training", "evaluated"])

    def test_regression(self):
        y = pd.Series(3 * self.x.b + 2, name="outcome")
        results = benchmark(
            {"ols": LinearRegression()}, self.x, y, task="regression", folds=self.folds
        )
        self.assertLess(results.mae.max(), 1e-8)
        fitted = fit_supervised(LinearRegression(), self.x, y, task="regression")
        bundle = ModelBundle(fitted, ("a", "b"), "regression")
        np.testing.assert_allclose(predict(bundle, self.x).prediction, y)

    def test_ensemble_weights(self):
        models = {"log": self.est, "tree": DecisionTreeClassifier(random_state=0)}
        ensemble = soft_vote(models, weights={"tree": 3, "log": 1})
        self.assertEqual(ensemble.weights, [1, 3])
        result = benchmark({"all": ensemble}, self.x, self.y, task="binary", folds=self.folds)
        self.assertTrue(result.recall.eq(1).all())
        with self.assertRaises(ValueError):
            soft_vote(models, {"other": 1})

    def test_reproducible_search_and_ablation(self):
        def run_search(trials: int | None = None) -> pd.DataFrame:
            return parameter_trials(
                self.est,
                self.x,
                self.y,
                task="binary",
                parameters={"C": [0.5, 1, 2]},
                folds=self.folds,
                trials=trials,
            )

        self.assertEqual(len(run_search()), 6)
        a = run_search(2)
        b = run_search(2)
        pd.testing.assert_frame_equal(a, b)
        self.assertEqual(len(a), 4)
        analysis = ablation(
            self.est,
            self.x,
            self.y,
            task="binary",
            folds=iter(self.folds),
            groups={"drop_a": ["a"]},
        )
        self.assertEqual(analysis.candidate.tolist(), ["baseline", "baseline", "drop_a", "drop_a"])

    def test_cluster_reassignment_and_anomaly_direction(self):
        matrix = self.x.assign(b=self.x.a * 3 + self.x.b * 0.001)
        model, stats = cluster_stability(
            KMeans(n_clusters=2, n_init=2, random_state=0),
            matrix,
            preprocess=numeric_pipeline(reduction="pca", components=0.95),
            draws=4,
        )
        self.assertEqual(stats["dimensions"], 1)
        self.assertEqual(stats["mean_ari"], 1)
        np.testing.assert_array_equal(
            predict(ModelBundle(model, ("a", "b"), "clustering"), matrix).prediction,
            model.predict(matrix),
        )
        forest, scores = fit_anomaly(matrix, trees=5)
        self.assertTrue(
            np.allclose(predict(ModelBundle(forest, ("a", "b"), "anomaly"), matrix).score, scores)
        )

    def test_reuse_explanations_without_a_shap_dependency(self):
        values = np.array([[-2, 1], [3, -1]])
        summary = shap_report(values, ["a", "b"])
        self.assertEqual(summary.importance.tolist(), [2.5, 1])
        with self.assertRaises(ValueError):
            shap_report(pd.DataFrame(values, columns=["a", "b"]), ["b", "a"])
        model = fit_supervised(self.est, self.x.iloc[:12], self.y.iloc[:12], task="binary")
        perm = permutation_report(
            model, self.x.iloc[12:], self.y.iloc[12:], scoring="accuracy", repeats=3
        )
        self.assertEqual(perm.index[0], "a")
        table = importance_stability({"first": summary.importance, "second": perm.importance})
        self.assertEqual(table.loc["a", "rank_std"], 0)

    def test_artifact_roundtrip_and_feature_parity(self):
        model = fit_supervised(
            self.est,
            self.x.iloc[:12],
            self.y.iloc[:12],
            task="binary",
            preprocess=numeric_pipeline(),
        )
        calibration = ScoreCalibrator().fit(
            self.y.iloc[12:16], model.predict_proba(self.x.iloc[12:16])[:, 1]
        )
        bundle = ModelBundle(model, ("a", "b"), "binary", threshold=0.5, calibrator=calibration)
        held = self.x.iloc[16:]
        before = predict(bundle, held)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            kwargs = dict(
                training_features=self.x.iloc[:12],
                metrics={"score": 0.75},
                parameters={},
                revision="v1",
            )
            path = save_run(root, bundle, **kwargs)
            self.assertNotEqual(path, save_run(root, bundle, **kwargs))
            self.assertEqual(list_runs(root)["metrics.score"].tolist(), [0.75, 0.75])
            replay = load_trusted_run(path)
            after = predict(replay, held[["b", "a"]])
            check_parity(before, after)
            self.assertTrue(before.prediction.any())
            self.assertFalse(
                predict(replay, held, eligible=pd.Series(False, index=held.index)).prediction.any()
            )
            with self.assertRaises(ValueError):
                predict(replay, held[["a"]])
            with self.assertRaises(AssertionError):
                check_parity(before, after.assign(score=0.1))
            with self.assertRaises(ValueError):
                save_run(root, bundle, **{**kwargs, "metrics": {"bad": np.nan}})
            self.assertEqual(len(list_runs(root)), 2)

    def test_html_escapes_names_and_cells(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "output.html"
            save_report(path, {"<bad>": pd.DataFrame({"column": ["<bad>"]})}, title="<bad>")
            self.assertNotIn("<bad>", path.read_text())

    def test_chart_escapes_labels_and_ignores_unusable_folds(self):
        from reusable_helpers.ml_core.reporting import bar_chart

        self.assertNotIn("<x>", bar_chart(pd.Series([1], index=["<x>"]), label="<x>"))
        frame = benchmark({"a": self.est}, self.x, self.y * 0, task="binary", folds=self.folds)
        self.assertEqual(compare_folds(frame, "roc_auc").paired.iloc[0], 0)

    def test_unfitted_artifact_rejected(self):
        with self.assertRaises(ValueError):
            ModelBundle(self.est, ("a", "b"), "binary", threshold=0.5)
