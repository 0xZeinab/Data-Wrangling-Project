import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

from src.profiling import (
    compute_sha256,
    verify_manifest,
    profile_geonames,
    download_geonames_if_missing,
    GEONAMES_ZIP,
    MANIFEST_CSV,
)


class ProfilingTests(unittest.TestCase):
    def test_verify_manifest_success(self):
        total, mismatches, errors = verify_manifest(MANIFEST_CSV)
        self.assertEqual(total, 49)
        self.assertEqual(mismatches, 0)
        self.assertEqual(len(errors), 0)

    def test_profile_geonames_counts(self):
        stats = profile_geonames(GEONAMES_ZIP)
        self.assertEqual(stats["total_records"], 34248)
        self.assertEqual(stats["total_columns"], 19)
        self.assertEqual(stats["arab_records"], 1618)
        self.assertAlmostEqual(stats["arab_share_pct"], 4.72, delta=0.01)

    @patch("requests.get")
    def test_download_reuses_existing_cache(self, mock_get):
        # File exists and hash is valid, so requests.get must never be called
        path = download_geonames_if_missing(GEONAMES_ZIP, force=False)
        self.assertEqual(path, GEONAMES_ZIP)
        mock_get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
