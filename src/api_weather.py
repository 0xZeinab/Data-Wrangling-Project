"""
api_weather.py — M2: API Ingestion
Project 13: Arab World Cities Dataset

Fetches one year of daily weather data from Open-Meteo Historical Weather API
for every city in the Wikipedia Arab cities list, with:
  - Per-city iteration (the "pagination" for this API)
  - Timeouts and retries with exponential back-off
  - Rate limiting (≥1 s between requests)
  - Raw JSON saved untouched in data/raw/weather/
  - Structured CSV saved in data/interim/weather_processed.csv
  - Failed requests logged and recorded

Usage:
    python src/api_weather.py

Outputs:
    data/raw/weather/<asciiname>_<country_code>.json  — one file per city
    data/interim/weather_processed.csv                — all cities combined
    logs/pipeline.log                                 — UTC-stamped log
"""

import argparse
import json
import logging
import os
import sys
import time
import zipfile
from pathlib import Path

import pandas as pd
import requests
import yaml
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

sys.path.insert(0, str(Path(__file__).resolve().parent))
from city_match import match_city  # noqa: E402  (shared with integrate.py)

# ── Paths & Config ─────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[1]


def load_config(path: Path = ROOT / "config.yaml") -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


CFG = load_config()
RAW_DIR      = ROOT / CFG["paths"]["raw"]
WEATHER_DIR  = ROOT / CFG["paths"]["weather_raw"]
INTERIM_DIR  = ROOT / CFG["paths"]["interim"]
LOG_DIR      = ROOT / CFG["paths"]["logs"]
WIKI_CSV     = ROOT / CFG["sources"]["wikipedia_csv"]
GEONAMES_ZIP = ROOT / CFG["sources"]["geonames_zip"]
WEATHER_OUT  = ROOT / CFG["outputs"]["weather_processed"]
META_OUT     = ROOT / CFG["outputs"]["weather_meta"]

