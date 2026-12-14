"""
pipeline.py — Master End-to-End Orchestrator
Project 13: Arab World Cities Dataset
Owner: Member 6 (Validation & Publishing)

Executes all 9 stages of the data engineering pipeline from raw ingestion
to final dataset publication, completely reproducible offline:
  Stage 1: Verification & Profiling    (M1: src/profiling.py)
  Stage 2: Wikipedia Extraction        (M3: src/wikipedia_scraping.py)
  Stage 3: Arabic Normalization        (M3: src/arabic_aliases.py)
  Stage 4: Data Cleaning & Matching    (M4: src/clean.py)
  Stage 5: Weather API & Integration   (M2: src/api_weather.py & src/integrate.py)
  Stage 6: Dates & Timezones           (M5: src/dates.py)
  Stage 7: Reshaping & Aggregation     (M5: src/transform.py)
  Stage 8: Visualizations              (M5: src/figures.py)
  Stage 9: Quality Validation & Pub.   (M6: src/validate.py)

Usage:
  python pipeline.py                     # Run complete pipeline offline (default)
  python pipeline.py --download          # Allow downloading raw assets if missing
  python pipeline.py --verify-only       # Run manifest & validation checks only
  python pipeline.py --stage 4           # Run a specific stage (1-9 or name)
  python pipeline.py --help              # Show help
"""

import argparse
import logging
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

# Ensure project root and src/ are in sys.path
ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

LOG_DIR = ROOT / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / "pipeline.log"

log = logging.getLogger("pipeline")


def setup_logging(verbose: bool = False) -> None:
    """Setup root logger handlers and formatting."""
    log_level = logging.DEBUG if verbose else logging.INFO
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=log_level,
            format="%(asctime)s UTC %(levelname)s %(name)s: %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
            handlers=[
                logging.FileHandler(LOG_FILE, encoding="utf-8"),
                logging.StreamHandler(sys.stdout),
            ],
        )
        logging.Formatter.converter = time.gmtime


@dataclass
class Stage:
    number: int
    name: str
    description: str
    role: str
    entry_point: Callable[[], bool]
    outputs: list[str]


def stage_1_profiling(download: bool = False) -> bool:
    """Stage 1: Verification & Profiling (Role 1)."""
    import profiling
    if download:
        profiling.download_geonames_if_missing()
    total, mismatches, errors = profiling.verify_manifest()
    if mismatches > 0:
        log.error("Stage 1 Manifest Verification FAILED: %d mismatches:\n%s",
                  mismatches, "\n".join(errors))
        return False
    profiling.profile_geonames()
    return True


def stage_2_wikipedia() -> bool:
    """Stage 2: Wikipedia City Table Extraction (Role 3)."""
    import wikipedia_scraping
    raw_html = wikipedia_scraping.RAW_HTML
    if not raw_html.exists():
        log.error("Stage 2 missing raw Wikipedia HTML at %s", raw_html)
        return False
    cities = wikipedia_scraping.extract_cities(raw_html)
    out_csv = ROOT / "data" / "interim" / "wikipedia_cities.csv"
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    cities.to_csv(out_csv, index=False, encoding="utf-8", lineterminator="\n")
    log.info("Stage 2: Extracted %d cities to %s", len(cities), out_csv)
    return len(cities) == 46


def stage_3_aliases() -> bool:
    """Stage 3: Arabic Alternate Names Normalization (Role 3)."""
    import arabic_aliases
    aliases = arabic_aliases.extract_aliases()
    out_csv = arabic_aliases.OUTPUT
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    aliases.to_csv(out_csv, index=False, encoding="utf-8", lineterminator="\n")
    log.info("Stage 3: Extracted %d Arabic aliases for %d cities to %s",
             len(aliases), aliases["geonameid"].nunique(), out_csv)
    return len(aliases) > 0


def stage_4_clean() -> bool:
    """Stage 4: Data Cleaning & Fuzzy Matching (Role 4)."""
    import clean
    result = clean.main()
    recon = result.get("recon", [])
    all_ok = all(r.get("raw") == r.get("clean") + r.get("rejected") for r in recon)
    if not all_ok:
        log.error("Stage 4: Row count reconciliation failed in clean.py!")
        return False
    return True


def stage_5_weather_and_integration(allow_download: bool = False) -> bool:
    """Stage 5: Weather Ingestion & 3-Way Integration (Role 2)."""
    import api_weather
    import integrate
    api_weather.main(allow_download=allow_download)
    integrated_df = integrate.main()
    if integrated_df is None or len(integrated_df) != 46:
        log.error("Stage 5: Integration failed or row count != 46")
        return False
    return True


