"""Regression checks for observed gait events and the constructed replay."""

from copy import deepcopy
import unittest

from interface import gait_risk
from run_constructed_case import build_case


class EventMatchingTests(unittest.TestCase):
    def setUp(self):
        self.config = build_case(
            [dict(time_s=i, mode="walk", segment_index=0) for i in range(3)]
        )

    def observed(self, onset_s):
        config = deepcopy(self.config)
        for event in config["events"]:
            if event["event_type"] == "assist_onset":
                event.update(source_type="execution_feedback", source_id="fixture")
            if event["event_id"] == "onset-0":
                event["time_s"] = onset_s
        return config

    def test_feedback_requires_explicit_source(self):
        for source_type, source_id in ((None, "fixture"), ("command", "fixture"),
                                       ("execution_feedback", " ")):
            config = self.observed(.35)
            onset = next(e for e in config["events"] if e["event_id"] == "onset-0")
            onset.update(source_type=source_type, source_id=source_id)
            with self.assertRaisesRegex(ValueError, "execution_feedback"):
                gait_risk({}, config, observed=True)

    def test_explicit_onset_outside_window_keeps_linear_delay(self):
        row = gait_risk({}, self.observed(.95), observed=True)["cycles"][0]
        self.assertEqual(row["status"], "out_of_window")
        self.assertEqual(row["window_status"], "after_window")
        self.assertTrue(row["phase_wrapped"])
        self.assertAlmostEqual(row["phase_error_pp"], -45)
        self.assertAlmostEqual(row["delay_s"], .55)

    def test_window_endpoint_is_inclusive(self):
        row = gait_risk({}, self.observed(.75), observed=True)["cycles"][0]
        self.assertEqual(row["status"], "matched")
        self.assertEqual(row["window_status"], "within_window")

    def test_cross_cycle_stays_separate(self):
        row = gait_risk({}, self.observed(1.1), observed=True)["cycles"][0]
        self.assertEqual(row["status"], "cross_cycle")
        self.assertEqual(row["window_status"], "after_window")
        self.assertIsNone(row["phase_error_pp"])

    def test_constructed_offsets_unchanged(self):
        result = gait_risk({}, self.config)
        self.assertEqual(result["status_counts"], {"matched": 2})
        for row, expected in zip(result["cycles"], (-5, 5), strict=True):
            self.assertAlmostEqual(row["phase_error_pp"], expected)
            self.assertNotIn("window_status", row)


if __name__ == "__main__":
    unittest.main()
