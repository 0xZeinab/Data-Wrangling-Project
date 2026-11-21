"""
clean.py — Stage 3: Cleaning
Project 13: Arab World Cities Dataset
Owner: Member 4 (Cleaning lead)

What this stage does
--------------------
1. Missing-value policy
   * GeoNames population 0  -> NaN  (0 means "unknown", not "nobody lives here")
   * GeoNames dem -9999     -> NaN  (documented "no data" sentinel)
   * GeoNames elevation     -> filled from the SRTM `dem` column when empty,
                               with `elevation_source` saying where it came from
   * Wikipedia population   -> number parsed from text, footnotes removed,
                               0 / negative / unparseable -> NaN
   * Weather daily values   -> kept as NaN (never invented / interpolated)
   * Columns >90% empty and unused (cc2, admin4_code) and the 100% empty
     Wikipedia `Image` column are dropped.
2. De-duplication
   * exact duplicate rows, duplicate geonameid (keep newest modification_date),
     near-duplicates (same normalised name + country + admin1 + population),
     duplicate Wikipedia cities, duplicate (city, date) weather rows,
     two Wikipedia cities matched to the same GeoNames id.
3. Fuzzy matching (Wikipedia -> GeoNames), ONLY inside the same country
   * names are normalised (accents, apostrophes, "Al-"/"El-" articles, "City")
   * GeoNames `alternatenames` (many names packed in one cell) are exploded so
     "Fez" can match "Fes", "Mecca" -> "Makkah", "Hofuf" -> "Al Hufuf"
   * score = rapidfuzz token_sort_ratio; >=90 accept, 80-89 accept+review, <80 reject
   * every decision and the top-3 candidates go to reports/city_match_review.csv
4. Change log  -> reports/cleaning_changelog.csv  (step, column, rule, rows, examples)
5. Rejected rows -> data/rejected/<source>_rejected.csv  (with reject_reason)
   and raw rows == clean rows + rejected rows is asserted for every source.

Raw files in data/raw are only READ, never modified.

Usage:
    python src/clean.py
"""

from __future__ import annotations

import json
import logging
import math
import re
import sys
import time
import unicodedata
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import yaml
from rapidfuzz import fuzz, process

# ── Paths & config ─────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[1]


def load_config(path: Path = ROOT / "config.yaml") -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


CFG = load_config()
P = {k: ROOT / v for k, v in CFG["paths"].items()}
SRC = {k: ROOT / v for k, v in CFG["sources"].items()}
C = CFG["cleaning"]
ARAB_ISO: dict[str, str] = CFG["arab_iso_codes"]

INTERIM, REJECTED, REPORTS, LOGS = P["interim"], P["rejected"], P["reports"], P["logs"]

OUT = {
    "geonames":        INTERIM / "geonames_clean.csv",
    "geonames_names":  INTERIM / "geonames_names_long.csv",
    "wikipedia":       INTERIM / "wikipedia_clean.csv",
    "weather":         INTERIM / "weather_clean.csv",
    "matches":         INTERIM / "city_matches.csv",
    "match_review":    REPORTS / "city_match_review.csv",
    "changelog":       REPORTS / "cleaning_changelog.csv",
    "missingness":     REPORTS / "missingness_before_after.csv",
    "summary":         REPORTS / "cleaning_summary.md",
}

GEONAMES_COLS = [
    "geonameid", "name", "asciiname", "alternatenames",
    "latitude", "longitude", "feature_class", "feature_code",
    "country_code", "cc2", "admin1_code", "admin2_code",
    "admin3_code", "admin4_code", "population", "elevation",
    "dem", "timezone", "modification_date",
]
WEATHER_VARS = CFG["weather"]["variables"]

# Feature-code priority used to break ties between equally good name matches
# (capital > admin seat > ordinary populated place).
FEATURE_PRIORITY = {"PPLC": 0, "PPLA": 1, "PPLA2": 2, "PPLA3": 3,
                    "PPLA4": 4, "PPL": 5, "PPLL": 6, "STLMT": 7}

# Arabic definite-article spellings that appear in front of English city names
ARTICLES = ("al", "el", "ad", "ar", "as", "ash", "at", "az", "an", "adh", "ath")

# ── Logging (same format as the other stages, UTC timestamps) ──────────────────
for d in (INTERIM, REJECTED, REPORTS, LOGS):
    d.mkdir(parents=True, exist_ok=True)

log = logging.getLogger("clean")
if not logging.getLogger().handlers:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s UTC %(levelname)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
        handlers=[logging.FileHandler(LOGS / "pipeline.log", encoding="utf-8"),
                  logging.StreamHandler(sys.stdout)],
    )
    logging.Formatter.converter = time.gmtime


# ══════════════════════════════════════════════════════════════════════════════
# Pure helpers (unit-tested in tests/test_clean.py)
# ══════════════════════════════════════════════════════════════════════════════
_FOOTNOTE_RE = re.compile(r"\[\s*([^\]]*)\]")
_APOSTROPHES = "'’‘`ʿʾ´"


def strip_accents(s: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(ch))


