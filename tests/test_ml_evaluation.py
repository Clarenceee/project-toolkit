import unittest

import numpy as np
import pandas as pd

from reusable_helpers.ml_core.evaluation import (
    calibration_report,
    classification_metrics,
    select_threshold,
    slice_metrics,
    threshold_table,
)
from reusable_helpers.ml_core.evaluation.calibration import ScoreCalibrator
from reusable_helpers.ml_core.evaluation.statistical import group_bootstrap
from reusable_helpers.ml_core.monitoring import alert_load, performance_by_period


class ThresholdTests(unittest.TestCase):
    def test_ties_budget_and_ineligible_positives(self):
        y = [1, 0, 1, 1]
        s = [0.8, 0.8, 0.7, 0.85]
        mask = [True, True, True, False]
        table = threshold_table(y, s, eligible=mask)
        self.assertEqual(table.alerts.tolist(), [2, 3])
        self.assertIsNone(select_threshold(y, s, eligible=mask, min_recall=0.8))
        self.assertIsNone(select_threshold(y, s, eligible=mask, min_recall=0.5, max_alerts=2))
        self.assertEqual(select_threshold(y, s, eligible=mask, min_recall=0.5, max_alerts=3), 0.7)
        self.assertEqual(classification_metrics(y, s, eligible=mask, threshold=0.7)["fn"], 1)
        self.assertIsNone(select_threshold(y, s, eligible=[False] * 4, min_recall=0.5))

    def test_cost_sensitivity(self):
        y = [1, 0, 1]
        s = [0.9, 0.6, 0.2]
        self.assertEqual(select_threshold(y, s, min_recall=0.5), 0.9)
        self.assertEqual(select_threshold(y, s, min_recall=0.5, miss_cost=5), 0.2)

    def test_cutoffs_match_brute_force(self):
        rng = np.random.default_rng(4)
        for _ in range(30):
            y = rng.integers(2, size=24)
            scores = rng.random(24).round(1)
            mask = rng.random(24) > 0.25
            possible = []
            for t in set(scores[mask]):
                flags = (scores >= t) & mask
                tp = y[flags].sum()
                if tp >= 0.5 * y.sum() and flags.sum() <= 14:
                    possible.append((flags.sum() - tp, -tp, t))
            expected = min(possible)[2] if possible else None
            self.assertEqual(
                select_threshold(y, scores, min_recall=0.5, max_alerts=14, eligible=mask), expected
            )

    def test_reject_invalid_inputs(self):
        for bad in ([0.3, np.nan], [0.4], [-1, 0.5]):
            with self.assertRaises(ValueError):
                classification_metrics([1, 0], bad)
        with self.assertRaises(ValueError):
            classification_metrics(pd.Series([1, 0]), pd.Series([0, 1], index=[1, 0]))
        with self.assertRaises(ValueError):
            select_threshold([1], [0.5], eligible=[1], min_recall=0.5)


class ReliabilityTests(unittest.TestCase):
    def test_single_class_is_undefined(self):
        rows = slice_metrics([0, 1, 1], [0.6, 0.7, 0.2], ["a", "b", "b"]).set_index("group")
        self.assertEqual(rows.loc["a", "fp"], 1)
        self.assertTrue(pd.isna(rows.loc["a", "recall"]))
        self.assertEqual(rows.loc["b", "recall"], 0.5)
        self.assertIsNone(select_threshold([0, 0], [0.8, 0.1], min_recall=0.5))

    def test_calibration(self):
        for method in ("sigmoid", "isotonic"):
            model = ScoreCalibrator(method).fit([0, 0, 1, 1], [0.1, 0.3, 0.4, 0.9])
            low, high = model.transform([0, 1])
            self.assertTrue(0 <= low < high <= 1)
        metrics, table = calibration_report([0, 1], [0, 1], bins=4)
        self.assertEqual(metrics["brier"], 0)
        self.assertEqual(table.index.tolist(), [0, 3])

    def test_undefined_bootstrap_replicates(self):
        frame = pd.DataFrame({"id": [0, 0, 1, 1], "y": [0, 0, 0, 1]})
        result = group_bootstrap(
            frame, "id", lambda x: float(x.y.mean()) if x.y.any() else None, draws=40
        )
        self.assertLess(result["valid_draws"], 40)
        self.assertIsNone(result["interval"])

    def test_monitoring_retains_empty_calendar_days(self):
        t = pd.Series(pd.to_datetime(["2021-02-01", "2021-02-03", "2021-02-03"]))
        alerts = alert_load(t, pd.Series([True] * 3), daily_capacity=1)
        self.assertEqual(alerts.alerts.tolist(), [1, 0, 2])
        self.assertEqual(alerts.excess.sum(), 1)
        rows = performance_by_period(
            t, pd.Series([0, 1, 0]), pd.Series([0.4, 0.9, 0.7]), threshold=0.5, period="D"
        )
        self.assertEqual(rows.fp.tolist(), [0, 1])


class CohortTests(unittest.TestCase):
    def test_entity_support_and_errors(self):
        from reusable_helpers.ml_core.evaluation import entity_report, errors

        y = pd.Series([1, 1, 0, 0])
        p = pd.Series([0.8, 0.95, 0.3, 0.6])
        allowed = pd.Series([False, True, True, True])
        rows = entity_report(
            pd.Series(["a", "a", "b", "c"]), y, p, seen=["a"], threshold=0.5, eligible=allowed
        ).set_index("cohort")
        self.assertEqual(rows.loc["known", "positive_entities"], 1)
        self.assertEqual(rows.loc["known", "largest_positive_share"], 1)
        self.assertEqual(rows.loc["new", "entities"], 2)
        self.assertTrue(pd.isna(rows.loc["new", "recall"]))
        mistakes = errors(y, p, threshold=0.5, eligible=allowed)
        self.assertEqual(mistakes.index.tolist(), [0, 3])
        self.assertEqual(mistakes.suppressed.tolist(), [True, False])

    def test_monitor_alerts_keep_unknown_status(self):
        from reusable_helpers.ml_core.monitoring import check_limits

        report = check_limits(
            {"recall": None, "alerts": 12, "precision": 0.5},
            minimum={"recall": 0.5, "precision": 0.5},
            maximum={"alerts": 10},
        )
        self.assertEqual(report.status.tolist(), ["breach", "ok", "unavailable"])