def stage_6_dates() -> bool:
    """Stage 6: Dates, Timezones, and DST Windows (Role 5)."""
    import dates
    dates.main()
    out = ROOT / "data" / "interim" / "weather_dates.csv"
    return out.exists() and out.stat().st_size > 0


def stage_7_transform() -> bool:
    """Stage 7: Reshaping & Monthly Climate Aggregation (Role 5)."""
    import transform
    transform.main()
    out = ROOT / "data" / "final" / "monthly_climate.csv"
    return out.exists() and out.stat().st_size > 0


def stage_8_figures() -> bool:
    """Stage 8: Visualizations & Analysis Charts (Role 5)."""
    import figures
    figures.main()
    notes = ROOT / "reports" / "visualization_notes.md"
    return notes.exists() and notes.stat().st_size > 0


def stage_9_validate() -> bool:
    """Stage 9: Quality Validation & Publishing (Role 6)."""
    import validate
    result = validate.main()
    if isinstance(result, dict):
        passed = result.get("passed", 0)
        total = result.get("total", 0)
        return passed == total and total > 0
    return bool(result)


def build_stages(allow_download: bool = False) -> list[Stage]:
    return [
        Stage(
            number=1,
            name="verification_profiling",
            description="Verify SHA-256 manifest & profile raw GeoNames",
            role="Role 1 (Files & Profiling)",
            entry_point=lambda: stage_1_profiling(allow_download),
            outputs=["data/raw/MANIFEST.csv"],
        ),
        Stage(
            number=2,
            name="wikipedia_extraction",
            description="Extract Arab cities table from Wikipedia snapshot",
            role="Role 3 (Scraping)",
            entry_point=stage_2_wikipedia,
            outputs=["data/interim/wikipedia_cities.csv"],
        ),
        Stage(
            number=3,
            name="arabic_normalization",
            description="Extract & normalize Arabic aliases from GeoNames",
            role="Role 3 (Text Processing)",
            entry_point=stage_3_aliases,
            outputs=["data/interim/geonames_arabic_aliases.csv"],
        ),
        Stage(
            number=4,
            name="cleaning_matching",
            description="Clean 3 sources, fuzzy match cities, track rejects",
            role="Role 4 (Cleaning)",
            entry_point=stage_4_clean,
            outputs=[
                "data/interim/geonames_clean.csv",
                "data/interim/wikipedia_clean.csv",
                "data/interim/weather_clean.csv",
                "data/interim/city_matches.csv",
                "reports/cleaning_summary.md",
            ],
        ),
        Stage(
            number=5,
            name="weather_integration",
            description="Parse weather cache & integrate GeoNames + Wikipedia + Weather",
            role="Role 2 (API & Integration)",
            entry_point=lambda: stage_5_weather_and_integration(allow_download),
            outputs=[
                "data/interim/weather_processed.csv",
                "data/interim/integrated_cities.csv",
                "reports/integration_report.md",
            ],
        ),
        Stage(
            number=6,
            name="dates_timezones",
            description="Localize to IANA timezones, compute UTC intervals & DST",
            role="Role 5 (Dates)",
            entry_point=stage_6_dates,
            outputs=[
                "data/interim/weather_dates.csv",
                "data/interim/dst_summary.csv",
                "reports/dst_report.md",
            ],
        ),
        Stage(
            number=7,
            name="reshaping_aggregation",
            description="Aggregate to monthly climate (552 rows) & yearly table",
            role="Role 5 (Transform)",
            entry_point=stage_7_transform,
            outputs=[
                "data/final/monthly_climate.csv",
                "data/final/city_month_temperature.csv",
                "data/interim/city_climate_year.csv",
            ],
        ),
        Stage(
            number=8,
            name="visualizations",
            description="Generate 6 analytical charts & visualization notes",
            role="Role 5 (Figures)",
            entry_point=stage_8_figures,
            outputs=[
                "reports/figures/fig1_monthly_temperature_6_cities.png",
                "reports/figures/fig2_population_top20.png",
                "reports/figures/fig3_elevation_vs_temperature.png",
                "reports/figures/fig4_missing_before_after.png",
                "reports/figures/fig5_dem_before_after.png",
                "reports/figures/fig6_main_merge_match.png",
                "reports/visualization_notes.md",
            ],
        ),
        Stage(
            number=9,
            name="validation_publishing",
            description="Execute 18 quality checks & publish canonical final dataset",
            role="Role 6 (Validation & Publishing)",
            entry_point=stage_9_validate,
            outputs=[
                "data/final/arab_world_cities.csv",
                "data/final/data_dictionary.csv",
                "data_dictionary.csv",
                "reports/validation_report.md",
            ],
        ),
    ]


