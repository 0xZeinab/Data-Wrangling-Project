"""publish.py — copy the validated tables to data/final with their data dictionary."""

import pandas as pd

import validate
from common import FINAL, INTERIM, save_csv

TABLES = {   # published file -> integrated file
    "arab_world_cities.csv": "integrated_cities.csv",
    "monthly_climate.csv": "integrated_monthly_climate.csv",
    "city_month_temperature.csv": "integrated_city_month_temperature.csv",
}

DESCRIPTIONS = {   # column -> (source, meaning)
    "geonameid": ("GeoNames", "Unique city id, the key of every table"),
    "wiki_city": ("Wikipedia", "English city name in the Wikipedia list"),
    "city": ("Wikipedia", "English city name in the Wikipedia list"),
    "geo_name": ("GeoNames", "City name in GeoNames"),
    "geo_asciiname": ("GeoNames", "City name in plain ASCII letters"),
    "arabic_name": ("GeoNames", "Arabic name chosen from the alternate names; corrections are in config.yaml"),
    "wiki_country": ("Wikipedia", "Country name"),
    "country_code": ("GeoNames", "Two-letter ISO country code"),
    "latitude": ("GeoNames", "Latitude in decimal degrees"),
    "longitude": ("GeoNames", "Longitude in decimal degrees"),
    "elevation": ("GeoNames", "Elevation in metres, filled from dem when empty"),
    "dem": ("GeoNames", "Digital elevation model height in metres, -9999 set to missing"),
    "timezone": ("GeoNames", "IANA time zone name"),
    "population": ("Wikipedia, GeoNames", "Wikipedia figure, GeoNames when Wikipedia has none"),
    "wiki_population": ("Wikipedia", "Population in the Wikipedia list (city proper or metro)"),
    "geo_population": ("GeoNames", "Population in GeoNames, 0 set to missing"),
    "wiki_rank": ("Wikipedia", "Rank in the Wikipedia list"),
    "founding_date": ("Wikipedia", "Founding date as text, footnotes removed"),
    "feature_code": ("GeoNames", "Place type: PPLC capital, PPLA regional seat, PPL populated place"),
    "admin1_code": ("GeoNames", "First-level region code"),
    "annual_temp_mean": ("Open-Meteo", "Average of the daily mean temperatures, °C"),
    "annual_temp_max": ("Open-Meteo", "Highest daily maximum of the year, °C"),
    "annual_temp_min": ("Open-Meteo", "Lowest daily minimum of the year, °C"),
    "annual_precip_total": ("Open-Meteo", "Total precipitation of the year, mm"),
    "weather_records": ("Open-Meteo", "Number of daily rows behind the yearly figures"),
    "weather_file": ("Open-Meteo", "Raw response file in the data/raw weather folder"),
    "match_score": ("Matching", "Name similarity from 0 to 100"),
    "match_type": ("Matching", "exact, alternate_name or fuzzy"),
    "month_local": ("Open-Meteo", "Local calendar month, YYYY-MM"),
    "days": ("Open-Meteo", "Daily rows in the month"),
    "temp_mean_c": ("Open-Meteo", "Monthly average of the daily mean, °C"),
    "temp_max_c": ("Open-Meteo", "Monthly average of the daily maximum, °C"),
    "temp_min_c": ("Open-Meteo", "Monthly average of the daily minimum, °C"),
    "precip_total_mm": ("Open-Meteo", "Total precipitation of the month, mm"),
    "missing_temp_days": ("Open-Meteo", "Days of the month without a temperature"),
    "complete_month": ("Open-Meteo", "True when every day of the month has a row"),
}


def data_dictionary(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per published column; types, missing counts and examples come from the data."""
    rows = []
    for file, df in tables.items():
        for column in df.columns:
            source, meaning = DESCRIPTIONS.get(
                column, ("Open-Meteo", f"Average temperature of {column}, °C"))
            rows.append({"table": file, "column_name": column, "data_type": str(df[column].dtype),
                         "description": meaning, "source": source,
                         "missing_rows": int(df[column].isna().sum()),
                         "example_value": df[column].dropna().iloc[0]})
    return pd.DataFrame(rows)


def main() -> None:
    # Checked again here, so running this stage alone cannot publish a bad dataset.
    if not validate.main():
        raise RuntimeError("Validation failed: data/final was not changed")
    tables = {file: pd.read_csv(INTERIM / source, dtype={"admin1_code": str})
              for file, source in TABLES.items()}
    for file, df in tables.items():
        save_csv(df, FINAL / file)
    save_csv(data_dictionary(tables), FINAL / "data_dictionary.csv")
