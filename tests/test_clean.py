"""Cleaning and city matching (Amira)."""
import pandas as pd
import pytest

from city_match import match_cities, normalize_city
from clean import CleaningLog, clean_geonames, clean_weather, clean_wikipedia
from common import GEONAMES_COLS


def geonames(*rows):
    base = dict.fromkeys(GEONAMES_COLS) | {
        "latitude": "30", "longitude": "31", "feature_code": "PPL", "country_code": "EG",
        "population": "20000", "dem": "50", "admin1_code": "1", "modification_date": "2025-01-01"}
    return pd.DataFrame([base | row for row in rows], columns=GEONAMES_COLS)


def test_geonames_rules_and_reconciliation():
    raw = geonames({"geonameid": "1", "asciiname": "A", "population": "0"},
                   {"geonameid": "2", "asciiname": "B", "dem": "-9999"},
                   {"geonameid": "3", "asciiname": "C", "feature_code": "PPLX"},
                   {"geonameid": "4", "asciiname": "D", "country_code": "FR"},
                   {"geonameid": "5", "asciiname": "E", "latitude": "north"},
                   {"geonameid": "6", "asciiname": "F"}, {"geonameid": "7", "asciiname": "F"})
    book = CleaningLog("geonames")
    df = clean_geonames(raw, book).set_index("geonameid")
    assert list(df.index) == ["1", "2", "6"]
    assert pd.isna(df.loc["1", "population"])                    # 0 -> missing
    assert pd.isna(df.loc["2", "elevation"])                     # -9999 never reaches elevation
    assert df.loc["1", ["elevation", "elevation_source"]].tolist() == [50, "dem"]
    rejected = book.rejected_rows()
    assert len(raw) == len(df) + len(rejected)
    assert rejected["reject_reason"].notna().all()


def test_newest_version_of_a_duplicate_id_is_kept():
    raw = geonames({"geonameid": "1", "asciiname": "Old", "modification_date": "2020-01-01"},
                   {"geonameid": "1", "asciiname": "New", "modification_date": "2025-01-01"})
    assert clean_geonames(raw, CleaningLog("geonames"))["asciiname"].tolist() == ["New"]


def test_wikipedia_rules():
    raw = pd.DataFrame({"wiki_city": ["Cairo", "Cairo", "Paris"],
                        "wiki_country": ["Egypt", "Egypt", "France"], "wiki_population": [0, 5, 9],
                        "population_raw": ["0", "5", "9"], "founding_date_raw": ["", "", ""],
                        "founding_date": ["", "", ""], "founding_footnotes": ["", "", ""]})
    book = CleaningLog("wikipedia")
    df = clean_wikipedia(raw, book)
    assert df["wiki_city"].tolist() == ["Cairo"]
    assert df["wiki_population"].isna().all()
    assert df["weather_file"].tolist() == ["cairo_EG.json"]
    assert len(book.rejected_rows()) == 2


def weather(**changes):
    row = {"date_local": "2025-03-01", "temperature_2m_mean": 20, "temperature_2m_max": 25,
           "temperature_2m_min": 15, "precipitation_sum": 0, "weather_file": "cairo_EG.json",
           "timezone": "Africa/Cairo"}
    return row | changes


@pytest.mark.parametrize("change, reason", [
    ({"temperature_2m_max": 999}, "temperature outside"),
    ({"precipitation_sum": -1}, "rain outside"),
    ({"temperature_2m_min": 30}, "minimum above maximum"),
    ({"date_local": "01/03/2025"}, "invalid date format"),
    ({"date_local": "2024-03-01"}, "outside the date window"),
    ({"timezone": "Egypt/Nowhere"}, "unknown time zone"),
])
def test_bad_weather_is_rejected_with_a_reason(change, reason):
    book = CleaningLog("weather")
    df = clean_weather(pd.DataFrame([weather(date_local="2025-03-02"), weather(**change)]), book)
    assert len(df) == 1
    assert reason in book.rejected_rows()["reject_reason"].iloc[0]


def test_missing_weather_is_kept_and_duplicates_are_rejected():
    raw = pd.DataFrame([weather(temperature_2m_mean=None), weather()])
    book = CleaningLog("weather")
    df = clean_weather(raw, book)
    assert len(df) == 1 and df["temperature_2m_mean"].isna().all()
    assert "duplicate day" in book.rejected_rows()["reject_reason"].iloc[0]


@pytest.mark.parametrize("raw, expected", [
    ("Al-Hufūf", "hufuf"), ("Fès", "fes"), ("Kuwait City", "kuwait"), ("Sana'a", "sanaa")])
def test_normalize_city(raw, expected):
    assert normalize_city(raw) == expected


def match(wiki, geo):
    wiki = pd.DataFrame(wiki, columns=["wiki_city", "country_code"]).assign(wiki_population=2e6)
    geo = pd.DataFrame(geo, columns=["geonameid", "name", "country_code", "alternatenames"])
    return match_cities(wiki, geo.assign(asciiname=geo["name"], feature_code="PPL", population=1e6,
                                        latitude=1.0, longitude=2.0), [])


def test_match_stays_in_the_same_country():
    matches, _ = match([("Tripoli", "LY"), ("Tripoli", "LB")],
                       [("1", "Tripoli", "LB", None), ("2", "Tripoli", "LY", None)])
    assert matches["geonameid"].tolist() == ["2", "1"]


def test_alternate_fuzzy_and_unmatched_cities():
    matches, review = match([("Mecca", "SA"), ("Marrakesh", "SA"), ("Qwzxv", "SA")],
                            [("1", "Makkah", "SA", "Mecca,MKX"), ("2", "Marrakech", "SA", None)])
    assert matches["geonameid"].fillna("none").tolist() == ["1", "2", "none"]
    best = review[review["candidate"] == 1].set_index("wiki_city")["reviewer_note"]
    assert "alternate name" in best["Mecca"]
    assert "check by hand" in best["Marrakesh"]
    assert best["Qwzxv"].startswith("rejected")


def test_one_geonames_city_serves_one_wikipedia_city():
    matches, _ = match([("Fes", "MA"), ("Fess", "MA")], [("1", "Fes", "MA", None)])
    assert matches["geonameid"].notna().sum() == 1