def run_pipeline(
    stages_to_run: list[Stage],
    verify_only: bool = False,
    verbose: bool = False,
) -> bool:
    """Execute selected pipeline stages with benchmark timing and summary reporting."""
    setup_logging(verbose=verbose)
    log.info("=" * 78)
    log.info("ARAB WORLD CITIES DATASET — MASTER PIPELINE ORCHESTRATOR")
    log.info("Execution mode: %s", "VERIFY-ONLY" if verify_only else "FULL PIPELINE")
    log.info("Stages to run : %d", len(stages_to_run))
    log.info("=" * 78)

    results = []
    total_start = time.perf_counter()
    overall_success = True

    for stage in stages_to_run:
        log.info("-" * 78)
        log.info("STAGE %d: %s [%s]", stage.number, stage.description, stage.role)
        log.info("-" * 78)
        t0 = time.perf_counter()
        status = "FAILED"
        try:
            ok = stage.entry_point()
            duration = time.perf_counter() - t0
            if ok:
                status = "SUCCESS"
                log.info("✓ Stage %d completed successfully in %.2f s", stage.number, duration)
            else:
                status = "FAILED"
                overall_success = False
                log.error("✗ Stage %d returned failure status after %.2f s", stage.number, duration)
        except Exception as exc:
            duration = time.perf_counter() - t0
            status = "ERROR"
            overall_success = False
            log.exception("✗ Stage %d raised an unhandled exception: %s", stage.number, exc)

        results.append({
            "stage": stage.number,
            "name": stage.name,
            "role": stage.role,
            "status": status,
            "duration": duration,
            "primary_output": stage.outputs[0] if stage.outputs else "—",
        })

        if not overall_success and not verify_only:
            log.error("Pipeline stopped due to failure at Stage %d (%s).", stage.number, stage.name)
            break

    total_duration = time.perf_counter() - total_start

    # Print summary table
    print("\n" + "=" * 80)
    print("                    PIPELINE EXECUTION SUMMARY REPORT")
    print("=" * 80)
    print(f"{'#':<3} {'Stage Name':<25} {'Role':<24} {'Status':<9} {'Time (s)':<9} {'Output'}")
    print("-" * 80)
    for r in results:
        status_symbol = "✓" if r["status"] == "SUCCESS" else "✗"
        print(f"{r['stage']:<3} {r['name']:<25} {r['role'][:23]:<24} {status_symbol + ' ' + r['status']:<9} {r['duration']:<9.2f} {r['primary_output']}")
    print("-" * 80)
    summary_verdict = "PIPELINE COMPLETED SUCCESSFULLY" if overall_success else "PIPELINE FAILED"
    print(f"Total Stages Executed: {len(results)} | Elapsed Time: {total_duration:.2f} s | Status: {summary_verdict}")
    print("=" * 80 + "\n")

    return overall_success


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Master offline orchestrator for Arab World Cities data pipeline.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--download",
        action="store_true",
        help="Allow downloading remote files if missing (default: False, runs fully offline).",
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        default=False,
        help="Force offline execution even if --download is also passed.",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Run Stage 1 (Manifest Verification) and Stage 9 (Data Quality Assertions) only.",
    )
    parser.add_argument(
        "--stage",
        type=str,
        default=None,
        help="Run a specific stage by number (1-9) or name (e.g. clean, integrate, validate).",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose DEBUG logging.",
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    allow_download = args.download and not args.skip_download
    all_stages = build_stages(allow_download=allow_download)

    if args.verify_only:
        selected = [s for s in all_stages if s.number in (1, 9)]
    elif args.stage is not None:
        target = args.stage.strip().lower()
        if target.isdigit():
            num = int(target)
            selected = [s for s in all_stages if s.number == num]
        else:
            selected = [s for s in all_stages if target in s.name.lower()]
        if not selected:
            print(f"Error: No stage found matching '{args.stage}'. Available stages: 1-9")
            sys.exit(1)
    else:
        selected = all_stages

    success = run_pipeline(selected, verify_only=args.verify_only)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
