"""Checks for the Role 5 stages: run with  python -m unittest discover -s tests"""

import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from dates import add_utc_columns, load_clean_weather, parse_dates  # noqa: E402
from transform import city_month_table, monthly_climate  # noqa: E402


def weather(rows):
    return pd.DataFrame(rows, columns=["geonameid", "city", "country_code", "timezone", "date",
                                       "temperature_2m_mean", "temperature_2m_max",
                                       "temperature_2m_min", "precipitation_sum"])


class DatesTest(unittest.TestCase):
    def test_bad_rows_are_rejected_with_reason(self):
        df = weather([["1", "Cairo", "EG", "Africa/Cairo", "2025-01-01", 15, 20, 10, 0],
                      ["1", "Cairo", "EG", "Africa/Cairo", "01/02/2025", 15, 20, 10, 0],
                      ["1", "Cairo", "EG", "Mars/Olympus", "2025-01-03", 15, 20, 10, 0],
                      ["1", "Cairo", "EG", "Africa/Cairo", "2024-12-31", 15, 20, 10, 0]])
        valid, rejected = parse_dates(df, "2025-01-01", "2025-12-31")
        self.assertEqual(len(valid), 1)
        self.assertEqual(sorted(rejected["reject_reason"]),
                         ["invalid_date_format", "outside_date_window", "unknown_timezone"])

    def test_cairo_summer_time_and_utc_bounds(self):
        df = weather([["1", "Cairo", "EG", "Africa/Cairo", "2025-01-15", 15, 20, 10, 0],
                      ["1", "Cairo", "EG", "Africa/Cairo", "2025-07-01", 30, 35, 25, 0]])
        out = add_utc_columns(parse_dates(df, "2025-01-01", "2025-12-31")[0]).set_index("date_local")
        self.assertEqual(out.loc["2025-01-15", "utc_offset_hours"], 2)
        self.assertEqual(out.loc["2025-07-01", "utc_offset_hours"], 3)
        self.assertTrue(out.loc["2025-07-01", "is_dst"])
        self.assertEqual(out.loc["2025-07-01", "day_start_utc"], "2025-06-30T21:00:00Z")
        self.assertEqual(out.loc["2025-07-01", "day_end_utc"], "2025-07-01T21:00:00Z")

    def test_clock_change_day_is_23_hours(self):
        # Egypt moved its clocks forward at 00:00 on 25 April 2025
        df = weather([["1", "Cairo", "EG", "Africa/Cairo", "2025-04-25", 25, 30, 20, 0]])
        out = add_utc_columns(parse_dates(df, "2025-01-01", "2025-12-31")[0])
        self.assertEqual(out["hours_in_day"].iloc[0], 23)

    def test_country_without_dst_keeps_one_offset(self):
        df = weather([["2", "Riyadh", "SA", "Asia/Riyadh", d, 25, 30, 20, 0]
                      for d in ["2025-01-15", "2025-07-15"]])
        out = add_utc_columns(parse_dates(df, "2025-01-01", "2025-12-31")[0])
        self.assertEqual(set(out["utc_offset_hours"]), {3})
        self.assertFalse(out["is_dst"].any())


class CleanInputTest(unittest.TestCase):
    def test_cleaned_weather_gets_city_and_geonames_timezone(self):
        weather = pd.DataFrame({
            "weather_file": ["cairo_EG.json", "cairo_EG.json", "ghost_XX.json"],
            "date_local": ["2025-07-01", "2025-07-02", "2025-07-01"],
            "temperature_2m_mean": [30, 31, 20], "temperature_2m_max": [35, 36, 25],
            "temperature_2m_min": [25, 26, 15], "precipitation_sum": [0, 0, 0],
            "api_timezone": ["Africa/Cairo"] * 3})
        matches = pd.DataFrame({"weather_file": ["cairo_EG.json"], "geonameid": ["360630"],
                                "wiki_city": ["Cairo"], "country_code": ["EG"]})
        geo = pd.DataFrame({"geonameid": ["360630"], "latitude": [30.06], "longitude": [31.25],
                            "timezone": ["Africa/Cairo"]})
        wiki = pd.DataFrame({"wiki_city": ["Cairo"], "country_code": ["EG"],
                             "wiki_country": ["Egypt"]})
        df = load_clean_weather(weather, matches, geo, wiki)
        self.assertEqual(len(df), 3)  # nothing dropped silently
        cairo = df[df["weather_file"] == "cairo_EG.json"]
        self.assertEqual(set(cairo["city"]), {"Cairo"})
        self.assertEqual(set(cairo["country"]), {"Egypt"})
        # the unmatched file has no time zone, so parse_dates rejects it with a reason
        valid, rejected = parse_dates(df, "2025-01-01", "2025-12-31")
        self.assertEqual(len(valid), 2)
        self.assertEqual(list(rejected["reject_reason"]), ["unknown_timezone"])


class TransformTest(unittest.TestCase):
    def test_monthly_average_and_pivot(self):
        daily = pd.DataFrame({
            "geonameid": ["1"] * 3 + ["2"] * 2, "city": ["A"] * 3 + ["B"] * 2,
            "country_code": ["EG"] * 3 + ["SA"] * 2,
            "date_local": ["2025-01-01", "2025-01-02", "2025-02-01", "2025-01-01", "2025-02-01"],
            "month_local": ["2025-01", "2025-01", "2025-02", "2025-01", "2025-02"],
            "temperature_2m_mean": [10, 20, 30, 5, 7], "temperature_2m_max": [1] * 5,
            "temperature_2m_min": [0] * 5, "precipitation_sum": [1, 2, 0, 0, 0]})
        monthly = monthly_climate(daily)
        jan_a = monthly[(monthly.city == "A") & (monthly.month_local == "2025-01")].iloc[0]
        self.assertEqual(jan_a["temp_mean_c"], 15)
        self.assertEqual(jan_a["precip_total_mm"], 3)
        self.assertFalse(jan_a["complete_month"])
        self.assertEqual(monthly["days"].sum(), len(daily))
        wide = city_month_table(monthly)
        self.assertEqual(list(wide["city"]), ["A", "B"])
        self.assertEqual(wide.loc[wide.city == "B", "2025-02"].iloc[0], 7)


if __name__ == "__main__":
    unittest.main()
