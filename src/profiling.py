"""
profiling.py — M1: Raw Data Acquisition, Verification & Profiling
Project 13: Arab World Cities Dataset
Owner: Role 1 (Files & Profiling)

Functions:
  - download_geonames_if_missing: Downloads cities15000.zip from geonames.org if not present.
  - verify_manifest: Verifies that all raw files exist and match their SHA-256 in MANIFEST.csv.
  - profile_geonames: Quick summary profiling of the raw GeoNames dataset.
"""

import argparse
import csv
import hashlib
import logging
import sys
import zipfile
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd
import requests

# ── Paths ──────────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
GEONAMES_ZIP = RAW_DIR / "cities15000.zip"
MANIFEST_CSV = RAW_DIR / "MANIFEST.csv"

GEONAMES_URL = "https://download.geonames.org/export/dump/cities15000.zip"
EXPECTED_SHA256 = "df53bb7aade75a0fa2160a98405e5e1d014fe4c6f4b0db1d6078b9fd7b50486b"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s UTC %(levelname)s %(message)s",
    datefmt="%Y-%m-%dT%H:%M:%S",
)
log = logging.getLogger("profiling")


def compute_sha256(path: Path) -> str:
    """Compute SHA-256 of a file in 64 KB chunks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def download_geonames_if_missing(
    target_path: Path = GEONAMES_ZIP,
    url: str = GEONAMES_URL,
    expected_hash: str = EXPECTED_SHA256,
    force: bool = False,
) -> Path:
    """
    Ensure the GeoNames raw ZIP archive is available.
    Reuses existing file if present and hash matches; otherwise downloads it.
    """
    if target_path.exists() and not force:
        actual_hash = compute_sha256(target_path)
        if actual_hash == expected_hash:
            log.info("GeoNames ZIP already present and verified: %s", target_path)
            return target_path
        log.warning("GeoNames ZIP hash mismatch (%s != %s). Re-downloading...", actual_hash, expected_hash)

    log.info("Downloading GeoNames ZIP from %s …", url)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=target_path.parent, suffix=".zip", delete=False) as temp:
        staged = Path(temp.name)

    try:
        with requests.get(url, stream=True, timeout=60) as resp:
            resp.raise_for_status()
            with open(staged, "wb") as f:
                for chunk in resp.iter_content(chunk_size=65536):
                    if chunk:
                        f.write(chunk)

        # Validate downloaded file
        downloaded_hash = compute_sha256(staged)
        if expected_hash and downloaded_hash != expected_hash:
            raise ValueError(
                f"Downloaded file SHA-256 ({downloaded_hash}) does not match expected ({expected_hash})"
            )

        # Verify it's a valid ZIP file
        with zipfile.ZipFile(staged) as zf:
            if "cities15000.txt" not in zf.namelist():
                raise ValueError("Downloaded ZIP does not contain 'cities15000.txt'")

        staged.replace(target_path)
        log.info("GeoNames ZIP downloaded and published: %s (SHA-256: %s)", target_path, downloaded_hash)
    finally:
        staged.unlink(missing_ok=True)

    return target_path


def verify_manifest(manifest_path: Path = MANIFEST_CSV) -> tuple[int, int, list[str]]:
    """
    Verify all files listed in MANIFEST.csv against their actual SHA-256 on disk.
    Returns: (total_checked, mismatches_count, error_messages)
    """
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")

    total = 0
    mismatches = 0
    errors = []

    with open(manifest_path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            total += 1
            rel_file = row["file"].strip()
            expected = row["sha256"].strip()
            fpath = manifest_path.parent / rel_file

            if not fpath.exists():
                mismatches += 1
                errors.append(f"Missing file: {rel_file}")
                continue

            actual = compute_sha256(fpath)
            if actual != expected:
                mismatches += 1
                errors.append(f"Hash mismatch for {rel_file}: expected {expected}, got {actual}")

    return total, mismatches, errors


def profile_geonames(zip_path: Path = GEONAMES_ZIP) -> dict:
    """Generate high-level profiling metrics for GeoNames dataset."""
    if not zip_path.exists():
        raise FileNotFoundError(f"GeoNames ZIP not found: {zip_path}")

    with zipfile.ZipFile(zip_path) as zf:
        with zf.open("cities15000.txt") as f:
            df = pd.read_csv(f, sep="\t", header=None, dtype=str, low_memory=False)

    arab_iso = set("DZ BH KM DJ EG IQ JO KW LB LY MR MA OM PS QA SA SO SD SY TN AE YE".split())
    arab_count = int(df[8].isin(arab_iso).sum()) if 8 in df.columns else 0

    stats = {
        "total_records": len(df),
        "total_columns": len(df.columns),
        "arab_records": arab_count,
        "arab_share_pct": round((arab_count / len(df)) * 100, 2),
    }
    log.info("GeoNames profile: %s", stats)
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Download cities15000.zip if missing or corrupted.")
    parser.add_argument("--verify", action="store_true", help="Verify all SHA-256 hashes in MANIFEST.csv.")
    parser.add_argument("--profile", action="store_true", help="Run GeoNames profiling summary.")
    args = parser.parse_args()

    if not (args.download or args.verify or args.profile):
        # Default behavior: run verification and profiling
        args.verify = True
        args.profile = True

    if args.download:
        download_geonames_if_missing()

    if args.verify:
        log.info("Verifying MANIFEST.csv hashes …")
        total, mismatches, errors = verify_manifest()
        if mismatches == 0:
            log.info("Manifest verification SUCCESS: All %d files match exactly.", total)
        else:
            log.error("Manifest verification FAILED: %d / %d mismatches found:\n%s",
                      mismatches, total, "\n".join(errors))
            sys.exit(1)

    if args.profile:
        log.info("Profiling GeoNames cities15000.zip …")
        stats = profile_geonames()
        print(f"Total rows: {stats['total_records']:,}")
        print(f"Arab League cities: {stats['arab_records']:,} ({stats['arab_share_pct']}%)")


if __name__ == "__main__":
    main()