def normalize_city(s) -> str:
    """Normalise a city name for comparison.

    'Al-Hufūf' -> 'hufuf', 'Fès' -> 'fes', 'Kuwait City' -> 'kuwait',
    "Ra's Bayrut" -> 'ras bayrut'.
    """
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = strip_accents(str(s)).lower()
    s = _FOOTNOTE_RE.sub(" ", s)
    for ch in _APOSTROPHES:
        s = s.replace(ch, "")
    s = re.sub(r"[-_./,()]", " ", s)
    s = re.sub(r"[^a-z0-9 ]", "", s)
    tokens = s.split()
    if len(tokens) > 1 and tokens[0] in ARTICLES:          # leading article
        tokens = tokens[1:]
    if len(tokens) > 1 and tokens[-1] == "city":           # trailing "city"
        tokens = tokens[:-1]
    return " ".join(tokens)


def split_footnotes(s) -> tuple[str | None, str | None]:
    """'7250 BCE[10][11]' -> ('7250 BCE', '10;11').  Empty -> (None, None)."""
    if s is None or (isinstance(s, float) and math.isnan(s)) or str(s).strip() == "":
        return None, None
    s = str(s)
    refs = [r.strip() for r in _FOOTNOTE_RE.findall(s) if r.strip()]
    text = re.sub(r"\s+", " ", _FOOTNOTE_RE.sub("", s)).strip()
    return (text or None), (";".join(refs) or None)


def parse_population(val) -> float:
    """Text -> population number. 0, negative or unparseable -> NaN.

    '23,200,000[4]' -> 23200000.0 ; '0' -> nan ; 'n/a' -> nan
    """
    if val is None or (isinstance(val, float) and math.isnan(val)):
        return float("nan")
    s = _FOOTNOTE_RE.sub("", str(val))
    s = re.sub(r"[,\s ]", "", s)
    try:
        v = float(s)
    except ValueError:
        return float("nan")
    return v if v > 0 else float("nan")


_IATA_RE = re.compile(r"^[A-Z]{3,4}$")


def is_usable_alias(s: str) -> bool:
    """Keep Latin-script alternate names that look like real names.

    Drops airport codes ('FEZ', 'HOF'), very short tokens and non-Latin scripts
    (Arabic/Cyrillic variants cannot be compared with English Wikipedia names).
    """
    s = s.strip()
    if len(s) < 3 or _IATA_RE.match(s):
        return False
    letters = [ch for ch in s if ch.isalpha()]
    if not letters:
        return False
    latin = sum(1 for ch in letters if "LATIN" in unicodedata.name(ch, ""))
    return latin / len(letters) >= 0.9


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    r = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def city_slug(city: str, cc: str) -> str:
    """Same slug rule api_weather.py uses for the raw weather file names."""
    return f"{city.lower().replace(' ', '_')}_{cc}"


# ══════════════════════════════════════════════════════════════════════════════
# Change log + rejected rows bookkeeping
# ══════════════════════════════════════════════════════════════════════════════
def _fmt(v) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "NaN"
    return str(v)


@dataclass
class Book:
    changes: list[dict] = field(default_factory=list)
    rejects: dict[str, list[pd.DataFrame]] = field(default_factory=dict)

    def change(self, step: str, source: str, column: str, rule: str,
               rows_affected: int, before="", after=""):
        self.changes.append({
            "step": step, "source": source, "column": column, "rule": rule,
            "rows_affected": int(rows_affected),
            "before_example": _fmt(before) if before != "" else "",
            "after_example": _fmt(after) if after != "" else "",
        })
        log.info("  [%s] %-11s %-18s %-55s rows=%d",
                 step, source, column, rule[:55], rows_affected)

    def reject(self, source: str, rows: pd.DataFrame, reason: str, step: str):
        if rows.empty:
            return
        r = rows.copy()
        r.insert(0, "reject_reason", reason)
        r.insert(1, "reject_step", step)
        self.rejects.setdefault(source, []).append(r)

    def rejected(self, source: str) -> pd.DataFrame:
        parts = self.rejects.get(source, [])
        return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()

    def n_rejected(self, source: str) -> int:
        return sum(len(p) for p in self.rejects.get(source, []))


# ══════════════════════════════════════════════════════════════════════════════
# GeoNames
# ══════════════════════════════════════════════════════════════════════════════
def load_geonames_raw() -> pd.DataFrame:
    """Read cities15000.txt exactly as published (no header, tab separated)."""
    with zipfile.ZipFile(SRC["geonames_zip"]) as zf, zf.open("cities15000.txt") as f:
        df = pd.read_csv(f, sep="\t", header=None, names=GEONAMES_COLS,
                         dtype=str, keep_default_na=False, na_values=[""],
                         quoting=3, encoding="utf-8")
    log.info("GeoNames raw rows: %d", len(df))
    return df


