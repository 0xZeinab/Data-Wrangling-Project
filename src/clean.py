"""clean.py — clean each source on its own and save it in data/interim.

Missing-value policy
  population 0      -> missing (every Arab place in GeoNames has over 15,000 people, so 0 means "unknown")
  dem -9999         -> missing (GeoNames code for "no data")
  elevation empty   -> filled from dem, and elevation_source says so
  weather values    -> a missing day stays missing, nothing is invented

Rejected rows go to data/rejected/<source>_rejected.csv with a reject_reason, and
raw rows = clean rows + rejected rows is checked for every source.
Every rule is written to reports/cleaning_changelog.csv, also when it changed 0 rows.
"""

import json
import logging
from pathlib import Path

import pandas as pd

from common import (ARAB_ISO, CFG, INTERIM, REJECTED, REPORTS, WEATHER_DIR, WEATHER_VARS,
                    read_geonames, save_csv, weather_file_name)
from dates import invalid_date_reason
from wikipedia_scraping import extract_cities

log = logging.getLogger("clean")
RULES = CFG["cleaning"]


class CleaningLog:
    """Collects the change log and the rejected rows of one source."""

    def __init__(self, source: str):
        self.source, self.changes, self.rejected = source, [], []

    def change(self, step, column, rule, rows, before="", after=""):
        self.changes.append({"step": step, "source": self.source, "column": column, "rule": rule,
                             "rows_affected": int(rows), "before_example": before,
                             "after_example": after})
        log.info("[%s] %s: %s (%d rows)", step, column, rule, rows)

    def reject(self, df, bad, step, column, reason):
        """Move the rows where `bad` is True to the rejected table; return the others."""
        self.rejected.append(df[bad].assign(reject_reason=reason, reject_step=step))
        example = str(df.loc[bad, column].iloc[0]) if bad.any() else ""
        self.change(step, column, f"reject: {reason}", bad.sum(), example,
                    "rejected" if bad.any() else "")
        return df[~bad].copy()

    def rejected_rows(self) -> pd.DataFrame:
        rows = pd.concat(self.rejected, ignore_index=True)
        first = ["reject_reason", "reject_step"]
        return rows[first + [c for c in rows.columns if c not in first]]


# ── Source 1: GeoNames ────────────────────────────────────────────────────────
def clean_geonames(raw: pd.DataFrame, book: CleaningLog) -> pd.DataFrame:
    df = book.reject(raw, ~raw["country_code"].isin(ARAB_ISO.values()), "G1", "country_code",
                     "not an Arab League country")

    numbers = ["latitude", "longitude", "population", "elevation", "dem"]
    df[numbers] = df[numbers].apply(pd.to_numeric, errors="coerce")
    df = book.reject(df, df[["latitude", "longitude"]].isna().any(axis=1), "G2", "latitude",
                     "missing or invalid coordinates")

    zero = df["population"] == 0
    df["population"] = df["population"].mask(zero).astype("Int64")
    book.change("G3", "population", "0 means unknown -> missing", zero.sum(), "0", "missing")

    no_data = df["dem"] == RULES["dem_sentinel"]
    df["dem"] = df["dem"].mask(no_data)
    book.change("G4", "dem", "-9999 means no data -> missing", no_data.sum(), "-9999", "missing")

    fill = df["elevation"].isna() & df["dem"].notna()
    df["elevation_source"] = df["elevation"].notna().map({True: "elevation", False: None})
    df.loc[fill, "elevation_source"] = "dem"
    df["elevation"] = df["elevation"].fillna(df["dem"])
    city = df[fill].iloc[0] if fill.any() else None
    book.change("G5", "elevation", "empty -> filled from dem, elevation_source added", fill.sum(),
                f"{city['name']}: missing" if fill.any() else "",
                f"{city['name']}: {city['dem']:.0f}" if fill.any() else "")

    for column in RULES["drop_columns"]:
        share = df[column].isna().mean()
        book.change("G6", column, f"column dropped, {share:.1%} empty", len(df))
    df = df.drop(columns=RULES["drop_columns"])

    df = book.reject(df, df["feature_code"].isin(RULES["non_city_feature_codes"]), "G7",
                     "feature_code", "city section or abandoned place, not a city")

    df = df.sort_values("modification_date", ascending=False)
    df = book.reject(df, df.duplicated("geonameid"), "G8", "geonameid",
                     "duplicate id, newest version kept")
    df = df.sort_values("geonameid", key=lambda s: s.astype(int))
    same_place = ["asciiname", "country_code", "admin1_code", "population"]
    df = book.reject(df, df.duplicated(same_place) & df["population"].notna(), "G9", "asciiname",
                     "same name, region and population under a second id")
    return df.reset_index(drop=True)


# ── Source 2: Wikipedia ───────────────────────────────────────────────────────
def clean_wikipedia(raw: pd.DataFrame, book: CleaningLog) -> pd.DataFrame:
    """`raw` comes from extract_cities(), which already separated number, year and footnotes."""
    df = raw.copy()
    book.change("W1", "population", "text -> number, year and footnotes in their own columns",
                len(df), df["population_raw"].iloc[0], str(df["wiki_population"].iloc[0]))
    noted = df["founding_footnotes"] != ""
    book.change("W2", "founding_date", "footnote markers moved to founding_footnotes", noted.sum(),
                df.loc[noted, "founding_date_raw"].iloc[0] if noted.any() else "",
                df.loc[noted, "founding_date"].iloc[0] if noted.any() else "")

    zero = (df["wiki_population"] <= 0).fillna(False)
    df["wiki_population"] = df["wiki_population"].mask(zero)
    book.change("W3", "wiki_population", "0 means unknown -> missing", zero.sum())

    df["country_code"] = df["wiki_country"].map(ARAB_ISO)
    df = book.reject(df, df["country_code"].isna() | (df["wiki_city"] == ""), "W4",
                     "wiki_country", "unknown country or empty city name")
    df = book.reject(df, df.duplicated(["wiki_city", "country_code"]), "W5", "wiki_city",
                     "duplicate city in the same country")
    df["weather_file"] = [weather_file_name(c, cc) for c, cc in
                          zip(df["wiki_city"], df["country_code"])]
    return df.reset_index(drop=True)


