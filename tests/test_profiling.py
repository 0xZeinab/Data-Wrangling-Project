"""Raw files and manifest (Salma)."""
import pandas as pd

import profiling
from common import read_geonames


def test_every_raw_file_matches_the_manifest():
    assert profiling.verify_manifest() == []


def test_changed_missing_and_unlisted_files_are_reported(tmp_path):
    manifest = tmp_path / "MANIFEST.csv"
    pd.DataFrame(columns=["file", "source_url", "retrieved_at_utc", "sha256", "rows", "notes"]
                 ).to_csv(manifest, index=False)
    for name in ("a.txt", "b.txt"):
        (tmp_path / name).write_text("original")
        profiling.record_download(tmp_path / name, "url", 1, "", manifest)
    assert profiling.verify_manifest(manifest) == []

    (tmp_path / "a.txt").write_text("changed")
    (tmp_path / "b.txt").unlink()
    (tmp_path / "c.txt").write_text("new")
    assert profiling.verify_manifest(manifest) == [
        "missing file: b.txt", "file not in the manifest: c.txt", "hash mismatch: a.txt"]


def test_namibia_code_is_not_read_as_missing():
    codes = read_geonames()["country_code"]
    assert codes.isna().sum() == 0
    assert (codes == "NA").sum() == 19
