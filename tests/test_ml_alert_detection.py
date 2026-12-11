from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.ml_alert_detection import (
    DISTRICT,
    AlertModelError,
    education_input,
    healthcare_input,
    run_alert_model,
)

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"


class MLAlertDetectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.education = pd.read_csv(PROCESSED / "education_cleaned.csv", low_memory=False)
        cls.healthcare = pd.read_csv(PROCESSED / "healthcare_cleaned.csv", low_memory=False)

    def test_period_specific_pipelines_train_independently(self):
        for profile, builder, category, period in [
            (self.education, education_input, "Education", "UDISE+ 2019–20"),
            (self.healthcare, healthcare_input, "Healthcare", "Health Dynamics 2024–25 draft"),
        ]:
            model_input, _ = builder(profile)
            results, summary = run_alert_model(model_input, category=category, period=period)
            self.assertGreaterEqual(summary["districts_analysed"], 10)
            self.assertEqual(summary["districts_analysed"], summary["alerts"] + summary["no_alert"])
            self.assertTrue(results[DISTRICT].notna().all())
            self.assertTrue(np.isfinite(results["anomaly_score"]).all())
            self.assertTrue(results["alert"].isin(["Alert", "No Alert"]).all())
            self.assertEqual(category, results["category"].iloc[0])

    def test_duplicate_district_rows_are_rejected(self):
        data = pd.DataFrame({DISTRICT: ["A"] * 10, "x": range(10), "y": range(10)})
        with self.assertRaises(AlertModelError):
            run_alert_model(data, category="Education", period="test")


if __name__ == "__main__":
    unittest.main()