def clean_geonames(raw: pd.DataFrame, book: Book) -> pd.DataFrame:
    S = "geonames"
    df = raw.copy()

    # G1 scope: keep Arab League countries only (rest saved, not deleted)
    arab = set(ARAB_ISO.values())
    out = ~df["country_code"].isin(arab)
    book.reject(S, df[out], "out_of_scope_not_arab_league_country", "G1")
    book.change("G1", S, "country_code", "keep the 22 Arab League ISO codes; others -> rejected",
                out.sum(), df.loc[out, "country_code"].iloc[0] if out.any() else "",
                "rejected")
    df = df[~out].copy()

    # G2 types: numeric conversion; rows without valid coordinates are rejected
    for col in ["latitude", "longitude", "population", "elevation", "dem"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    bad = df["latitude"].isna() | df["longitude"].isna()
    book.reject(S, df[bad], "invalid_coordinates", "G2")
    book.change("G2", S, "latitude/longitude", "text -> float; unparseable coordinates -> rejected",
                bad.sum())
    df = df[~bad].copy()

    # G3 population 0 -> NaN  (0 is a placeholder for "unknown")
    zero = df["population"] == 0
    zero_global = (pd.to_numeric(raw["population"], errors="coerce") == 0).sum()
    ex = df.loc[zero, "name"].iloc[0] if zero.any() else ""
    df.loc[zero, "population"] = float("nan")
    df["population_missing"] = df["population"].isna()
    book.change("G3", S, "population",
                f"population 0 -> NaN (missing). {zero_global} such rows in full file, "
                f"{zero.sum()} inside Arab subset",
                zero.sum(), f"{ex}: 0" if ex else "0", "NaN")

    # G4 dem sentinel -9999 -> NaN
    sent = df["dem"] == C["dem_sentinel"]
    ex = df.loc[sent, "name"].iloc[0] if sent.any() else ""
    df.loc[sent, "dem"] = float("nan")
    book.change("G4", S, "dem", f"sentinel {C['dem_sentinel']} -> NaN", sent.sum(),
                f"{ex}: {C['dem_sentinel']}" if ex else C["dem_sentinel"], "NaN")

    # G5 elevation: fill from SRTM dem, remember the source of every value
    df["elevation_source"] = pd.Series(pd.NA, index=df.index, dtype="object")
    df.loc[df["elevation"].notna(), "elevation_source"] = "geonames_elevation"
    fill = df["elevation"].isna() & df["dem"].notna()
    ex_row = df[fill].iloc[0] if fill.any() else None
    df.loc[fill, "elevation"] = df.loc[fill, "dem"]
    df.loc[fill, "elevation_source"] = "srtm_dem"
    book.change("G5", S, "elevation",
                "empty elevation filled from dem (SRTM); elevation_source column added",
                fill.sum(),
                f"{ex_row['name']}: elevation=NaN dem={ex_row['dem']:.0f}" if ex_row is not None else "",
                f"elevation={ex_row['dem']:.0f} (srtm_dem)" if ex_row is not None else "")

    # G6 drop columns that are >90% empty and unused downstream
    drop = [c for c in C["drop_mostly_empty_cols"] if c in df.columns]
    for c in drop:
        book.change("G6", S, c, f"column dropped: {df[c].isna().mean():.1%} empty and unused",
                    len(df))
    df = df.drop(columns=drop)

    # G7 whitespace trimming in text columns
    for c in ["name", "asciiname", "timezone"]:
        stripped = df[c].str.strip()
        n = (stripped != df[c]).sum()
        df[c] = stripped
        book.change("G7", S, c, "trim leading/trailing whitespace", n)

    # G8 non-city features (sections of a city, destroyed/abandoned places)
    nc = df["feature_code"].isin(C["non_city_feature_codes"])
    ex = df[nc].sort_values("population", ascending=False)
    book.reject(S, df[nc], "not_a_city_feature_code", "G8")
    book.change("G8", S, "feature_code",
                f"feature codes {C['non_city_feature_codes']} are city sections / "
                "destroyed places, not cities -> rejected",
                nc.sum(),
                f"{ex.iloc[0]['name']} ({ex.iloc[0]['feature_code']})" if nc.any() else "",
                "rejected")
    df = df[~nc].copy()

    # G9 exact duplicate rows
    dup = df.duplicated(keep="first")
    book.reject(S, df[dup], "exact_duplicate_row", "G9")
    book.change("G9", S, "*", "exact duplicate rows -> rejected", dup.sum())
    df = df[~dup]

    # G10 duplicate geonameid -> keep most recently modified
    df = df.sort_values(["geonameid", "modification_date"], ascending=[True, False])
    dup = df.duplicated("geonameid", keep="first")
    book.reject(S, df[dup], "duplicate_geonameid_older_version", "G10")
    book.change("G10", S, "geonameid", "duplicate id -> keep newest modification_date", dup.sum())
    df = df[~dup]

    # G11 near-duplicates: same place listed twice under two ids
    df["name_norm"] = df["asciiname"].map(normalize_city)
    key = ["name_norm", "country_code", "admin1_code", "population"]
    df = df.sort_values("geonameid", key=lambda s: s.astype(int))
    dup = df.duplicated(key, keep="first") & df["population"].notna()
    ex = df[dup].iloc[0] if dup.any() else None
    book.reject(S, df[dup], "near_duplicate_same_name_admin1_population", "G11")
    book.change("G11", S, "name+country+admin1+population",
                "same normalised name, country, admin1 and identical population -> keep lowest id",
                dup.sum(),
                f"{ex['asciiname']} id={ex['geonameid']} pop={ex['population']:.0f}" if ex is not None else "",
                "rejected" if ex is not None else "")
    df = df[~dup].copy()

    df["population"] = df["population"].astype("Int64")
    log.info("GeoNames clean rows: %d", len(df))
    return df.reset_index(drop=True)


def explode_alternatenames(geo: pd.DataFrame, book: Book) -> pd.DataFrame:
    """One row per (geonameid, name variant).  Fixes the 'many names in one cell' defect."""
    base = pd.concat([
        geo[["geonameid", "country_code", "name"]].rename(columns={"name": "variant"})
           .assign(variant_source="name"),
        geo[["geonameid", "country_code", "asciiname"]].rename(columns={"asciiname": "variant"})
           .assign(variant_source="asciiname"),
    ])
    alt = geo[["geonameid", "country_code", "alternatenames"]].dropna(subset=["alternatenames"])
    alt = alt.assign(variant=alt["alternatenames"].str.split(",")).explode("variant")
    alt["variant"] = alt["variant"].str.strip()
    n_all = len(alt)
    alt = alt[alt["variant"].map(is_usable_alias)]
    alt = alt.drop(columns="alternatenames").assign(variant_source="alternatenames")

    long = pd.concat([base, alt], ignore_index=True)
    long["variant_norm"] = long["variant"].map(normalize_city)
    long = long[long["variant_norm"] != ""]
    long = long.drop_duplicates(["geonameid", "variant_norm"]).reset_index(drop=True)
    book.change("M0", "geonames", "alternatenames",
                "comma-packed cell exploded to one row per name; non-Latin, airport codes "
                f"and <3-char aliases dropped ({n_all - (alt.shape[0])} of {n_all} aliases)",
                len(long), "Fes: 'FEZ,Fes,Fez,Fès,fas,...'", "rows: fes | fez | fas")
    return long


# ══════════════════════════════════════════════════════════════════════════════
# Wikipedia
# ══════════════════════════════════════════════════════════════════════════════
def clean_wikipedia(book: Book) -> tuple[pd.DataFrame, int]:
    S = "wikipedia"
    raw = pd.read_csv(SRC["wikipedia_csv"], dtype=str, encoding="utf-8-sig",
                      keep_default_na=False, na_values=[""])
    n_raw = len(raw)
    log.info("Wikipedia raw rows: %d", n_raw)
    df = raw.copy()
    df.columns = [c.strip() for c in df.columns]

    # W1 drop 100%-empty Image column
    if "Image" in df and df["Image"].isna().all():
        df = df.drop(columns="Image")
        book.change("W1", S, "Image", "column dropped: 100% empty", n_raw)

    # W2 trim whitespace
    for c in ["Country", "City", "Population", "Founding date"]:
        s = df[c].str.strip()
        book.change("W2", S, c, "trim whitespace", int((s != df[c]).sum()))
        df[c] = s

    # W3 population: separate number from footnotes, 0/invalid -> NaN
    df["wiki_population"] = df["Population"].map(parse_population)
    bad = df["wiki_population"].isna()
    book.change("W3", S, "Population",
                "remove [n] footnotes and thousands separators -> number; 0/invalid -> NaN",
                len(df), df["Population"].iloc[0], f"{df['wiki_population'].iloc[0]:.0f}")
    book.change("W3b", S, "Population", "population missing after parsing (kept as NaN)",
                bad.sum())

    # W4 founding date: text and footnote numbers in separate columns
    sp = df["Founding date"].map(split_footnotes)
    df["founding_date"] = sp.str[0]
    df["founding_date_refs"] = sp.str[1]
    has = df["founding_date_refs"].notna()
    ex = df[has].iloc[0] if has.any() else None
    book.change("W4", S, "Founding date", "footnote markers [n] moved to founding_date_refs",
                has.sum(), ex["Founding date"] if ex is not None else "",
                f"{ex['founding_date']} | refs={ex['founding_date_refs']}" if ex is not None else "")

    # W5 country -> ISO code; unknown countries rejected
    df["country_code"] = df["Country"].map(ARAB_ISO)
    bad = df["country_code"].isna() | df["City"].isna()
    book.reject(S, df[bad], "unknown_country_or_missing_city", "W5")
    book.change("W5", S, "Country", "map country name -> ISO code; unknown/missing city -> rejected",
                bad.sum())
    df = df[~bad].copy()

    # W6 duplicates (same normalised city in same country) -> keep best rank
    df["rank"] = pd.to_numeric(df["Rank"], errors="coerce")
    df["city_norm"] = df["City"].map(normalize_city)
    df = df.sort_values("rank")
    dup = df.duplicated(["city_norm", "country_code"], keep="first")
    book.reject(S, df[dup], "duplicate_city_in_country", "W6")
    book.change("W6", S, "City+Country", "duplicate city within country -> keep best rank",
                dup.sum())
    df = df[~dup].copy()

    df["population_definition"] = "as published (mix of city proper / metro, see source)"
    out = df[["rank", "City", "Country", "country_code", "city_norm",
              "wiki_population", "Population", "founding_date", "founding_date_refs",
              "population_definition"]].rename(columns={
                  "City": "wiki_city", "Country": "wiki_country",
                  "Population": "wiki_population_raw"})
    out["wiki_population"] = out["wiki_population"].astype("Int64")
    return out.reset_index(drop=True), n_raw


# ══════════════════════════════════════════════════════════════════════════════
# Weather (raw JSON, parallel lists)
# ══════════════════════════════════════════════════════════════════════════════
def clean_weather(book: Book) -> tuple[pd.DataFrame, int, pd.DataFrame]:
    S = "weather"
    frames, meta = [], []
    for fp in sorted(SRC_WEATHER_DIR().glob("*.json")):
        with open(fp, encoding="utf-8") as fh:
            data = json.load(fh)
        daily = data.get("daily", {})
        lens = {k: len(v) for k, v in daily.items()}
        frame = pd.DataFrame({k: pd.Series(v) for k, v in daily.items()})
        frame.insert(0, "weather_file", fp.name)
        if len(set(lens.values())) > 1:          # parallel lists out of sync
            book.reject(S, frame, "parallel_lists_different_lengths", "WX0")
            continue
        frames.append(frame)
        meta.append({"weather_file": fp.name,
                     "api_latitude": data.get("latitude"),
                     "api_longitude": data.get("longitude"),
                     "api_timezone": data.get("timezone"),
                     "api_utc_offset_seconds": data.get("utc_offset_seconds"),
                     "api_grid_elevation": data.get("elevation")})
    df = pd.concat(frames, ignore_index=True).rename(columns={"time": "date_local"})
    n_raw = len(df) + book.n_rejected(S)
    log.info("Weather raw daily rows: %d from %d files", n_raw, len(meta))

    # WX1 dates: explicit ISO format; invalid -> rejected
    parsed = pd.to_datetime(df["date_local"], format="%Y-%m-%d", errors="coerce")
    bad = parsed.isna()
    book.reject(S, df[bad], "invalid_date", "WX1")
    book.change("WX1", S, "time", "parse with explicit format %Y-%m-%d; invalid -> rejected",
                bad.sum())
    df = df[~bad].copy()
    df["date_local"] = parsed[~bad].dt.strftime("%Y-%m-%d")

    # WX2 duplicate (file, date)
    dup = df.duplicated(["weather_file", "date_local"], keep="first")
    book.reject(S, df[dup], "duplicate_city_date", "WX2")
    book.change("WX2", S, "weather_file+date", "duplicate day for the same city -> rejected",
                dup.sum())
    df = df[~dup].copy()

    # WX3 missing values: count, keep NaN
    for v in WEATHER_VARS:
        df[v] = pd.to_numeric(df[v], errors="coerce")
        book.change("WX3", S, v, "missing daily value kept as NaN (not interpolated)",
                    int(df[v].isna().sum()))

    # WX4 physically impossible values -> rejected
    temps = [v for v in WEATHER_VARS if v.startswith("temperature")]
    out_t = df[temps].lt(C["temp_min_c"]).any(axis=1) | df[temps].gt(C["temp_max_c"]).any(axis=1)
    out_p = (df["precipitation_sum"].lt(C["precip_min_mm"])
             | df["precipitation_sum"].gt(C["precip_max_mm"]))
    book.reject(S, df[out_t], "temperature_out_of_range", "WX4")
    book.reject(S, df[out_p & ~out_t], "precipitation_out_of_range", "WX4")
    book.change("WX4", S, "temperature_*/precipitation_sum",
                f"outside [{C['temp_min_c']},{C['temp_max_c']}] C or "
                f"[{C['precip_min_mm']},{C['precip_max_mm']}] mm -> rejected",
                int((out_t | out_p).sum()))
    df = df[~(out_t | out_p)].copy()

    # WX5 internal consistency: min <= max
    inc = df["temperature_2m_min"] > df["temperature_2m_max"]
    book.reject(S, df[inc], "temp_min_greater_than_max", "WX5")
    book.change("WX5", S, "temperature_2m_min/max", "min > max on the same day -> rejected",
                inc.sum())
    df = df[~inc].copy()

    meta_df = pd.DataFrame(meta)
    df = df.merge(meta_df[["weather_file", "api_timezone"]], on="weather_file", how="left")
    return df.reset_index(drop=True), n_raw, meta_df


def SRC_WEATHER_DIR() -> Path:
    return P["weather_raw"]


# ══════════════════════════════════════════════════════════════════════════════
# Fuzzy matching  Wikipedia -> GeoNames  (within the same country)
# ══════════════════════════════════════════════════════════════════════════════
def score_candidates(city_norm: str, cc: str, names_long: pd.DataFrame,
                     geo: pd.DataFrame, top_n: int) -> pd.DataFrame:
    """Best score per GeoNames id inside country `cc`, sorted best first."""
    pool = names_long[names_long["country_code"] == cc]
    if pool.empty:
        return pd.DataFrame()
    scores = process.cdist([city_norm], pool["variant_norm"].tolist(),
                           scorer=fuzz.token_sort_ratio)[0]
    pool = pool.assign(score=scores)
    best = (pool.sort_values("score", ascending=False)
                .drop_duplicates("geonameid")
                .merge(geo[["geonameid", "name", "asciiname", "feature_code", "population",
                            "latitude", "longitude", "timezone", "elevation"]],
                       on="geonameid", how="left"))
    best["fprio"] = best["feature_code"].map(FEATURE_PRIORITY).fillna(9)
    best["pop_sort"] = best["population"].astype("float").fillna(0)
    best = best.sort_values(["score", "fprio", "pop_sort"],
                            ascending=[False, True, False])
    return best.head(top_n).reset_index(drop=True)


def match_cities(wiki: pd.DataFrame, geo: pd.DataFrame, names_long: pd.DataFrame,
                 book: Book) -> tuple[pd.DataFrame, pd.DataFrame]:
    S = "wikipedia"
    acc, rev = C["auto_accept_score"], C["review_score"]
    overrides = {k: str(v) for k, v in (C.get("manual_overrides") or {}).items()}
    # "asciiname only" candidate list = what you get WITHOUT exploding alternatenames
    asc_only = geo[["geonameid", "country_code", "asciiname"]].rename(
        columns={"asciiname": "variant"}).assign(variant_source="asciiname")
    asc_only["variant_norm"] = asc_only["variant"].map(normalize_city)

    review_rows, chosen = [], []
    for _, w in wiki.iterrows():
        cands = score_candidates(w["city_norm"], w["country_code"], names_long, geo,
                                 C["top_n_candidates"])
        # what the old approach (asciiname only) would have picked — for comparison
        old = score_candidates(w["city_norm"], w["country_code"], asc_only, geo, 1)
        old_pick = old.iloc[0]["name"] if not old.empty else ""
        old_score = round(float(old.iloc[0]["score"]), 1) if not old.empty else 0.0

        okey = f"{w['wiki_city']}|{w['country_code']}"
        if okey in overrides:
            gid = overrides[okey]
            g = geo[geo["geonameid"] == gid]
            pick = g.assign(score=100.0, variant="manual override",
                            variant_source="manual").iloc[0] if not g.empty else None
            status = "manual_override"
        elif cands.empty:
            pick, status = None, "rejected_no_candidates_in_country"
        else:
            pick = cands.iloc[0]
            s = pick["score"]
            status = ("auto_accept" if s >= acc else
                      "accept_needs_review" if s >= rev else
                      "rejected_below_threshold")

        for k, c in cands.iterrows():
            review_rows.append({
                "wiki_rank": w["rank"], "wiki_city": w["wiki_city"],
                "country_code": w["country_code"], "city_norm": w["city_norm"],
                "candidate_rank": k + 1, "geonameid": c["geonameid"],
                "geo_name": c["name"], "matched_variant": c["variant"],
                "variant_source": c["variant_source"], "score": round(float(c["score"]), 1),
                "feature_code": c["feature_code"], "geo_population": c["population"],
                "is_chosen": bool(pick is not None and status.startswith(("auto", "accept", "manual"))
                                  and c["geonameid"] == pick["geonameid"]),
                "match_status": status if k == 0 else "",
                "asciiname_only_pick": old_pick if k == 0 else "",
                "asciiname_only_score": old_score if k == 0 else None,
                "reviewer_note": "",
            })

        if pick is not None and not status.startswith("rejected"):
            chosen.append({
                "wiki_rank": w["rank"], "wiki_city": w["wiki_city"],
                "country_code": w["country_code"], "geonameid": pick["geonameid"],
                "geo_name": pick["name"], "matched_variant": pick["variant"],
                "variant_source": pick["variant_source"],
                "match_score": round(float(pick["score"]), 1), "match_status": status,
            })
        else:
            book.reject(S, wiki[wiki["rank"] == w["rank"]].assign(match_status=status),
                        status, "M1")

    review = pd.DataFrame(review_rows)
    matches = pd.DataFrame(chosen)

    # M2 cardinality: one GeoNames id may belong to only one Wikipedia city
    matches = matches.sort_values("match_score", ascending=False)
    dup = matches.duplicated("geonameid", keep="first")
    if dup.any():
        lost = wiki[wiki["rank"].isin(matches.loc[dup, "wiki_rank"])]
        book.reject(S, lost, "duplicate_geonameid_match", "M2")
    book.change("M2", S, "geonameid", "two Wikipedia cities -> same GeoNames id: keep higher score",
                dup.sum())
    matches = matches[~dup].sort_values("wiki_rank").reset_index(drop=True)

    n_auto = (matches["match_status"] == "auto_accept").sum()
    n_rev = (matches["match_status"] == "accept_needs_review").sum()
    n_rej = len(wiki) - len(matches)
    top = review[review["candidate_rank"] == 1]
    changed = top[(top["asciiname_only_pick"] != top["geo_name"])
                  | (top["asciiname_only_score"] < acc)]
    ex = changed.iloc[0] if not changed.empty else None
    book.change("M1", S, "City",
                f"within-country fuzzy match on name+alternatenames: auto>={acc}, review>={rev}; "
                f"auto={n_auto}, review={n_rev}, rejected={n_rej}",
                len(matches),
                f"{ex['wiki_city']} -> {ex['asciiname_only_pick']} "
                f"({ex['asciiname_only_score']:.0f}, asciiname only)" if ex is not None else "",
                f"{ex['geo_name']} via '{ex['matched_variant']}' ({ex['score']:.0f})" if ex is not None else "")
    log.info("Matching: auto=%d review=%d rejected=%d", n_auto, n_rev, n_rej)
    return matches, review


def check_weather_locations(matches: pd.DataFrame, geo: pd.DataFrame,
                            wx_meta: pd.DataFrame, book: Book) -> pd.DataFrame:
    """Was the weather downloaded at the right place?  Distance matched city <-> API point."""
    m = matches.merge(geo[["geonameid", "latitude", "longitude"]], on="geonameid", how="left")
    m["weather_file"] = [f"{city_slug(c, cc)}.json" for c, cc in zip(m["wiki_city"], m["country_code"])]
    m = m.merge(wx_meta, on="weather_file", how="left")
    m["weather_distance_km"] = [
        round(haversine_km(a, b, c, d), 1) if pd.notna(c) else float("nan")
        for a, b, c, d in zip(m["latitude"], m["longitude"], m["api_latitude"], m["api_longitude"])]
    tol = C["weather_location_tolerance_km"]
    m["weather_location_ok"] = m["weather_distance_km"] <= tol
    bad = m[~m["weather_location_ok"]]
    ex = bad.iloc[0] if not bad.empty else None
    book.change("M3", "weather", "latitude/longitude",
                f"weather API point more than {tol} km from the matched city -> flagged "
                "weather_location_ok=False (needs re-fetch by API lead)",
                len(bad),
                f"{ex['wiki_city']}: fetched at {ex['api_latitude']:.2f},{ex['api_longitude']:.2f}" if ex is not None else "",
                f"{ex['weather_distance_km']:.0f} km away" if ex is not None else "")
    for _, r in bad.iterrows():
        log.warning("Weather for %s (%s) fetched %.0f km from the city — re-fetch needed",
                    r["wiki_city"], r["country_code"], r["weather_distance_km"])
    return m


# ══════════════════════════════════════════════════════════════════════════════
# Missingness before/after (data for common figure 1)
# ══════════════════════════════════════════════════════════════════════════════
def missingness(before: pd.DataFrame, after: pd.DataFrame, source: str,
                zero_as_missing: tuple[str, ...] = ()) -> pd.DataFrame:
    rows = []
    for col in before.columns:
        b = before[col].isna().mean() * 100
        a = after[col].isna().mean() * 100 if col in after.columns else float("nan")
        rows.append({"source": source, "column": col,
                     "missing_pct_before": round(b, 2),
                     "missing_pct_after": round(a, 2) if not math.isnan(a) else None,
                     "note": "column dropped" if col not in after.columns else ""})
    # hidden missing: zeros that really mean "unknown"
    for col in zero_as_missing:
        z = (pd.to_numeric(before[col], errors="coerce") == 0).mean() * 100
        rows.append({"source": source, "column": f"{col} (zeros=unknown)",
                     "missing_pct_before": round(z, 2),
                     "missing_pct_after": round(after[col].isna().mean() * 100, 2),
                     "note": "0 counted as hidden missing"})
    return pd.DataFrame(rows)


# ══════════════════════════════════════════════════════════════════════════════
# Summary report
# ══════════════════════════════════════════════════════════════════════════════
def write_summary(recon: list[dict], matches: pd.DataFrame, review: pd.DataFrame,
                  wxcheck: pd.DataFrame, book: Book):
    rec = "\n".join(f"| {r['source']} | {r['raw']:,} | {r['clean']:,} | {r['rejected']:,} | "
                    f"{'OK' if r['raw'] == r['clean'] + r['rejected'] else 'MISMATCH'} |"
                    for r in recon)
    reasons = []
    for src, parts in book.rejects.items():
        for reason, n in pd.concat(parts)["reject_reason"].value_counts().items():
            reasons.append(f"| {src} | {reason} | {n:,} |")
    rv = review[review["candidate_rank"] == 1]
    acc = C["auto_accept_score"]
    improved = rv[(rv["asciiname_only_pick"] != rv["geo_name"])
                  | (rv["asciiname_only_score"] < acc)]
    imp = "\n".join(f"| {r.wiki_city} | {r.asciiname_only_pick} ({r.asciiname_only_score:.0f}) | "
                    f"{r.geo_name} via '{r.matched_variant}' ({r.score:.0f}) |"
                    for r in improved.itertuples()) or "| — | — | — |"
    flag = matches[matches["match_status"] != "auto_accept"]
    flg = "\n".join(f"| {r.wiki_city} | {r.country_code} | {r.geo_name} | {r.match_score:.0f} | "
                    f"{r.match_status} |" for r in flag.itertuples()) or "| — | — | — | — | none |"
    bad = wxcheck[~wxcheck["weather_location_ok"]]
    wx = "\n".join(f"| {r.wiki_city} | {r.weather_file} | {r.api_latitude:.3f}, {r.api_longitude:.3f} | "
                   f"{r.latitude:.3f}, {r.longitude:.3f} | {r.weather_distance_km:.0f} |"
                   for r in bad.itertuples()) or "| — | — | — | — | — |"

    md = f"""# Cleaning Summary — Arab World Cities

Generated automatically by `src/clean.py` (owner: member 4). Do not edit by hand.

## Missing-value policy

| Source | Column | Rule | Why |
|---|---|---|---|
| GeoNames | population | `0` -> NaN, `population_missing` flag | A city in a 15 000+ file cannot have 0 people; 0 is GeoNames' placeholder for "unknown". Treating it as a number would pull averages down and break the "population > 0" check. |
| GeoNames | dem | `-9999` -> NaN | Documented "no data" sentinel. |
| GeoNames | elevation | empty -> value of `dem` (SRTM), `elevation_source` column | `elevation` is almost always empty in the Arab subset; `dem` is a real measured surface height for the same point. The source column keeps it traceable. |
| GeoNames | cc2, admin4_code | dropped | >90% empty and not used anywhere. |
| Wikipedia | Population | footnotes and separators removed; 0/invalid -> NaN | Text like `23,200,000[4]` is not a number. |
| Wikipedia | Image | dropped | 100% empty. |
| Weather | daily values | kept as NaN | We never invent weather; monthly averages skip NaN. |

Population is never imputed: a missing population stays missing.

## Fuzzy matching (Wikipedia -> GeoNames)

* Only candidates **in the same country** are compared (e.g. Tripoli LY vs Tripoli LB).
* Names are normalised: accents removed, apostrophes removed, leading `Al-/El-` and trailing `City` removed.
* Candidates include GeoNames `name`, `asciiname` **and every Latin `alternatenames` entry** (exploded to `data/interim/geonames_names_long.csv`).
* Score: rapidfuzz `token_sort_ratio`. **>= {C['auto_accept_score']} auto-accept, {C['review_score']}–{C['auto_accept_score'] - 1} accept + review, < {C['review_score']} reject.**
* Ties: capital > admin seat > ordinary place, then larger population.
* Full decision list with top-{C['top_n_candidates']} candidates: `reports/city_match_review.csv`.

Matches accepted: **{len(matches)}** (auto {int((matches.match_status == 'auto_accept').sum())}, needs review {int((matches.match_status == 'accept_needs_review').sum())}, manual {int((matches.match_status == 'manual_override').sum())}).

### Matches that are not automatic

| Wikipedia city | Country | GeoNames | Score | Status |
|---|---|---|---:|---|
{flg}

### Cities that needed alternatenames

Without the exploded alternate names these cities would get a wrong candidate or a score
below the auto-accept line ({acc}).

| Wikipedia city | asciiname-only pick (score) | Our pick |
|---|---|---|
{imp}

## Weather fetched at the wrong place

Weather files whose API point is more than {C['weather_location_tolerance_km']} km from the matched city.
These must be re-fetched by the API lead with the coordinates from `data/interim/city_matches.csv`.

| City | File | API point | Matched city | Distance km |
|---|---|---|---|---:|
{wx}

## Row reconciliation (raw = clean + rejected)

| Source | Raw rows | Clean rows | Rejected rows | Check |
|---|---:|---:|---:|---|
{rec}

## Rejected rows by reason

| Source | Reason | Rows |
|---|---|---:|
{chr(10).join(reasons)}

Every rejected row is saved in `data/rejected/` with `reject_reason` and `reject_step`
(the step id matches `reports/cleaning_changelog.csv`).
"""
    OUT["summary"].write_text(md, encoding="utf-8")


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════
def main() -> dict:
    log.info("=" * 60)
    log.info("clean.py — START")
    book = Book()

    # GeoNames
    geo_raw = load_geonames_raw()
    geo = clean_geonames(geo_raw, book)
    names_long = explode_alternatenames(geo, book)

    # Wikipedia
    wiki, wiki_raw_n = clean_wikipedia(book)
    wiki_before = pd.read_csv(SRC["wikipedia_csv"], dtype=str, encoding="utf-8-sig",
                              keep_default_na=False, na_values=[""])

    # Weather
    wx, wx_raw_n, wx_meta = clean_weather(book)

    # Matching
    matches, review = match_cities(wiki, geo, names_long, book)
    wxcheck = check_weather_locations(matches, geo, wx_meta, book)
    matches = matches.merge(
        wxcheck[["geonameid", "weather_file", "weather_distance_km", "weather_location_ok"]],
        on="geonameid", how="left")

    # Save interim outputs
    geo.drop(columns=["name_norm"]).to_csv(OUT["geonames"], index=False, encoding="utf-8")
    names_long.to_csv(OUT["geonames_names"], index=False, encoding="utf-8")
    wiki.to_csv(OUT["wikipedia"], index=False, encoding="utf-8")
    wx.to_csv(OUT["weather"], index=False, encoding="utf-8")
    matches.to_csv(OUT["matches"], index=False, encoding="utf-8")
    review.to_csv(OUT["match_review"], index=False, encoding="utf-8")

    # Save rejected rows (out-of-scope GeoNames rows are many -> gzip)
    for src in ("geonames", "wikipedia", "weather"):
        rej = book.rejected(src)
        if src == "geonames" and not rej.empty:
            scope = rej["reject_reason"] == "out_of_scope_not_arab_league_country"
            rej[scope].to_csv(REJECTED / "geonames_out_of_scope.csv.gz", index=False,
                              compression="gzip", encoding="utf-8")
            rej[~scope].to_csv(REJECTED / "geonames_rejected.csv", index=False, encoding="utf-8")
        else:
            cols = rej.columns if not rej.empty else ["reject_reason", "reject_step"]
            rej.reindex(columns=cols).to_csv(REJECTED / f"{src}_rejected.csv",
                                             index=False, encoding="utf-8")

    # Reconciliation: raw = clean + rejected   (Wikipedia: clean = matched cities)
    recon = [
        {"source": "geonames", "raw": len(geo_raw), "clean": len(geo),
         "rejected": book.n_rejected("geonames")},
        {"source": "wikipedia", "raw": wiki_raw_n, "clean": len(matches),
         "rejected": book.n_rejected("wikipedia")},
        {"source": "weather", "raw": wx_raw_n, "clean": len(wx),
         "rejected": book.n_rejected("weather")},
    ]
    for r in recon:
        ok = r["raw"] == r["clean"] + r["rejected"]
        log.info("RECONCILE %-9s raw=%d clean=%d rejected=%d -> %s",
                 r["source"], r["raw"], r["clean"], r["rejected"], "OK" if ok else "MISMATCH")
        assert ok, f"row reconciliation failed for {r['source']}"

    # Missingness before/after (input for the common 'missing values' figure)
    geo_before = geo_raw[geo_raw["country_code"].isin(set(ARAB_ISO.values()))]
    miss = pd.concat([
        missingness(geo_before, geo, "geonames", zero_as_missing=("population",)),
        missingness(wiki_before.rename(columns={
                        "Rank": "rank", "City": "wiki_city", "Country": "wiki_country",
                        "Population": "wiki_population", "Founding date": "founding_date"}),
                    wiki, "wikipedia"),
        missingness(pd.concat([wx, book.rejected("weather").reindex(columns=wx.columns)]),
                    wx, "weather"),
    ], ignore_index=True)
    miss.to_csv(OUT["missingness"], index=False, encoding="utf-8")

    pd.DataFrame(book.changes).to_csv(OUT["changelog"], index=False, encoding="utf-8")
    write_summary(recon, matches, review, wxcheck, book)

    log.info("clean.py — END  geonames=%d  wiki_matched=%d  weather_rows=%d",
             len(geo), len(matches), len(wx))
    log.info("=" * 60)
    return {"recon": recon, "matches": matches}


if __name__ == "__main__":
    main()
