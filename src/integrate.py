"""
integrate.py — M2: Source Integration
Project 13: Arab World Cities Dataset

Performs all three merges between the three sources:
  Merge 1: GeoNames (1 618 Arab cities) <- Wikipedia (46 largest cities)
           key: asciiname + country_code (within-country fuzzy match)
  Merge 2: Merged cities <- Weather data
           key: geonameid
  Merge 3: Produces the final integrated_cities.csv

Outputs:
  data/interim/integrated_cities.csv     — one row per city
  reports/integration_report.md          — merge stats, cardinality, unmatched
  logs/pipeline.log                      — UTC-stamped log entries

Usage:
    python src/integrate.py
    (Run AFTER api_weather.py has populated data/interim/weather_city_meta.csv
     and data/interim/weather_processed.csv)
"""

import logging
import re
import sys
import time
import zipfile
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from city_match import match_city  # noqa: E402  (shared with api_weather.py)

# ── Paths & Config ─────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[1]


def load_config(path: Path = ROOT / "config.yaml") -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


CFG            = load_config()
RAW_DIR        = ROOT / CFG["paths"]["raw"]
INTERIM_DIR    = ROOT / CFG["paths"]["interim"]
REPORTS        = ROOT / CFG["paths"]["reports"]
LOG_DIR        = ROOT / CFG["paths"]["logs"]

WIKI_RAW       = ROOT / CFG["sources"]["wikipedia_csv"]
GEONAMES_ZIP   = ROOT / CFG["sources"]["geonames_zip"]
WIKI_CLEAN     = ROOT / CFG["inputs"]["cleaned_wikipedia"]
GEONAMES_CLEAN = ROOT / CFG["inputs"]["cleaned_geonames"]
CITY_MATCHES   = ROOT / CFG["inputs"]["city_matches"]

WEATHER_CSV    = ROOT / CFG["outputs"]["weather_processed"]
META_CSV       = ROOT / CFG["outputs"]["weather_meta"]

INTEGRATED_OUT     = ROOT / CFG["outputs"]["integrated_cities"]
INTEGRATION_REPORT = ROOT / CFG["outputs"]["integration_report"]

for d in [INTERIM_DIR, REPORTS, LOG_DIR]:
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
logging.Formatter.converter = time.gmtime
log = logging.getLogger("integrate")

# ── Constants from config.yaml ─────────────────────────────────────────────────
ARAB_ISO = dict(CFG["arab_iso_codes"])
FUZZY_THRESHOLD = int(CFG["matching"]["fuzzy_threshold"])

GEONAMES_COLS = [
    "geonameid", "name", "asciiname", "alternatenames",
    "latitude", "longitude", "feature_class", "feature_code",
    "country_code", "cc2", "admin1_code", "admin2_code",
    "admin3_code", "admin4_code", "population", "elevation",
    "dem", "timezone", "modification_date",
]


# ── Helpers ────────────────────────────────────────────────────────────────────
def normalize_name(s: str) -> str:
    """Lowercase, strip, collapse whitespace."""
    return re.sub(r"\s+", " ", str(s).strip().lower())


def clean_population(val) -> int | None:
    """Remove footnote markers like [4] and commas; return int or None."""
    if pd.isna(val):
        return None
    s = re.sub(r"\[.*?\]", "", str(val))   # strip [4], [10][11], etc.
    s = s.replace(",", "").strip()
    try:
        v = int(float(s))
        return v if v > 0 else None
    except ValueError:
        return None


