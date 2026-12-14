"""Scraper and Arabic text (Amr)."""
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest

from arabic_aliases import arabic_names, normalize_arabic_name
from common import WIKIPEDIA_HTML
from wikipedia_scraping import download_page, extract_cities, parse_population


def test_saved_page_gives_46_cities():
    cities = extract_cities().set_index("wiki_city")
    assert len(cities) == 46
    assert cities["wiki_country"].nunique() == 20
    assert cities.loc["Cairo", "population_raw"] == "23,200,000"
    assert cities.loc["Cairo", "wiki_population"] == 23_200_000


@pytest.mark.parametrize("raw, expected", [
    ("1,234,567 (2020 census)[4][7]", (1_234_567, 2020, "[4] [7]")),
    ("950000[a]", (950_000, None, "[a]")),
    ("—[2]", (None, None, "[2]")),
])
def test_number_year_and_footnotes_are_separated(raw, expected):
    assert parse_population(raw) == expected


def test_unknown_population_format_is_not_guessed():
    with pytest.raises(ValueError):
        parse_population("1.2 to 1.5 million")


def fake_session(factory, *replies):
    session = factory.return_value.__enter__.return_value
    session.get.side_effect = replies
    return session


@patch("wikipedia_scraping.time.sleep")
@patch("wikipedia_scraping.http_session")
def test_download_checks_robots_waits_and_caches(factory, sleep, tmp_path):
    page = tmp_path / "page.html"
    session = fake_session(factory, MagicMock(text="User-agent: *\nDisallow:\nCrawl-delay: 2"),
                           MagicMock(content=WIKIPEDIA_HTML.read_bytes()))
    assert download_page(page, "course@example.org") is True
    assert download_page(page, None) is False          # cached: no second request
    assert session.get.call_count == 2                 # robots.txt and the page
    sleep.assert_called_once_with(2)
    factory.assert_called_once_with("course@example.org")


@patch("wikipedia_scraping.http_session")
def test_disallowed_page_is_never_fetched(factory, tmp_path):
    session = fake_session(factory, MagicMock(text="User-agent: *\nDisallow: /wiki/"))
    with pytest.raises(PermissionError):
        download_page(tmp_path / "page.html", "course@example.org")
    session.get.assert_called_once()


def test_arabic_variants_share_one_key():
    keys = {normalize_arabic_name(n) for n in ("  الإِسْكَنْدَرِيَّـة  ", "الاسكندرية", "اسكندريه")}
    assert keys == {"اسكندريه"}


def test_one_arabic_name_per_city():
    cities = pd.DataFrame({"geonameid": ["1", "2", "3", "2530335"],
                           "alternatenames": ["Tripoli,ترابلس,طرابلس,طَرَابُلُس", "اسكندريه,الإسكندرية,تهران‌پارس",
                                              "Fes", "تنجه,طنجة"]})
    names = arabic_names(cities).set_index("geonameid")["arabic_name"]
    assert names.to_dict() == {"1": "طرابلس", "2": "الإسكندرية", "2530335": "طنجة"}
