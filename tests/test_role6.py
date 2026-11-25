"""
test_role6.py — Unit Tests for Member 6 (Validation & Publishing)
Project 13: Arab World Cities Dataset
"""

import csv
import unittest
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


class TestRole6Deliverables(unittest.TestCase):
    def setUp(self):
        self.final_csv = ROOT / "data" / "final" / "arab_world_cities.csv"
        self.dict_csv = ROOT / "data_dictionary.csv"
        self.dict_final_csv = ROOT / "data" / "final" / "data_dictionary.csv"
        self.report_md = ROOT / "reports" / "validation_report.md"
        self.schedule_md = ROOT / "schedule.md"
        self.pipeline_py = ROOT / "pipeline.py"

    def test_final_dataset_exists_and_shape(self):
        """Final published dataset must exist with exactly 46 rows and 26 columns."""
        self.assertTrue(self.final_csv.exists(), f"Missing {self.final_csv}")
        df = pd.read_csv(self.final_csv)
        self.assertEqual(len(df), 46, f"Expected 46 rows, got {len(df)}")
        self.assertEqual(len(df.columns), 26, f"Expected 26 columns, got {len(df.columns)}")

    def test_data_dictionary_completeness(self):
        """Data dictionary must exist and document every column in final dataset."""
        self.assertTrue(self.dict_csv.exists(), f"Missing {self.dict_csv}")
        df_final = pd.read_csv(self.final_csv)
        df_dict = pd.read_csv(self.dict_csv)

        dict_cols = set(df_dict["column_name"].tolist())
        final_cols = set(df_final.columns.tolist())

        self.assertEqual(final_cols, dict_cols, "Columns in final dataset and data dictionary must match exactly")
        # Ensure all descriptions and data types are populated
        self.assertFalse(df_dict["data_type"].isna().any(), "data_type must not contain nulls")
        self.assertFalse(df_dict["description"].isna().any(), "description must not contain nulls")

    def test_validation_report_all_checks_passed(self):
        """Validation report must report all checks passing."""
        self.assertTrue(self.report_md.exists(), f"Missing {self.report_md}")
        content = self.report_md.read_text(encoding="utf-8")
        self.assertIn("ALL CHECKS PASSED", content)
        self.assertIn("| **Passed Checks** | 18 |", content)
        self.assertIn("| **Failed Checks** | 0 |", content)
        self.assertNotIn("❌ FAIL", content)

    def test_schedule_md_exists(self):
        """Schedule documentation must exist and cover cron and task scheduler."""
        self.assertTrue(self.schedule_md.exists(), f"Missing {self.schedule_md}")
        content = self.schedule_md.read_text(encoding="utf-8")
        self.assertIn("crontab", content.lower())
        self.assertIn("task scheduler", content.lower())

    def test_pipeline_stages_structure(self):
        """Pipeline stages must build cleanly and contain all 9 stages."""
        import pipeline
        stages = pipeline.build_stages(allow_download=False)
        self.assertEqual(len(stages), 9, f"Expected 9 stages, found {len(stages)}")
        stage_nums = [s.number for s in stages]
        self.assertEqual(stage_nums, list(range(1, 10)))


if __name__ == "__main__":
    unittest.main()