# ── Source 3: Open-Meteo weather ──────────────────────────────────────────────
def read_weather(folder: Path = WEATHER_DIR, pattern: str = "*.json") -> pd.DataFrame:
    """Turn the parallel lists of every JSON response into one row per city and day."""
    frames = []
    for file in sorted(folder.glob(pattern)):
        reply = json.loads(file.read_text(encoding="utf-8"))
        if len({len(values) for values in reply["daily"].values()}) != 1:
            raise ValueError(f"{file.name}: the daily lists have different lengths")
        frames.append(pd.DataFrame(reply["daily"]).assign(
            weather_file=file.name, timezone=reply["timezone"],
            api_latitude=reply["latitude"], api_longitude=reply["longitude"],
            api_utc_offset_hours=reply["utc_offset_seconds"] / 3600))
    return pd.concat(frames, ignore_index=True).rename(columns={"time": "date_local"})


def clean_weather(raw: pd.DataFrame, book: CleaningLog) -> pd.DataFrame:
    df = raw.copy()
    df["country_code"] = df["weather_file"].str.extract(r"_([A-Z]{2})\.json$")
    df[WEATHER_VARS] = df[WEATHER_VARS].apply(pd.to_numeric, errors="coerce")

    reason = invalid_date_reason(df, CFG["weather"]["start_date"], CFG["weather"]["end_date"])
    for step, why in [("D1", "invalid date format"), ("D2", "unknown time zone"),
                      ("D3", "outside the date window")]:
        df = book.reject(df, reason.loc[df.index] == why, step, "date_local", why)
    df = book.reject(df, df.duplicated(["weather_file", "date_local"]), "D4", "date_local",
                     "duplicate day for the same city")

    temps = [c for c in WEATHER_VARS if c.startswith("temperature")]
    (t_low, t_high), (p_low, p_high) = RULES["temp_range_c"], RULES["precip_range_mm"]
    df = book.reject(df, ((df[temps] < t_low) | (df[temps] > t_high)).any(axis=1), "D5",
                     "temperature_2m_max", f"a temperature outside {t_low}..{t_high} C")
    df = book.reject(df, (df["precipitation_sum"] < p_low) | (df["precipitation_sum"] > p_high),
                     "D6", "precipitation_sum", f"rain outside {p_low}..{p_high} mm")
    df = book.reject(df, df["temperature_2m_min"] > df["temperature_2m_max"], "D7",
                     "temperature_2m_min", "minimum above maximum")
    book.change("D8", "weather values", "missing value kept as missing",
                df[WEATHER_VARS].isna().any(axis=1).sum())
    return df.reset_index(drop=True)


# ── Run ───────────────────────────────────────────────────────────────────────
def missing_shares(source: str, before: pd.DataFrame, after: pd.DataFrame) -> pd.DataFrame:
    """Percent missing per raw column, before and after cleaning (figure 4)."""
    return pd.DataFrame({
        "source": source, "column": before.columns,
        "missing_pct_before": (before.isna().mean() * 100).round(2).values,
        "missing_pct_after": (after.isna().mean() * 100).round(2).reindex(before.columns).values})


def main() -> None:
    raw = {"geonames": read_geonames(), "wikipedia": extract_cities(), "weather": read_weather()}
    cleaners = {"geonames": clean_geonames, "wikipedia": clean_wikipedia, "weather": clean_weather}

    changes, counts, missing = [], [], []
    for source, cleaner in cleaners.items():
        book, before = CleaningLog(source), raw[source]
        df = cleaner(before, book)
        rejected = book.rejected_rows()
        if len(before) != len(df) + len(rejected):
            raise ValueError(f"{source}: raw rows do not equal clean + rejected rows")
        log.info("%s: raw %d = clean %d + rejected %d", source, len(before), len(df), len(rejected))

        save_csv(df, INTERIM / f"{source}_clean.csv")
        if source == "geonames":   # 32,000+ rows: compressed, fixed time so reruns are identical
            save_csv(rejected, REJECTED / "geonames_rejected.csv.gz",
                     compression={"method": "gzip", "mtime": 0})
        else:
            save_csv(rejected, REJECTED / f"{source}_rejected.csv")

        changes += book.changes
        counts.append({"source": source, "raw_rows": len(before), "clean_rows": len(df),
                       "rejected_rows": len(rejected)})
        if source == "geonames":   # compare like with like: the Arab cities before and after
            before = before[before["country_code"].isin(ARAB_ISO.values())]
        missing.append(missing_shares(source, before, df))

    save_csv(pd.DataFrame(changes), REPORTS / "cleaning_changelog.csv")
    save_csv(pd.DataFrame(counts), INTERIM / "row_counts.csv")
    save_csv(pd.concat(missing), INTERIM / "missing_before_after.csv")
