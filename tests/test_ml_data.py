import unittest

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix

from reusable_helpers.ml_core.data import (
    check_availability,
    chronological_split,
    grouped_split,
    profile,
    validate_dataset,
    walk_forward,
)
from reusable_helpers.ml_core.data.sampling import hard_negatives
from reusable_helpers.ml_core.features import CorrelationFilter, history_features, numeric_pipeline


class DatasetTests(unittest.TestCase):
    def setUp(self):
        self.df = pd.DataFrame(
            {
                "event": pd.date_range("2021-01-01", periods=12),
                "key": np.arange(12) % 4,
                "x": range(12),
            }
        )

    def test_checks_and_profile(self):
        validate_dataset(self.df, required=["event"], key=["event", "key"], numeric=["x"])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_dataset(self.df, key=["key"])
        with self.assertRaisesRegex(ValueError, "finite"):
            validate_dataset(self.df.assign(x=np.inf), numeric=["x"])
        self.assertEqual(profile(self.df).loc["key", "distinct"], 4)

    def test_availability(self):
        frame = self.df.assign(known=self.df.event)
        check_availability(frame, decision_time="event", available_at=["known"])
        frame.loc[1, "known"] += pd.Timedelta(1, unit="s")
        with self.assertRaisesRegex(ValueError, "unavailable"):
            check_availability(frame, decision_time="event", available_at=["known"])

    def test_chronology_preserves_ties(self):
        frame = self.df.copy()
        frame.loc[6, "event"] = frame.event[5]
        a, b, c = chronological_split(frame.iloc[::-1], "event", train=0.5, validation=0.25)
        self.assertEqual(len(a), 7)
        self.assertLess(a.event.max(), b.event.min())
        self.assertLess(b.event.max(), c.event.min())
        self.assertEqual(list(pd.concat([a, b, c]).x.sort_values()), list(range(12)))
        with self.assertRaises(ValueError):
            chronological_split(frame.assign(event=frame.event[0]), "event")

    def test_expanding_windows_filter_late_labels_and_gap(self):
        frame = self.df.assign(known=self.df.event)
        frame.loc[0, "known"] = frame.event[4]
        pairs = list(walk_forward(frame, "event", windows=2, label_time="known", gap="1D"))
        self.assertEqual(pairs[0][0].tolist(), [1, 2])
        self.assertEqual(pairs[1][0].tolist(), list(range(7)))
        self.assertFalse(set(pairs[0][1]) & set(pairs[1][1]))

    def test_grouped_holdout_and_sampling(self):
        a, b = grouped_split(self.df, "key")
        self.assertFalse(set(a.key) & set(b.key))
        selected = hard_negatives(
            pd.Series([1, 0, 0, 1, 0]), pd.Series([0, 0.5, 0.2, 0.1, 0.5]), fraction=0.5
        )
        self.assertEqual(selected.tolist(), [0, 1, 3])


class FeatureTests(unittest.TestCase):
    def test_history_excludes_peers_and_future_rows(self):
        frame = pd.DataFrame(
            {
                "g": [1, 1, 1, 2, 1],
                "t": ["2025-01-02", "2025-01-01", "2025-01-02", "2025-01-01", "2025-01-03"],
                "v": [6, 2, 8, 5, 15],
            },
            index=[3, 3, 1, 4, 7],
        )

        def history(data):
            return history_features(data, groups=["g"], time="t", value="v", windows=["1D"])

        result = history(frame)
        self.assertEqual(result.prior_count.tolist(), [1, 0, 1, 0, 3])
        self.assertEqual(result.v_count_1D.tolist(), [1, 0, 1, 0, 2])
        self.assertEqual(result.v_mean_1D.iloc[-1], 7)
        self.assertEqual(result.since_last_seconds.iloc[2], 86400)
        self.assertTrue(np.isnan(result.v_zscore.iloc[2]))
        pd.testing.assert_frame_equal(history(frame.iloc[:4]), result.iloc[:4])

    def test_selection_preserves_training_choices(self):
        x = pd.DataFrame({"one": [1, 2, 3, 4], "two": [-1, -2, -3, -4], "constant": [0] * 4})
        transform = CorrelationFilter().fit(x)
        self.assertEqual(transform.transform(x.assign(two=7)).columns.tolist(), ["one"])
        with self.assertRaises(ValueError):
            transform.transform(x[["two", "one", "constant"]])

    def test_pca_replay_and_sparse_svd(self):
        x = pd.DataFrame({"a": [1.0, 2.0, np.nan, 4.0], "b": [3.0, 6.0, 9.0, 12.0]})
        pipeline = numeric_pipeline(reduction="pca", components=0.90)
        pipeline.fit(x)
        means = pipeline.named_steps["scale"].mean_.copy()
        self.assertEqual(pipeline.transform(x * 100).shape, (4, 1))
        np.testing.assert_array_equal(pipeline.named_steps["scale"].mean_, means)
        self.assertEqual(
            numeric_pipeline(reduction="svd", components=1).fit_transform(csr_matrix(x)).shape,
            (4, 1),
        )
        with self.assertRaises(ValueError):
            numeric_pipeline(reduction="svd", components=0.7)

    def test_calendar_periods_cannot_be_fixed_history_windows(self):
        frame = pd.DataFrame({"a": [1], "b": [2], "t": ["2021-01-01"]})
        for windows in [["1D", "24h"], ["1ME"], ["0s"]]:
            with self.assertRaises(ValueError):
                history_features(frame, groups=["a"], time="t", value="b", windows=windows)
