import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from src.wikipedia_scraping import RAW_HTML, download_if_missing, extract_cities, parse_population


class WikipediaTests(unittest.TestCase):
    def test_saved_snapshot_offline(self):
        with patch("requests.Session", side_effect=AssertionError("Unexpected download")):
            download_if_missing(RAW_HTML, None)
            cities = extract_cities()
        self.assertEqual(len(cities), 46)
        self.assertEqual(cities.country.nunique(), 20)
        self.assertFalse(cities.duplicated(["country", "city"]).any())
        cairo = cities.set_index(["country", "city"]).loc[("Egypt", "Cairo")]
        self.assertEqual(cairo.population_raw, "23,200,000")
        self.assertEqual(cairo.population_wiki, 23_200_000)
        self.assertTrue(cities.population_year.isna().all())
        self.assertTrue(cities.population_footnotes.eq("").all())

    def test_population_year_and_citations(self):
        self.assertEqual(parse_population("1,234,567 (2020 census)[4][7]"),
                         (1_234_567, 2020, "[4] [7]"))
        self.assertEqual(parse_population("—[2]"), (None, None, "[2]"))
        with self.assertRaises(ValueError):
            parse_population("1.2 to 1.5 million")

    @patch("src.wikipedia_scraping.time.sleep")
    @patch("requests.Session")
    def test_download_checks_rules_and_reuses_cache(self, session_factory, sleep):
        session = session_factory.return_value.__enter__.return_value
        rules = MagicMock(status_code=200, text="User-agent: *\nDisallow:\nCrawl-delay: 2")
        session.get.side_effect = [rules, MagicMock(status_code=200, content=RAW_HTML.read_bytes())]
        with TemporaryDirectory() as folder:
            snapshot = Path(folder) / "cities.html"
            download_if_missing(snapshot, "course@example.org")
            download_if_missing(snapshot, None)
            self.assertEqual(snapshot.read_bytes(), RAW_HTML.read_bytes())
        self.assertEqual(session.get.call_count, 2)
        sleep.assert_called_once_with(2)
        self.assertIn("course@example.org", session.headers.update.call_args.args[0]["User-Agent"])

    @patch("requests.Session")
    def test_disallowed_page_is_never_fetched(self, session_factory):
        session = session_factory.return_value.__enter__.return_value
        session.get.return_value = MagicMock(status_code=200, text="User-agent: *\nDisallow: /wiki/")
        with TemporaryDirectory() as folder:
            snapshot = Path(folder) / "cities.html"
            with self.assertRaises(PermissionError):
                download_if_missing(snapshot, "course@example.org")
            self.assertFalse(snapshot.exists())
        session.get.assert_called_once()