for d in [WEATHER_DIR, INTERIM_DIR, LOG_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ── Logging ────────────────────────────────────────────────────────────────────
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if not logging.getLogger().handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s UTC %(levelname)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
        handlers=[
            logging.FileHandler(LOG_DIR / "pipeline.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
# Force UTC timestamps
logging.Formatter.converter = time.gmtime
log = logging.getLogger("api_weather")

# ── Config values from config.yaml ─────────────────────────────────────────────
BASE_URL        = CFG["api"]["base_url"]
START_DATE      = CFG["weather"]["start_date"]
END_DATE        = CFG["weather"]["end_date"]
WEATHER_VARS    = CFG["weather"]["variables"]
SLEEP_SEC       = float(CFG["api"]["sleep_sec"])
TIMEOUT_SEC     = int(CFG["api"]["timeout_sec"])
MAX_RETRIES     = int(CFG["api"]["max_retries"])
BACKOFF_FACTOR  = float(CFG["api"]["backoff_factor"])
RETRY_STATUS    = list(CFG["api"]["retry_on_status"])
ARAB_ISO        = dict(CFG["arab_iso_codes"])
FUZZY_THRESHOLD = int(CFG["matching"]["fuzzy_threshold"])

# ── Retry-enabled session ──────────────────────────────────────────────────────
def build_session() -> requests.Session:
    """Return a session with automatic retries on transient errors."""
    session = requests.Session()
    retry = Retry(
        total=MAX_RETRIES,
        backoff_factor=BACKOFF_FACTOR,
        status_forcelist=RETRY_STATUS,
        allowed_methods=["GET"],
        raise_on_status=False,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    session.mount("http://",  adapter)
    return session


# ── Load GeoNames ──────────────────────────────────────────────────────────────
GEONAMES_COLS = [
    "geonameid", "name", "asciiname", "alternatenames",
    "latitude", "longitude", "feature_class", "feature_code",
    "country_code", "cc2", "admin1_code", "admin2_code",
    "admin3_code", "admin4_code", "population", "elevation",
    "dem", "timezone", "modification_date",
]

def load_geonames() -> pd.DataFrame:
    """Extract cities15000.txt from ZIP and return Arab-country rows."""
    log.info("Loading GeoNames from %s", GEONAMES_ZIP)
    with zipfile.ZipFile(GEONAMES_ZIP) as zf:
        with zf.open("cities15000.txt") as f:
            df = pd.read_csv(
                f, sep="\t", header=None, names=GEONAMES_COLS,
                dtype=str, low_memory=False,
            )
    arab_codes = set(ARAB_ISO.values())
    df = df[df["country_code"].isin(arab_codes)].copy()
    df["latitude"]   = pd.to_numeric(df["latitude"],   errors="coerce")
    df["longitude"]  = pd.to_numeric(df["longitude"],  errors="coerce")
    df["population"] = pd.to_numeric(df["population"], errors="coerce")
    log.info("GeoNames Arab subset: %d rows", len(df))
    return df


# ── Match Wikipedia city -> GeoNames row ───────────────────────────────────────
def find_geonames_row(wiki_city: str, wiki_country: str,
                      geo_df: pd.DataFrame) -> pd.Series | None:
    """
    Return the GeoNames row for a Wikipedia city in the same country, using the
    shared matcher in city_match.py (the same one integrate.py uses).
    Returns None when there is no match. There is no "largest city" fallback:
    that fallback used to give Mecca, Medina and Hofuf Jeddah's weather,
    Gaza City East Jerusalem's and Fez Casablanca's.
    """
    iso = ARAB_ISO.get(wiki_country)
    if iso is None:
        log.warning("Unknown country: %s", wiki_country)
        return None
    row, score, match_type = match_city(wiki_city, iso, geo_df, threshold=FUZZY_THRESHOLD)
    if row is None:
        log.warning("No GeoNames match for '%s' (%s) — city skipped", wiki_city, iso)
        return None
    log.info("Matched %s -> %s (%s, score=%s)", wiki_city, row["name"], match_type, score)
    return row


# Open-Meteo snaps coordinates to its model grid, so a correct response is
# within a few hundredths of a degree of the request. Anything further away
# means the cached file belongs to another place.
MAX_GRID_DISTANCE_DEG = 0.25


def cached_response_matches(data: dict, lat: float, lon: float) -> bool:
    """True when a cached response was requested for these coordinates."""
    try:
        return (abs(float(data["latitude"]) - lat) <= MAX_GRID_DISTANCE_DEG and
                abs(float(data["longitude"]) - lon) <= MAX_GRID_DISTANCE_DEG)
    except (KeyError, TypeError, ValueError):
        return False


# ── Fetch single city weather ──────────────────────────────────────────────────
def fetch_city_weather(session: requests.Session,
                       city: str, country_code: str,
                       lat: float, lon: float,
                       timezone: str,
                       allow_download: bool = False) -> dict | None:
    """
    Load cached Open-Meteo JSON for one city, or call the API if allow_download=True.
    Raw JSON is saved to data/raw/weather/<slug>.json.
    """
    slug = f"{city.lower().replace(' ', '_')}_{country_code}"
    out_path = WEATHER_DIR / f"{slug}.json"

    # Skip if already downloaded (re-run safety)
    if out_path.exists():
        with open(out_path, encoding="utf-8") as fh:
            cached = json.load(fh)
        if cached_response_matches(cached, lat, lon):
            log.info("Cache hit: %s", out_path.name)
            return cached
        if not allow_download:
            log.error("Cached %s coordinates (%s, %s) mismatch %s (%s, %s) in offline mode",
                      out_path.name, cached.get("latitude"), cached.get("longitude"),
                      city, lat, lon)
            return None
        log.warning("Cached %s is for (%s, %s), not %s (%s, %s) — re-fetching",
                    out_path.name, cached.get("latitude"), cached.get("longitude"),
                    city, lat, lon)
    elif not allow_download:
        log.error("Missing cached weather file %s in offline mode (pass --download to fetch)",
                  out_path.name)
        return None

    url = BASE_URL
    params = {
        "latitude":       lat,
        "longitude":      lon,
        "start_date":     START_DATE,
        "end_date":       END_DATE,
        "daily":          ",".join(WEATHER_VARS),
        "timezone":       timezone,
    }

    try:
        resp = session.get(url, params=params, timeout=TIMEOUT_SEC)
        resp.raise_for_status()
    except requests.exceptions.Timeout:
        log.error("Timeout for %s (%s)", city, country_code)
        return None
    except requests.exceptions.ConnectionError as exc:
        log.error("Connection error for %s: %s", city, exc)
        return None
    except requests.exceptions.HTTPError as exc:
        log.error("HTTP %s for %s: %s", resp.status_code, city, exc)
        return None

    data = resp.json()

    # Save raw JSON untouched
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)

    log.info("Saved raw JSON -> %s", out_path.name)
    time.sleep(SLEEP_SEC)
    return data


# ── Parse JSON -> DataFrame rows ───────────────────────────────────────────────
def parse_weather_json(data: dict, city: str, country: str,
                       country_code: str, geonameid: str,
                       lat: float, lon: float,
                       timezone: str) -> pd.DataFrame | None:
    """Convert parallel-list JSON response into one row per day."""
    daily = data.get("daily", {})
    dates = daily.get("time", [])

    if not dates:
        log.warning("Empty daily data for %s", city)
        return None

    df = pd.DataFrame({
        "date":                 dates,
        "temperature_2m_mean":  daily.get("temperature_2m_mean", []),
        "temperature_2m_max":   daily.get("temperature_2m_max",  []),
        "temperature_2m_min":   daily.get("temperature_2m_min",  []),
        "precipitation_sum":    daily.get("precipitation_sum",   []),
    })

    # Attach city metadata
    df.insert(0, "geonameid",    geonameid)
    df.insert(1, "city",         city)
    df.insert(2, "country",      country)
    df.insert(3, "country_code", country_code)
    df.insert(4, "latitude",     lat)
    df.insert(5, "longitude",    lon)
    df.insert(6, "timezone",     timezone)

    # Validation checks
    n = len(df)
    missing = df[WEATHER_VARS].isna().sum().sum()
    if n < 365:
        log.warning("%s: only %d daily records (expected 365)", city, n)
    if missing > 0:
        log.warning("%s: %d missing weather values", city, missing)

    # Basic consistency check
    bad_min_mean = (df["temperature_2m_min"] > df["temperature_2m_mean"]).sum()
    bad_mean_max = (df["temperature_2m_mean"] > df["temperature_2m_max"]).sum()
    if bad_min_mean or bad_mean_max:
        log.warning("%s: temperature consistency issues (min>mean: %d, mean>max: %d)",
                    city, bad_min_mean, bad_mean_max)

    return df


# ── Main ───────────────────────────────────────────────────────────────────────
def main(allow_download: bool = False):
    log.info("=" * 60)
    log.info("api_weather.py — START (allow_download=%s)", allow_download)
    log.info("Date range: %s to %s", START_DATE, END_DATE)

    # Load inputs
    wiki_df  = pd.read_csv(WIKI_CSV)
    geo_df   = load_geonames()
    session  = build_session() if allow_download else None

    all_frames   = []
    failed       = []
    matched_meta = []   # for integrate.py to consume

    cities = wiki_df[["City", "Country"]].drop_duplicates().values.tolist()
    log.info("Cities to process: %d", len(cities))

    for idx, (wiki_city, wiki_country) in enumerate(cities, start=1):
        log.info("[%d/%d] Processing: %s, %s", idx, len(cities), wiki_city, wiki_country)

        # Find GeoNames match
        geo_row = find_geonames_row(wiki_city, wiki_country, geo_df)
        if geo_row is None:
            log.error("SKIP %s — no GeoNames match", wiki_city)
            failed.append({"city": wiki_city, "country": wiki_country,
                           "reason": "no_geonames_match"})
            continue

        lat        = float(geo_row["latitude"])
        lon        = float(geo_row["longitude"])
        timezone   = geo_row["timezone"]
        geonameid  = geo_row["geonameid"]
        country_code = geo_row["country_code"]

        # Fetch weather
        data = fetch_city_weather(session, wiki_city, country_code,
                                   lat, lon, timezone,
                                   allow_download=allow_download)
        if data is None:
            failed.append({"city": wiki_city, "country": wiki_country,
                           "reason": "api_failure"})
            time.sleep(SLEEP_SEC)
            continue

        # Parse to DataFrame
        df_city = parse_weather_json(data, wiki_city, wiki_country,
                                      country_code, geonameid,
                                      lat, lon, timezone)
        if df_city is not None:
            all_frames.append(df_city)
            matched_meta.append({
                "wiki_city":    wiki_city,
                "wiki_country": wiki_country,
                "geonameid":    geonameid,
                "geo_name":     geo_row["name"],
                "country_code": country_code,
                "latitude":     lat,
                "longitude":    lon,
                "timezone":     timezone,
                "weather_file": f"{wiki_city.lower().replace(' ', '_')}_{country_code}.json",
                "records":      len(df_city),
            })
        else:
            failed.append({"city": wiki_city, "country": wiki_country,
                           "reason": "parse_failure"})

    # ── Save weather_processed.csv ─────────────────────────────────────────────
    if all_frames:
        weather_df = pd.concat(all_frames, ignore_index=True)
        weather_df["date"] = pd.to_datetime(weather_df["date"])
        weather_df.to_csv(WEATHER_OUT, index=False, encoding="utf-8")
        log.info("Saved weather_processed.csv: %d rows × %d cols",
                 len(weather_df), len(weather_df.columns))
    else:
        log.error("No weather data collected — weather_processed.csv not written")

    # ── Save city match metadata (for integrate.py) ────────────────────────────
    pd.DataFrame(matched_meta).to_csv(META_OUT, index=False, encoding="utf-8")
    log.info("Saved weather_city_meta.csv: %d cities", len(matched_meta))

    # ── Summary ────────────────────────────────────────────────────────────────
    log.info("-" * 60)
    log.info("SUMMARY")
    log.info("  Total cities attempted : %d", len(cities))
    log.info("  Successfully fetched   : %d", len(matched_meta))
    log.info("  Failed                 : %d", len(failed))
    if failed:
        for f in failed:
            log.warning("  FAILED: %(city)s (%(country)s) — %(reason)s", f)
    log.info("api_weather.py — END")
    log.info("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Ingest Open-Meteo weather JSON cache or API.")
    parser.add_argument(
        "--download",
        action="store_true",
        help="Allow calling Open-Meteo API for missing/mismatched cache files (default: offline).",
    )
    cli_args = parser.parse_args()
    main(allow_download=cli_args.download)