# ── Load GeoNames ──────────────────────────────────────────────────────────────
def load_geonames() -> pd.DataFrame:
    # Prefer cleaned interim data from Stage 3 (clean.py)
    if GEONAMES_CLEAN.exists():
        log.info("Loading cleaned GeoNames dataset from %s …", GEONAMES_CLEAN)
        df = pd.read_csv(GEONAMES_CLEAN, low_memory=False)
        for col in ["latitude", "longitude", "population", "elevation", "dem"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
        log.info("GeoNames cleaned Arab subset loaded: %d rows", len(df))
        return df

    log.info("Loading GeoNames ZIP from %s …", GEONAMES_ZIP)
    with zipfile.ZipFile(GEONAMES_ZIP) as zf:
        with zf.open("cities15000.txt") as f:
            df = pd.read_csv(f, sep="\t", header=None,
                             names=GEONAMES_COLS, dtype=str, low_memory=False)
    arab_codes = set(ARAB_ISO.values())
    df = df[df["country_code"].isin(arab_codes)].copy()
    df["latitude"]   = pd.to_numeric(df["latitude"],   errors="coerce")
    df["longitude"]  = pd.to_numeric(df["longitude"],  errors="coerce")
    df["population"] = pd.to_numeric(df["population"], errors="coerce")
    df["elevation"]  = pd.to_numeric(df["elevation"],  errors="coerce")
    df["dem"]        = pd.to_numeric(df["dem"],        errors="coerce")
    # Replace DEM sentinel value -9999 with NaN
    df.loc[df["dem"] == -9999, "dem"] = None
    log.info("GeoNames Arab subset loaded: %d rows", len(df))
    return df


# ── Load Wikipedia ─────────────────────────────────────────────────────────────
def load_wikipedia() -> pd.DataFrame:
    # Prefer cleaned interim data from Stage 3 (clean.py)
    if WIKI_CLEAN.exists():
        log.info("Loading cleaned Wikipedia dataset from %s …", WIKI_CLEAN)
        df = pd.read_csv(WIKI_CLEAN)
        df["City"] = df["wiki_city"]
        df["Country"] = df["wiki_country"]
        df["Rank"] = df["rank"]
        df["wiki_city_norm"] = df["city_norm"]
        df["founding_date_raw"] = df["founding_date"]
        log.info("Wikipedia cleaned cities loaded: %d rows", len(df))
        return df

    log.info("Loading Wikipedia cities CSV from %s …", WIKI_RAW)
    df = pd.read_csv(WIKI_RAW)
    df["country_code"]     = df["Country"].map(ARAB_ISO)
    df["wiki_population"]  = df["Population"].apply(clean_population)
    df["wiki_city_norm"]   = df["City"].apply(normalize_name)
    df["founding_date_raw"]= df["Founding date"]
    # Drop the Image column (100% missing, confirmed in M1 profiling)
    df = df.drop(columns=["Image"], errors="ignore")
    log.info("Wikipedia cities loaded: %d rows", len(df))
    return df


# ══════════════════════════════════════════════════════════════════════════════
# MERGE 1 — GeoNames <- Wikipedia (city-name fuzzy match, within same country)
# ══════════════════════════════════════════════════════════════════════════════
def merge1_geonames_wikipedia(geo_df: pd.DataFrame,
                               wiki_df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """
    For each Wikipedia city, find the best-matching GeoNames row in the same
    country using rapidfuzz token_sort_ratio.

    Returns:
        merged_df  — wiki rows with GeoNames columns attached
        stats      — cardinality and match counts for the report
    """
    log.info("=" * 50)
    log.info("MERGE 1: GeoNames <- Wikipedia")
    log.info("  GeoNames rows  : %d", len(geo_df))
    log.info("  Wikipedia rows : %d", len(wiki_df))

    results = []
    unmatched = []

    for _, wrow in wiki_df.iterrows():
        iso  = wrow["country_code"]
        wcity = wrow["wiki_city_norm"]

        subset = geo_df[geo_df["country_code"] == iso].copy()
        if subset.empty:
            log.warning("No GeoNames rows for country_code=%s", iso)
            unmatched.append({"wiki_city": wrow["City"],
                               "wiki_country": wrow["Country"],
                               "reason": "no_geonames_for_country"})
            results.append({**wrow.to_dict(),
                             "geonameid": None, "geo_name": None,
                             "match_score": 0, "match_type": "unmatched"})
            continue

        # Shared matcher (same one api_weather.py uses): alias, exact name,
        # GeoNames alternate names, then fuzzy — all within the same country.
        geo_row, score, mtype = match_city(wrow["City"], iso, geo_df,
                                           threshold=FUZZY_THRESHOLD)

        if geo_row is None:
            log.warning("No match for '%s' (%s) — appending unmatched",
                        wrow["City"], iso)
            unmatched.append({"wiki_city": wrow["City"],
                               "wiki_country": wrow["Country"],
                               "reason": f"no_match_above_threshold_{FUZZY_THRESHOLD}"})
            results.append({**wrow.to_dict(),
                             "geonameid": None, "geo_name": None,
                             "match_score": 0, "match_type": "unmatched"})
            continue

        log.info("  %-20s -> %-20s (score=%s, %s)",
                 wrow["City"], geo_row["name"], score, mtype)

        merged_row = {
            # Wikipedia columns
            "wiki_rank":        wrow.get("Rank"),
            "wiki_city":        wrow["City"],
            "wiki_country":     wrow["Country"],
            "wiki_population":  wrow["wiki_population"],
            "founding_date":    wrow["founding_date_raw"],
            # GeoNames columns
            "geonameid":        geo_row["geonameid"],
            "geo_name":         geo_row["name"],
            "geo_asciiname":    geo_row["asciiname"],
            "country_code":     geo_row["country_code"],
            "latitude":         geo_row["latitude"],
            "longitude":        geo_row["longitude"],
            "geo_population":   geo_row["population"],
            "elevation":        geo_row["elevation"],
            "dem":              geo_row["dem"],
            "timezone":         geo_row["timezone"],
            "feature_code":     geo_row["feature_code"],
            "admin1_code":      geo_row["admin1_code"],
            # Match metadata
            "match_score":      score,
            "match_type":       mtype,
        }
        results.append(merged_row)

    merged_df = pd.DataFrame(results)
    matched   = merged_df[merged_df["geonameid"].notna()]
    unmatched_df = merged_df[merged_df["geonameid"].isna()]

    # Enforce 1:1 output cardinality per Wikipedia city and unique matched geonameid
    if len(merged_df) != len(wiki_df):
        raise AssertionError(
            f"Merge 1 cardinality violation: {len(wiki_df)} Wikipedia rows in -> {len(merged_df)} rows out"
        )
    if matched["geonameid"].duplicated().any():
        dups = matched.loc[matched["geonameid"].duplicated(keep=False), ["wiki_city", "geonameid"]]
        raise AssertionError(f"Merge 1 matched multiple Wikipedia cities to the same geonameid:\n{dups}")

    stats = {
        "geo_rows_in":      len(geo_df),
        "wiki_rows_in":     len(wiki_df),
        "matched":          len(matched),
        "unmatched_wiki":   len(unmatched_df),
        "unmatched_list":   unmatched,
        "key":              "asciiname + country_code (fuzzy, within-country)",
        "cardinality":      "many-to-one (GeoNames) : one-to-one (Wikipedia)",
        "rows_out":         len(merged_df),
    }

    log.info("MERGE 1 RESULT  matched=%d  unmatched=%d  total_out=%d",
             stats["matched"], stats["unmatched_wiki"], stats["rows_out"])
    return merged_df, stats


# ══════════════════════════════════════════════════════════════════════════════
# MERGE 2 — Merged cities <- Weather summary (attach annual averages per city)
# ══════════════════════════════════════════════════════════════════════════════
def merge2_attach_weather(merged_df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """
    Attach annual weather summary to each city using weather_city_meta.csv
    (which was produced by api_weather.py and keyed on wiki_city + country_code).

    Also reads weather_processed.csv to compute annual averages.
    """
    log.info("=" * 50)
    log.info("MERGE 2: Cities <- Weather")

    if not META_CSV.exists():
        log.error("weather_city_meta.csv not found — run api_weather.py first")
        empty_stats = {
            "cities_in": len(merged_df), "weather_cities": 0,
            "matched": 0, "no_weather": len(merged_df),
            "key": "wiki_city + country_code",
            "cardinality": "one-to-one",
            "rows_out": len(merged_df),
        }
        return merged_df, empty_stats

    meta_df = pd.read_csv(META_CSV)
    log.info("Weather meta loaded: %d cities", len(meta_df))

    # Compute annual summary from weather_processed.csv
    if WEATHER_CSV.exists():
        wx = pd.read_csv(WEATHER_CSV, parse_dates=["date"])
        annual = wx.groupby(["city", "country_code"]).agg(
            annual_temp_mean    = ("temperature_2m_mean",  "mean"),
            annual_temp_max     = ("temperature_2m_max",   "max"),
            annual_temp_min     = ("temperature_2m_min",   "min"),
            annual_precip_total = ("precipitation_sum",    "sum"),
            weather_records     = ("date",                 "count"),
        ).reset_index()
        annual.columns.name = None
        log.info("Annual weather summary: %d rows", len(annual))
    else:
        log.warning("weather_processed.csv not found — no annual averages attached")
        annual = pd.DataFrame()

    # Enforce 1:1 join key uniqueness on Merge 2
    if merged_df.duplicated(subset=["wiki_city", "country_code"]).any():
        raise AssertionError("Merge 2 left table has duplicate (wiki_city, country_code) keys")
    if meta_df.duplicated(subset=["wiki_city", "country_code"]).any():
        raise AssertionError("Merge 2 weather_city_meta.csv has duplicate (wiki_city, country_code) keys")

    # Merge meta onto the cities (key: wiki_city + country_code)
    result = merged_df.merge(
        meta_df[["wiki_city", "country_code", "geonameid", "weather_file", "records"]]
            .rename(columns={"geonameid": "weather_geonameid"}),
        left_on  = ["wiki_city", "country_code"],
        right_on = ["wiki_city", "country_code"],
        how="left",
        validate="one_to_one",
    )

    # Safety check: the weather must have been fetched for the same GeoNames
    # place this merge matched. Otherwise drop it instead of attaching
    # another city's climate.
    as_id = lambda col: pd.to_numeric(result[col], errors="coerce").astype("Int64")
    wrong = (result["weather_file"].notna() &
             (as_id("weather_geonameid") != as_id("geonameid")).fillna(True))
    for _, r in result[wrong].iterrows():
        log.warning("Weather for %s was fetched for geonameid %s, not %s — dropped",
                    r["wiki_city"], r["weather_geonameid"], r["geonameid"])
    result.loc[wrong, ["weather_file", "records"]] = None
    weather_ok = result.loc[~wrong & result["weather_file"].notna(),
                            ["wiki_city", "country_code"]]
    result = result.drop(columns=["weather_geonameid"])

    # Attach annual summary
    if not annual.empty:
        annual = annual.merge(
            weather_ok,
            left_on=["city", "country_code"],
            right_on=["wiki_city", "country_code"],
            validate="one_to_one",
        ).drop(columns=["wiki_city"])
        result = result.merge(
            annual,
            left_on  = ["wiki_city", "country_code"],
            right_on = ["city",      "country_code"],
            how="left",
            validate="one_to_one",
        )
        result = result.drop(columns=["city"], errors="ignore")

    matched_wx   = result["weather_file"].notna().sum()
    no_weather   = result["weather_file"].isna().sum()

    stats = {
        "cities_in":     len(merged_df),
        "weather_cities": len(meta_df),
        "matched":       int(matched_wx),
        "no_weather":    int(no_weather),
        "key":           "wiki_city + country_code",
        "cardinality":   "one-to-one",
        "rows_out":      len(result),
    }

    log.info("MERGE 2 RESULT  with_weather=%d  no_weather=%d  total_out=%d",
             stats["matched"], stats["no_weather"], stats["rows_out"])
    return result, stats


# ══════════════════════════════════════════════════════════════════════════════
# MERGE 3 — Final: select & order columns -> integrated_cities.csv
# ══════════════════════════════════════════════════════════════════════════════
def merge3_final(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """
    Produce the clean integrated dataset with one row per city.
    Population: prefer Wikipedia figure; fall back to GeoNames.
    """
    log.info("=" * 50)
    log.info("MERGE 3: Final integrated dataset")

    df = df.copy()

    # Canonical population: Wikipedia first, GeoNames as fallback
    df["population"] = df["wiki_population"].combine_first(df["geo_population"])

    final_cols = [
        "geonameid", "wiki_city", "geo_name", "geo_asciiname",
        "wiki_country", "country_code",
        "latitude", "longitude",
        "elevation", "dem",
        "timezone",
        "population", "wiki_population", "geo_population",
        "wiki_rank", "founding_date",
        "feature_code", "admin1_code",
        "annual_temp_mean", "annual_temp_max", "annual_temp_min",
        "annual_precip_total", "weather_records",
        "weather_file",
        "match_score", "match_type",
    ]

    # Keep only columns that exist
    final_cols = [c for c in final_cols if c in df.columns]
    final_df   = df[final_cols].copy()

    # Round floats for readability
    for col in ["annual_temp_mean", "annual_temp_max",
                "annual_temp_min", "annual_precip_total"]:
        if col in final_df:
            final_df[col] = final_df[col].round(2)

    final_df.to_csv(INTEGRATED_OUT, index=False, encoding="utf-8")

    stats = {
        "rows_in":  len(df),
        "rows_out": len(final_df),
        "cols_out": len(final_cols),
        "with_geonames":  final_df["geonameid"].notna().sum(),
        "with_weather":   final_df["weather_file"].notna().sum() if "weather_file" in final_df else 0,
        "with_elevation": final_df["elevation"].notna().sum() if "elevation" in final_df else 0,
    }

    log.info("MERGE 3 RESULT  rows=%d  cols=%d  with_geonames=%d  with_weather=%d",
             stats["rows_out"], stats["cols_out"],
             stats["with_geonames"], stats["with_weather"])
    return final_df, stats


# ── Write integration_report.md ────────────────────────────────────────────────
def write_report(s1: dict, s2: dict, s3: dict, final_df: pd.DataFrame):
    """Write the integration_report.md from merge statistics."""
    log.info("Writing integration_report.md …")

    unmatched_rows = "\n".join(
        f"| {r['wiki_city']} | {r['wiki_country']} | {r['reason']} |"
        for r in s1.get("unmatched_list", [])
    ) or "| — | — | All cities matched |"

    report = f"""# Integration Report — Arab World Cities Dataset

Generated automatically by `src/integrate.py`.

---

## Overview

Three sources were merged to build the final Arab World Cities dataset:

| Source | Role | Rows in |
|---|---|---:|
| GeoNames cities15000 (cleaned interim) | Primary geographic base | {s1['geo_rows_in']:,} (Arab subset) |
| Wikipedia largest Arab cities (cleaned interim) | City list + population | {s1['wiki_rows_in']:,} |
| Open-Meteo weather API | Annual climate summary | {s2['weather_cities']:,} cities |

---

## Merge 1 — GeoNames <- Wikipedia

**Purpose:** Attach GeoNames coordinates, timezone, elevation, and geographic  
identifiers to each Wikipedia city entry.

| Property | Value |
|---|---|
| Join key | `asciiname` + `country_code` (within-country fuzzy match) |
| Algorithm | rapidfuzz `token_sort_ratio`, threshold = {FUZZY_THRESHOLD} |
| Cardinality | {s1['cardinality']} |
| GeoNames rows in | {s1['geo_rows_in']:,} |
| Wikipedia rows in | {s1['wiki_rows_in']:,} |
| Matched | {s1['matched']:,} |
| Unmatched Wikipedia cities | {s1['unmatched_wiki']:,} |
| Rows out | {s1['rows_out']:,} |

### Unmatched Wikipedia Cities

| City | Country | Reason |
|---|---|---|
{unmatched_rows}

---

## Merge 2 — Cities <- Weather

**Purpose:** Attach annual climate statistics to each matched city.

| Property | Value |
|---|---|
| Join key | `wiki_city` + `country_code` |
| Cardinality | {s2['cardinality']} |
| Cities in | {s2['cities_in']:,} |
| Cities with weather data | {s2['matched']:,} |
| Cities without weather data | {s2['no_weather']:,} |
| Rows out | {s2['rows_out']:,} |

---

## Merge 3 — Final Integrated Dataset

**Purpose:** Select canonical columns and resolve population conflicts.

Population rule: use Wikipedia figure where available; fall back to GeoNames.

| Property | Value |
|---|---|
| Rows in | {s3['rows_in']:,} |
| Rows out | {s3['rows_out']:,} |
| Columns | {s3['cols_out']:,} |
| Cities with GeoNames match | {s3['with_geonames']:,} |
| Cities with weather data | {s3['with_weather']:,} |
| Cities with elevation data | {s3['with_elevation']:,} |

Output: `data/interim/integrated_cities.csv`

---

## Final Dataset Preview

```
{final_df[['wiki_city','wiki_country','country_code','latitude','longitude',
           'annual_temp_mean','weather_records']].head(10).to_string(index=False)}
```

---

## Row Count Reconciliation

| Stage | Rows |
|---|---:|
| Wikipedia cities (input) | {s1['wiki_rows_in']:,} |
| After Merge 1 (GeoNames attached) | {s1['rows_out']:,} |
| After Merge 2 (Weather attached) | {s2['rows_out']:,} |
| Final integrated_cities.csv | {s3['rows_out']:,} |

> Row count is preserved throughout all merges (left-join strategy).  
> Unmatched cities appear with NULL values in the corresponding columns.

---

## Notes

- **Fuzzy matching threshold**: {FUZZY_THRESHOLD}/100 (rapidfuzz token_sort_ratio).  
  Cities below this threshold are flagged as unmatched and kept with NULL GeoNames fields.
- **Population resolution**: Wikipedia figures are used where available because they  
  represent the specific cities in the Arab world list. GeoNames population is used as  
  a fallback.
- **Weather coverage**: Only cities successfully fetched by `api_weather.py` have  
  climate statistics. See `logs/pipeline.log` for failed requests.
- **Raw data preserved**: All original JSON responses are stored untouched in  
  `data/raw/weather/`. Hashes are recorded in `data/raw/MANIFEST.csv`.
"""

    INTEGRATION_REPORT.write_text(report, encoding="utf-8")
    log.info("integration_report.md written -> %s", INTEGRATION_REPORT)


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    log.info("=" * 60)
    log.info("integrate.py — START")

    geo_df  = load_geonames()
    wiki_df = load_wikipedia()

    # Merge 1
    m1_df, s1 = merge1_geonames_wikipedia(geo_df, wiki_df)

    # Merge 2
    m2_df, s2 = merge2_attach_weather(m1_df)

    # Merge 3
    final_df, s3 = merge3_final(m2_df)

    # Report
    write_report(s1, s2, s3, final_df)

    log.info("-" * 60)
    log.info("integrate.py — END  |  final rows: %d  |  output: %s",
             len(final_df), INTEGRATED_OUT)
    log.info("=" * 60)
    return final_df


if __name__ == "__main__":
    main()
