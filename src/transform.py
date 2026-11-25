"""
transform.py — Role 5: reshaping and aggregation
Project 13: Arab World Cities Dataset

Builds the project's monthly climate table from the dated daily weather:

  1. monthly_climate.csv  (tidy / long)  one row per city per month:
       days, mean of daily mean/max/min temperature, total precipitation,
       and whether the month is complete.
  2. city_month_temperature.csv  (wide)  the city x month table of average
       temperature, made with pivot() from the long table.
  3. city_climate_year.csv  one row per city with the yearly averages that
       the elevation scatter plot uses.

Months are LOCAL calendar months (`month_local` from dates.py): a city's
"January" is January on its own clock, the way climate statistics are usually
reported. Only the first or last few hours of a month would move with UTC.

Usage:
    python src/transform.py        (run after src/dates.py)
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dates import ROOT, get_logger, load_config, path

log = get_logger("transform")

TEMPS = ["temperature_2m_mean", "temperature_2m_max", "temperature_2m_min"]


def monthly_climate(daily: pd.DataFrame) -> pd.DataFrame:
    """Aggregate daily rows to one row per city and local month (tidy table)."""
    monthly = (daily.groupby(["geonameid", "city", "country_code", "month_local"], as_index=False)
                    .agg(days=("date_local", "count"),
                         temp_mean_c=("temperature_2m_mean", "mean"),
                         temp_max_c=("temperature_2m_max", "mean"),
                         temp_min_c=("temperature_2m_min", "mean"),
                         precip_total_mm=("precipitation_sum", "sum"),
                         missing_temp_days=("temperature_2m_mean", lambda s: int(s.isna().sum()))))
    days_in_month = pd.PeriodIndex(monthly["month_local"], freq="M").days_in_month
    monthly["complete_month"] = monthly["days"] == days_in_month
    for col in ["temp_mean_c", "temp_max_c", "temp_min_c", "precip_total_mm"]:
        monthly[col] = monthly[col].round(2)
    incomplete = monthly[~monthly["complete_month"]]
    if len(incomplete):
        log.warning("%d city-months have missing days", len(incomplete))
    return monthly.sort_values(["city", "month_local"]).reset_index(drop=True)


def city_month_table(monthly: pd.DataFrame, value: str = "temp_mean_c") -> pd.DataFrame:
    """Reshape long -> wide: one row per city, one column per month."""
    wide = monthly.pivot(index=["geonameid", "city", "country_code"],
                         columns="month_local", values=value)
    wide.columns.name = None
    return wide.reset_index().sort_values("city").reset_index(drop=True)


def yearly_climate(daily: pd.DataFrame) -> pd.DataFrame:
    return (daily.groupby(["geonameid", "city", "country_code"], as_index=False)
                 .agg(year_temp_mean_c=("temperature_2m_mean", "mean"),
                      year_precip_total_mm=("precipitation_sum", "sum"),
                      days=("date_local", "count"))
                 .round({"year_temp_mean_c": 2, "year_precip_total_mm": 1}))


def main() -> None:
    cfg = load_config()
    log.info("=" * 60)
    log.info("transform.py — START")
    daily = pd.read_csv(path(cfg, "outputs", "weather_dates"), dtype={"geonameid": str})
    log.info("Daily rows in: %d (%d cities)", len(daily), daily["geonameid"].nunique())

    monthly = monthly_climate(daily)
    wide = city_month_table(monthly)
    yearly = yearly_climate(daily)

    # Row-count reconciliation: every daily row lands in exactly one month.
    assert monthly["days"].sum() == len(daily), "monthly days do not add up to daily rows"
    assert len(wide) == daily["geonameid"].nunique(), "city x month table must have one row per city"

    for key, df in [("monthly_climate", monthly), ("city_month_temperature", wide),
                    ("city_climate_year", yearly)]:
        out = path(cfg, "outputs", key)
        df.to_csv(out, index=False, encoding="utf-8")
        log.info("Saved %s: %d rows x %d cols", out.relative_to(ROOT), *df.shape)
    log.info("transform.py — END")


if __name__ == "__main__":
    main()
