"""Weather download and integration (Omar)."""
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
import requests

from api_weather import fetch_weather
from common import checked_merge
from integrate import build_cities

CITIES = pd.DataFrame({"weather_file": ["a_EG.json", "b_EG.json"], "latitude": [30.0, 31.0],
                       "longitude": [31.0, 30.0], "timezone": ["Africa/Cairo"] * 2})


@patch("api_weather.time.sleep")
@patch("api_weather.http_session")
def test_one_failed_city_does_not_stop_the_others(factory, sleep, tmp_path):
    session = factory.return_value.__enter__.return_value
    session.get.side_effect = [requests.ConnectionError("down"), MagicMock(content=b'{"raw":  1}')]
    saved = fetch_weather(CITIES, tmp_path)
    assert [f.name for f in saved] == ["b_EG.json"]
    assert saved[0].read_bytes() == b'{"raw":  1}'     # saved exactly as received

    session.get.side_effect = [MagicMock(content=b"{}")]
    assert [f.name for f in fetch_weather(CITIES, tmp_path)] == ["a_EG.json"]   # only the missing one


def test_merge_counts_and_cardinality():
    left, right, stats = pd.DataFrame({"k": [1, 2, 3]}), pd.DataFrame({"k": [3, 4]}), []
    assert len(checked_merge(left, right, "k", "demo", stats, how="inner")) == 1
    assert (stats[0]["matched"], stats[0]["left_only"], stats[0]["right_only"]) == (1, 2, 1)
    with pytest.raises(pd.errors.MergeError):
        checked_merge(left, pd.DataFrame({"k": [1, 1]}), "k", "demo", stats)


def test_merge_counts_on_two_key_columns():
    left = pd.DataFrame({"city": ["Tripoli", "Tripoli"], "country": ["LY", "LB"]})
    stats = []
    checked_merge(left, left.head(1).assign(score=100), ["city", "country"], "demo", stats)
    assert (stats[0]["key"], stats[0]["matched"], stats[0]["left_only"]) == ("city + country", 1, 1)


def test_unmatched_city_is_counted_and_missing_population_is_filled():
    geo = pd.DataFrame({"geonameid": ["1", "9"], "name": ["A", "Z"], "asciiname": ["A", "Z"],
                        "country_code": ["EG", "EG"], "population": [500, 700]})
    wiki = pd.DataFrame({"wiki_city": ["A", "B"], "country_code": ["EG", "EG"], "wiki_rank": [1, 2],
                         "wiki_population": [None, 20.0], "weather_file": ["a", "b"]})
    matches = pd.DataFrame({"geonameid": ["1", None], "score": [100.0, None],
                            "matched_by": ["name", None]})
    stats = []
    cities = build_cities(geo, wiki, matches, pd.DataFrame({"weather_file": ["a"]}),
                          pd.DataFrame({"geonameid": ["1"], "arabic_name": ["ا"]}), stats)
    assert cities["population"].tolist() == [500]
    assert (stats[0]["matched"], stats[0]["left_only"], stats[0]["right_only"]) == (1, 1, 1)
