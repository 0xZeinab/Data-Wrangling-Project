"""Dates and transformation (Ali)."""
import pandas as pd

from dates import add_utc_columns, dst_summary
from transform import city_month_table, monthly_climate, yearly_climate


def days(zone, *dates):
    return pd.DataFrame({"date_local": dates, "timezone": zone, "weather_file": "x.json",
                         "country_code": "EG", "api_utc_offset_hours": 2.0})


def test_local_day_becomes_its_utc_interval():
    row = add_utc_columns(days("Africa/Cairo", "2025-07-01")).iloc[0]
    assert (row["day_start_utc"], row["day_end_utc"]) == ("2025-06-30T21:00:00Z",
                                                          "2025-07-01T21:00:00Z")
    assert row["utc_offset_hours"] == 3 and row["is_dst"]


def test_clock_changes_give_23_and_25_hour_days():
    df = add_utc_columns(days("Africa/Cairo", "2025-04-25", "2025-10-30", "2025-12-01"))
    assert df["hours_in_day"].tolist() == [23, 25, 24]


def test_dst_summary_compares_countries():
    cairo = days("Africa/Cairo", "2025-04-24", "2025-04-25")
    riyadh = days("Asia/Riyadh", "2025-04-24", "2025-04-25")
    summary = dst_summary(add_utc_columns(pd.concat([cairo, riyadh], ignore_index=True)))
    summary = summary.set_index("timezone")
    assert summary.loc["Africa/Cairo", "clock_change_days"] == "2025-04-25"
    assert summary.loc["Africa/Cairo", "days_api_offset_wrong"] == 1
    assert summary.loc["Asia/Riyadh", "clock_change_days"] == "none"


def daily(*rows):
    df = pd.DataFrame(rows, columns=["weather_file", "date_local", "temperature_2m_mean"])
    return df.assign(month_local=df["date_local"].str[:7], timezone="Africa/Cairo",
                     temperature_2m_max=df["temperature_2m_mean"] + 5,
                     temperature_2m_min=df["temperature_2m_mean"] - 5, precipitation_sum=1.0,
                     api_latitude=30.0, api_longitude=31.0)


def test_monthly_and_yearly_figures():
    df = daily(("a", "2025-01-01", 10.0), ("a", "2025-01-02", 20.0), ("a", "2025-02-01", None))
    monthly = monthly_climate(df)
    assert monthly["temp_mean_c"].iloc[0] == 15
    assert monthly["precip_total_mm"].tolist() == [2, 1]
    assert monthly["missing_temp_days"].tolist() == [0, 1]
    assert not monthly["complete_month"].any()
    assert city_month_table(monthly).columns.tolist() == ["weather_file", "2025-01", "2025-02"]
    year = yearly_climate(df).iloc[0]
    assert (year["annual_temp_mean"], year["annual_temp_max"], year["weather_records"]) == (15, 25, 3)
