"""
Unit tests for src/clean.py (member 4 — Cleaning lead).
Run:  python -m pytest tests -q
"""
import logging
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

# keep test runs out of logs/pipeline.log (clean.py only adds handlers if none exist)
logging.getLogger().addHandler(logging.NullHandler())

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import clean  # noqa: E402


# ── name normalisation ────────────────────────────────────────────────────────
@pytest.mark.parametrize("raw, expected", [
    ("Fès", "fes"),
    ("Al-Hufūf", "hufuf"),
    ("Al Hufuf", "hufuf"),
    ("Kuwait City", "kuwait"),
    ("Gaza City", "gaza"),
    ("Ra’s Bayrūt", "ras bayrut"),
    ("  Cairo  ", "cairo"),
    ("Al Ain City", "ain"),
    ("Al Ain", "ain"),
    ("City", "city"),           # a lone "city" is not stripped
    (None, ""),
    (float("nan"), ""),
])
def test_normalize_city(raw, expected):
    assert clean.normalize_city(raw) == expected


# ── population parsing / missing-value rule ───────────────────────────────────
@pytest.mark.parametrize("raw, expected", [
    ("23200000", 23200000.0),
    ("23,200,000[4]", 23200000.0),
    ("1 401 000 [29][30]", 1401000.0),
])
def test_parse_population_numbers(raw, expected):
    assert clean.parse_population(raw) == expected


@pytest.mark.parametrize("raw", ["0", "-5", "n/a", "", None, float("nan")])
def test_parse_population_zero_or_bad_is_missing(raw):
    assert math.isnan(clean.parse_population(raw))


# ── footnotes ─────────────────────────────────────────────────────────────────
def test_split_footnotes():
    assert clean.split_footnotes("7250 BCE[10][11]") == ("7250 BCE", "10;11")
    assert clean.split_footnotes("1923") == ("1923", None)
    assert clean.split_footnotes("") == (None, None)


# ── alternate-name filter ─────────────────────────────────────────────────────
@pytest.mark.parametrize("alias, ok", [
    ("Fez", True), ("Fès", True), ("Makkah al Mukarramah", True),
    ("FEZ", False),        # airport code
    ("Ea", False),         # too short
    ("فاس", False),        # Arabic script
    ("Мекка", False),      # Cyrillic
])
def test_is_usable_alias(alias, ok):
    assert clean.is_usable_alias(alias) is ok


def test_haversine_cairo_alexandria():
    d = clean.haversine_km(30.0626, 31.2497, 31.2001, 29.9187)
    assert 175 < d < 185


# ── fuzzy matching on a tiny fake GeoNames ────────────────────────────────────
@pytest.fixture
def tiny_geo():
    geo = pd.DataFrame([
        # id,  name,          ascii,         alt,                 cc,  fcode,  pop
        ("1", "Fès al Bali", "Fes al Bali", "Fes el Bali",        "MA", "PPL",  156000),
        ("2", "Fes",         "Fes",         "FEZ,Fez,Fès,فاس",    "MA", "PPLA", 1191905),
        ("3", "Tripoli",     "Tripoli",     "Tarabulus,Trablous", "LB", "PPLA", 229398),
        ("4", "Tripoli",     "Tripoli",     "Tarabulus,Oea",      "LY", "PPLC", 1302947),
    ], columns=["geonameid", "name", "asciiname", "alternatenames",
                "country_code", "feature_code", "population"])
    geo["latitude"], geo["longitude"] = 0.0, 0.0
    geo["timezone"], geo["elevation"] = "UTC", 0
    return geo


def test_fez_matches_fes_not_fes_al_bali(tiny_geo):
    book = clean.Book()
    names = clean.explode_alternatenames(tiny_geo, book)
    best = clean.score_candidates("fez", "MA", names, tiny_geo, 3)
    assert best.iloc[0]["geonameid"] == "2"
    assert best.iloc[0]["score"] == 100


def test_matching_stays_inside_country(tiny_geo):
    book = clean.Book()
    names = clean.explode_alternatenames(tiny_geo, book)
    ly = clean.score_candidates("tripoli", "LY", names, tiny_geo, 3)
    lb = clean.score_candidates("tripoli", "LB", names, tiny_geo, 3)
    assert set(ly["geonameid"]) == {"4"}
    assert set(lb["geonameid"]) == {"3"}


def test_no_candidates_for_country(tiny_geo):
    book = clean.Book()
    names = clean.explode_alternatenames(tiny_geo, book)
    assert clean.score_candidates("cairo", "EG", names, tiny_geo, 3).empty


# ── GeoNames cleaning rules on a fake raw file ────────────────────────────────
def _raw_row(gid, name, cc, pop, dem="10", elev="", fcode="PPL", admin1="01", mod="2024-01-01"):
    row = dict.fromkeys(clean.GEONAMES_COLS)
    row.update(geonameid=gid, name=name, asciiname=name, alternatenames=None,
               latitude="30.0", longitude="31.0", feature_class="P",
               feature_code=fcode, country_code=cc, admin1_code=admin1,
               population=pop, elevation=elev or None, dem=dem,
               timezone="Africa/Cairo", modification_date=mod)
    return row


def test_clean_geonames_rules():
    raw = pd.DataFrame([
        _raw_row("1", "Zero Town", "EG", "0"),                       # pop 0 -> NaN
        _raw_row("2", "No Dem", "EG", "50000", dem="-9999"),          # dem sentinel
        _raw_row("3", "Paris", "FR", "2000000"),                      # out of scope
        _raw_row("4", "Old Quarter", "EG", "90000", fcode="PPLX"),   # city section
        _raw_row("5", "Twin", "EG", "19269"),                         # near duplicate
        _raw_row("6", "Twin", "EG", "19269"),
        _raw_row("7", "Elev", "EG", "30000", elev="120", dem="118"),  # has elevation
    ])
    book = clean.Book()
    out = clean.clean_geonames(raw, book)

    assert set(out["geonameid"]) == {"1", "2", "5", "7"}
    # raw rows = clean + rejected
    assert len(raw) == len(out) + book.n_rejected("geonames")
    reasons = set(book.rejected("geonames")["reject_reason"])
    assert {"out_of_scope_not_arab_league_country", "not_a_city_feature_code",
            "near_duplicate_same_name_admin1_population"} <= reasons

    zero = out[out["geonameid"] == "1"].iloc[0]
    assert pd.isna(zero["population"]) and zero["population_missing"]

    nodem = out[out["geonameid"] == "2"].iloc[0]
    assert pd.isna(nodem["dem"]) and pd.isna(nodem["elevation"])

    filled = out[out["geonameid"] == "1"].iloc[0]
    assert filled["elevation"] == 10 and filled["elevation_source"] == "srtm_dem"

    kept = out[out["geonameid"] == "7"].iloc[0]
    assert kept["elevation"] == 120 and kept["elevation_source"] == "geonames_elevation"

    assert "cc2" not in out.columns and "admin4_code" not in out.columns
    # every change was logged
    assert {"G1", "G3", "G4", "G5", "G8", "G11"} <= {c["step"] for c in book.changes}
