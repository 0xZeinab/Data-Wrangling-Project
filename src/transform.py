"""transform.py — reshape and aggregate each cleaned source, before any merge.

Weather : daily rows -> monthly averages (long) -> city x month table (wide), and one yearly row
GeoNames: packed alternate names -> one Arabic name per city
Months are local calendar months, the way climate statistics are reported.
"""

import pandas as pd

import dates
from arabic_aliases import arabic_names
from common import INTERIM, save_csv


def monthly_climate(daily: pd.DataFrame) -> pd.DataFrame:
    """One row per city and month."""
    monthly = daily.groupby(["weather_file", "month_local"], as_index=False).agg(
        days=("date_local", "count"),
        temp_mean_c=("temperature_2m_mean", "mean"),
        temp_max_c=("temperature_2m_max", "mean"),
        temp_min_c=("temperature_2m_min", "mean"),
        precip_total_mm=("precipitation_sum", "sum"),
        days_with_temp=("temperature_2m_mean", "count"))
    monthly["missing_temp_days"] = monthly["days"] - monthly.pop("days_with_temp")
    month_length = pd.PeriodIndex(monthly["month_local"], freq="M").days_in_month
    monthly["complete_month"] = monthly["days"] == month_length
    return monthly.round(2)


def city_month_table(monthly: pd.DataFrame) -> pd.DataFrame:
    """Long to wide: one row per city, one column per month, average temperature."""
    return (monthly.pivot(index="weather_file", columns="month_local", values="temp_mean_c")
                   .rename_axis(columns=None).reset_index())


def yearly_climate(daily: pd.DataFrame) -> pd.DataFrame:
    """One row per city: yearly average, hottest and coldest day, total rain."""
    yearly = daily.groupby("weather_file", as_index=False).agg(
        annual_temp_mean=("temperature_2m_mean", "mean"),
        annual_temp_max=("temperature_2m_max", "max"),
        annual_temp_min=("temperature_2m_min", "min"),
        annual_precip_total=("precipitation_sum", "sum"),
        weather_records=("date_local", "count"),
        weather_timezone=("timezone", "first"),
        api_latitude=("api_latitude", "first"),
        api_longitude=("api_longitude", "first"))
    return yearly.round({"annual_temp_mean": 2, "annual_precip_total": 2})


def main() -> None:
    dates.main()
    daily = pd.read_csv(INTERIM / "weather_dates.csv")
    monthly = monthly_climate(daily)
    if monthly["days"].sum() != len(daily):
        raise ValueError("Every daily row must fall in exactly one month")
    save_csv(monthly, INTERIM / "weather_monthly.csv")
    save_csv(city_month_table(monthly), INTERIM / "weather_city_month.csv")
    save_csv(yearly_climate(daily), INTERIM / "weather_yearly.csv")

    geonames = pd.read_csv(INTERIM / "geonames_clean.csv", dtype=str)
    save_csv(arabic_names(geonames), INTERIM / "geonames_arabic_names.csv")
