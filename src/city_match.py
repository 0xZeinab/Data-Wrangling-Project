"""
city_match.py — one shared Wikipedia -> GeoNames city matcher
Project 13: Arab World Cities Dataset

Used by both api_weather.py (to pick coordinates for the weather request) and
integrate.py (Merge 1), so the two stages can never disagree on which GeoNames
place a Wikipedia city is.

Matching always stays inside the same country and tries, in order:
  1. a known alias (Wikipedia spelling -> GeoNames asciiname)
  2. exact asciiname, then exact name
  3. exact entry in GeoNames' packed alternatenames cell (e.g. "Fez", "Medina")
  4. rapidfuzz token_sort_ratio >= threshold on asciiname
If several rows tie, real populated places (feature codes PPL, PPLA, PPLC ...)
beat "sections of a populated place" (PPLX, e.g. "Fès al Bali" inside Fes),
then the larger population wins.

There is deliberately NO "largest city in the country" fallback: a city that
does not match is returned as unmatched so it is reported, instead of silently
getting another city's coordinates and weather.
"""

import re

import pandas as pd
from rapidfuzz import fuzz, process

FUZZY_THRESHOLD = 80

# Known Wikipedia name -> GeoNames asciiname aliases (same country only)
CITY_ALIASES = {
    "mecca":       "makkah",
    "al ain":      "al ain city",
    "gaza city":   "gaza",
}

# GeoNames feature codes for parts of a city rather than a city
SECTION_CODES = {"PPLX", "PPLH", "PPLQ", "PPLW"}


def normalize_name(s) -> str:
    """Lowercase, strip, collapse whitespace."""
    return re.sub(r"\s+", " ", str(s).strip().lower())


def _best(rows: pd.DataFrame) -> pd.Series:
    """Prefer real populated places, then the largest population."""
    ranked = rows.assign(
        _section=rows["feature_code"].isin(SECTION_CODES),
        _pop=pd.to_numeric(rows["population"], errors="coerce").fillna(0),
    ).sort_values(["_section", "_pop"], ascending=[True, False])
    return ranked.drop(columns=["_section", "_pop"]).iloc[0]


def match_city(wiki_city: str, country_code: str, geo_df: pd.DataFrame,
               threshold: int = FUZZY_THRESHOLD):
    """
    Return (geonames_row, score, match_type) for one Wikipedia city,
    or (None, 0, "unmatched") when nothing in the same country is close enough.
    """
    subset = geo_df[geo_df["country_code"] == country_code]
    if subset.empty:
        return None, 0, "unmatched"

    city = normalize_name(wiki_city)
    ascii_norm = subset["asciiname"].map(normalize_name)

    alias = CITY_ALIASES.get(city)
    if alias:
        hit = subset[ascii_norm == alias]
        if not hit.empty:
            return _best(hit), 100, "alias"

    for col in ("asciiname", "name"):
        hit = subset[subset[col].map(normalize_name) == city]
        if not hit.empty:
            return _best(hit), 100, "exact"

    alt_lists = subset["alternatenames"].fillna("").map(
        lambda cell: {normalize_name(a) for a in cell.split(",") if a})
    hit = subset[alt_lists.map(lambda names: city in names)]
    if not hit.empty:
        return _best(hit), 100, "alternate_name"

    candidates = ascii_norm.tolist()
    best = process.extractOne(city, candidates, scorer=fuzz.token_sort_ratio,
                              score_cutoff=threshold)
    if best is not None:
        _, score, pos = best
        name = candidates[pos]
        return _best(subset[ascii_norm == name]), float(score), "fuzzy"

    return None, 0, "unmatched"
