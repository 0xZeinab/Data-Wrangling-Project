"""pipeline.py — run the whole project with one command.

    python src/pipeline.py                      all stages, offline, from data/raw
    python src/pipeline.py --stage cleaning     one stage again, from saved data
    python src/pipeline.py --download           fetch raw files that are missing, then run
    python src/pipeline.py --sample 10          download 10 records per source to data/sample

Downloads send the team email from config.yaml (http.contact_email) to Wikipedia;
--contact-email replaces it for one run.
"""

import argparse
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # lets `python -m src.pipeline` work too

import api_weather
import city_match
import clean
import figures
import integrate
import profiling
import publish
import transform
import validate
import wikipedia_scraping
from common import (CFG, GEONAMES_ZIP, SAMPLE, WIKIPEDIA_HTML, checked_merge, read_geonames,
                    save_csv, setup_logging)

log = logging.getLogger("pipeline")


def cities_to_fetch(html: Path, geonames_zip: Path):
    """Coordinates and time zone of every Wikipedia city, found with the project's one matcher."""
    wiki = clean.clean_wikipedia(wikipedia_scraping.extract_cities(html), clean.CleaningLog("wikipedia"))
    geo = clean.clean_geonames(read_geonames(geonames_zip), clean.CleaningLog("geonames"))
    stats = []      # only logged here: the run that follows writes the integration report
    matches, _ = city_match.match_cities(wiki, geo, stats)
    cities = matches[["geonameid"]].assign(weather_file=wiki["weather_file"]).dropna()
    return checked_merge(cities, geo[["geonameid", "latitude", "longitude", "timezone"]], "geonameid",
                         "cities to fetch + coordinates", stats, "inner")


def download_missing(contact_email: str | None) -> None:
    """Fetch the raw files that are not in data/raw and write them in the manifest."""
    sources = CFG["sources"]
    if profiling.download_geonames(GEONAMES_ZIP):
        profiling.record_download(GEONAMES_ZIP, sources["geonames"]["url"],
                                  len(read_geonames()), "GeoNames cities15000 zip")
    if wikipedia_scraping.download_page(WIKIPEDIA_HTML, contact_email):
        profiling.record_download(WIKIPEDIA_HTML, sources["wikipedia"]["url"],
                                  len(wikipedia_scraping.extract_cities()), "HTML page as received")
    for file in api_weather.fetch_weather(cities_to_fetch(WIKIPEDIA_HTML, GEONAMES_ZIP)):
        days = len(clean.read_weather(file.parent, file.name))
        profiling.record_download(file, sources["weather"]["url"], days, "Open-Meteo JSON as received")


def download_sample(n: int, contact_email: str | None) -> None:
    """Download step on n records per source. Writes only to data/sample, never to data/raw."""
    zip_file, page = SAMPLE / "cities15000.zip", SAMPLE / "wikipedia_arab_cities.html"
    profiling.download_geonames(zip_file)
    save_csv(read_geonames(zip_file).head(n), SAMPLE / "geonames_sample.csv")
    wikipedia_scraping.download_page(page, contact_email)
    save_csv(wikipedia_scraping.extract_cities(page).head(n), SAMPLE / "wikipedia_sample.csv")
    cities = cities_to_fetch(page, zip_file).head(n)
    api_weather.fetch_weather(cities, SAMPLE / "weather")
    save_csv(clean.read_weather(SAMPLE / "weather"), SAMPLE / "weather_sample.csv")


# ── Stages ────────────────────────────────────────────────────────────────────
def discovery() -> None:
    problems = profiling.verify_manifest()
    if problems:
        raise RuntimeError("Raw files do not match MANIFEST.csv: " + "; ".join(problems[:5]))
    profiling.write_quality_report(wikipedia_scraping.extract_cities(), clean.read_weather())


def validation() -> None:
    if not validate.main():
        raise RuntimeError("Validation failed, see reports/validation_report.md. Nothing was published.")


def publishing() -> None:
    publish.main()
    figures.main()


STAGES = {
    "discovery": discovery,             # raw files, hashes, data quality report
    "cleaning": clean.main,             # each source on its own -> data/interim, data/rejected
    "transformation": transform.main,   # dates and UTC, monthly averages, Arabic names
    "integration": integrate.main,      # city matching and merges -> one table
    "validation": validation,           # checks, stops the run if one fails
    "publishing": publishing,           # data/final, data dictionary, figures
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage", choices=STAGES, help="run only this stage")
    parser.add_argument("--download", action="store_true", help="fetch missing raw files first")
    parser.add_argument("--sample", type=int, metavar="N", help="only download N records per source")
    parser.add_argument("--contact-email", default=CFG["http"].get("contact_email"),
                        help="sent to Wikipedia in the User-Agent (default: config.yaml, http.contact_email)")
    args = parser.parse_args()

    setup_logging()
    try:
        if (args.sample or args.download) and not args.contact_email:
            raise ValueError("Downloads need a contact email: add contact_email under http in config.yaml "
                             "or pass --contact-email")
        if args.sample:
            download_sample(args.sample, args.contact_email)
            return 0
        if args.download:
            download_missing(args.contact_email)
        for name in [args.stage] if args.stage else STAGES:
            start = time.perf_counter()
            log.info("===== %s =====", name.upper())
            STAGES[name]()
            log.info("%s finished in %.1f s", name, time.perf_counter() - start)
    except Exception:
        log.exception("PIPELINE FAILED")
        return 1
    log.info("PIPELINE FINISHED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
