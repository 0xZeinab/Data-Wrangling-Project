"""
dates.py — Role 5: dates and time zones
Project 13: Arab World Cities Dataset

Open-Meteo was asked for each city's daily weather in that city's own time
zone, so every `date_local` in the cleaned weather table is a LOCAL calendar day. A daily
value has no clock time, so "converting a day to UTC" means storing the exact
UTC interval that local day covers:

    Cairo 2025-07-01 (UTC+3, summer time)  ->  2025-06-30T21:00Z .. 2025-07-01T21:00Z

What this stage does:
  1. Parses `date` with one explicit format (%Y-%m-%d). Rows with an invalid
     date, an unknown time zone or a date outside the configured window are
     written to data/rejected/ with a reject_reason, never silently dropped.
  2. Localizes each day to its IANA time zone (zoneinfo/tzdata) and stores
     local start, UTC start/end, the UTC offset on that day, whether daylight
     saving (DST) is in force, and the day length in hours (23 or 25 on
     DST change days).
  3. Compares that real offset with the single `utc_offset_seconds` Open-Meteo
     returns per response, which ignores DST changes during the year.
  4. Writes a per-time-zone DST summary so the differences between countries
     are visible (Egypt, Lebanon, Palestine switch in summer; Morocco goes back
     one hour during Ramadan; Syria and Jordan stay on UTC+3 all year).

Usage:
    python src/dates.py

Inputs (Role 4 cleaning outputs, config: inputs.*):
          data/interim/weather_clean.csv    daily values per weather_file
          data/interim/city_matches.csv     weather_file -> geonameid, city
          data/interim/geonames_clean.csv   IANA time zone and coordinates
          data/interim/wikipedia_clean.csv  country name
          data/raw/weather/*.json (read only, for the API offset)
Outputs:  data/processed/weather_dates.csv
          data/processed/dst_summary.csv
          data/rejected/weather_rejected_dates.csv
          reports/dst_report.md
"""

import json
import logging
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
DATE_FORMAT = "%Y-%m-%d"


# ── Config and logging (shared by the role 5 modules) ─────────────────────────
def load_config() -> dict:
    with open(ROOT / "config.yaml", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def get_logger(name: str) -> logging.Logger:
    """UTC-stamped log lines into logs/pipeline.log and the console."""
    log_dir = ROOT / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    if not logging.getLogger().handlers:
        if hasattr(sys.stdout, "reconfigure"):
            try:
                sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s UTC %(levelname)s %(message)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
            handlers=[logging.FileHandler(log_dir / "pipeline.log", encoding="utf-8"),
                      logging.StreamHandler(sys.stdout)],
        )
        logging.Formatter.converter = time.gmtime
    return logging.getLogger(name)


log = get_logger("dates")


def path(cfg: dict, *keys: str) -> Path:
    """Resolve a config entry such as ('outputs', 'weather_dates') against ROOT."""
    value = cfg
    for key in keys:
        value = value[key]
    return ROOT / value


# ── 0. Inputs from the cleaning stage ─────────────────────────────────────────
def load_clean_weather(weather: pd.DataFrame, matches: pd.DataFrame,
                       geo: pd.DataFrame, wiki: pd.DataFrame) -> pd.DataFrame:
    """
    Attach city, country, coordinates and time zone to each cleaned daily row.

    weather_clean has one row per weather_file and day; city_matches links each
    weather_file to its GeoNames city, and the city's IANA time zone comes from
    geonames_clean (the place the weather belongs to), not from the API reply.
    """
    meta = (matches[["weather_file", "geonameid", "wiki_city", "country_code"]]
            .merge(geo[["geonameid", "latitude", "longitude", "timezone"]],
                   on="geonameid", how="left", validate="one_to_one")
            .merge(wiki[["wiki_city", "country_code", "wiki_country"]],
                   on=["wiki_city", "country_code"], how="left", validate="one_to_one")
            .rename(columns={"wiki_city": "city", "wiki_country": "country"}))
    df = weather.merge(meta, on="weather_file", how="left", validate="many_to_one",
                       indicator=True)
    unmatched = df["_merge"] != "both"
    if unmatched.any():
        log.warning("%d weather rows have no matched city: %s", unmatched.sum(),
                    sorted(df.loc[unmatched, "weather_file"].unique()))
    tz_differs = df["timezone"].notna() & (df["timezone"] != df["api_timezone"])
    if tz_differs.any():
        log.warning("%d rows: GeoNames time zone differs from the API reply (GeoNames used)",
                    tz_differs.sum())
    # Missing city -> timezone NaN -> rejected as unknown_timezone in parse_dates.
    return df.drop(columns="_merge").rename(columns={"date_local": "date"})


# ── 1. Parse and reject ───────────────────────────────────────────────────────
def parse_dates(df: pd.DataFrame, start: str, end: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Parse `date` with an explicit format. Return (valid_rows, rejected_rows);
    rejected rows keep every original column plus `reject_reason`.
    """
    df = df.copy()
    df["date_raw"] = df["date"].astype("string")
    df["date_local"] = pd.to_datetime(df["date_raw"], format=DATE_FORMAT, errors="coerce")

    known_zones = available_timezones()
    reason = pd.Series(pd.NA, index=df.index, dtype="string")
    reason[df["date_local"].isna()] = "invalid_date_format"
    reason[reason.isna() & ~df["timezone"].isin(known_zones)] = "unknown_timezone"
    outside = (df["date_local"] < pd.Timestamp(start)) | (df["date_local"] > pd.Timestamp(end))
    reason[reason.isna() & outside] = "outside_date_window"

    rejected = df[reason.notna()].assign(reject_reason=reason[reason.notna()])
    valid = df[reason.isna()].copy()
    for why, n in rejected["reject_reason"].value_counts().items():
        log.warning("Rejected %d weather rows: %s", n, why)
    log.info("Dates parsed with format %s: %d valid, %d rejected",
             DATE_FORMAT, len(valid), len(rejected))
    return valid, rejected


# ── 2. Local day -> UTC interval ──────────────────────────────────────────────
def add_utc_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Add local start, UTC start/end, offset, DST flag and day length."""
    parts = []
    for tz_name, group in df.groupby("timezone", sort=False):
        g = group.copy()
        day = g["date_local"].dt.tz_localize(None)
        # A day can start at a clock time that does not exist (Egypt springs
        # forward at 00:00), so shift those forward to the first real instant.
        start = day.dt.tz_localize(tz_name, nonexistent="shift_forward", ambiguous=False)
        next_day = (day + pd.Timedelta(days=1)).dt.tz_localize(
            tz_name, nonexistent="shift_forward", ambiguous=False)
        zone = ZoneInfo(tz_name)
        noon = [d.to_pydatetime().replace(hour=12, tzinfo=zone) for d in day]

        g["day_start_local"] = start.map(lambda t: t.isoformat())
        g["day_start_utc"] = start.dt.tz_convert("UTC").dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        g["day_end_utc"] = next_day.dt.tz_convert("UTC").dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        g["hours_in_day"] = (next_day - start).dt.total_seconds() / 3600
        g["utc_offset_hours"] = [n.utcoffset().total_seconds() / 3600 for n in noon]
        g["is_dst"] = [n.dst().total_seconds() != 0 for n in noon]
        parts.append(g)
    out = pd.concat(parts).sort_index()
    out["date_local"] = out["date_local"].dt.strftime(DATE_FORMAT)
    out["month_local"] = out["date_local"].str[:7]
    return out


# ── 3. Offset Open-Meteo reported ─────────────────────────────────────────────
def api_offsets(files, weather_dir: Path) -> pd.DataFrame:
    """Read the single utc_offset_seconds stored in each raw response."""
    rows = []
    for name in files:
        file = weather_dir / name
        if not file.exists():
            continue
        with open(file, encoding="utf-8") as fh:
            data = json.load(fh)
        rows.append({"weather_file": name,
                     "api_utc_offset_hours": data.get("utc_offset_seconds", 0) / 3600})
    return pd.DataFrame(rows, columns=["weather_file", "api_utc_offset_hours"])


# ── 4. DST differences between countries ──────────────────────────────────────
def dst_summary(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for tz_name, g in df.groupby("timezone"):
        g = g.sort_values("date_local")
        one_city = g[g["geonameid"] == g["geonameid"].iloc[0]]
        changed = one_city[one_city["utc_offset_hours"].diff().fillna(0) != 0]
        dst_days = one_city[one_city["is_dst"]]
        rows.append({
            "timezone": tz_name,
            "countries": ", ".join(sorted(g["country_code"].unique())),
            "cities": g["city"].nunique(),
            "offsets_seen": ", ".join(f"UTC{o:+g}" for o in sorted(one_city["utc_offset_hours"].unique())),
            "changes_clock": bool(len(changed)),
            "dst_days": len(dst_days),
            "dst_first_day": dst_days["date_local"].min() if len(dst_days) else "",
            "dst_last_day": dst_days["date_local"].max() if len(dst_days) else "",
            "clock_change_days": ", ".join(changed["date_local"]),
            "api_static_offset": ", ".join(f"UTC{o:+g}" for o in sorted(g["api_utc_offset_hours"].dropna().unique())),
            "days_api_offset_wrong": int((one_city["utc_offset_hours"] != one_city["api_utc_offset_hours"]).sum()),
        })
    return pd.DataFrame(rows).sort_values(["changes_clock", "timezone"], ascending=[False, True])


def markdown_table(df: pd.DataFrame) -> str:
    """Small Markdown table writer (avoids an extra dependency)."""
    head = "| " + " | ".join(df.columns) + " |"
    rule = "|" + "---|" * len(df.columns)
    body = ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([head, rule, *body])


def write_dst_report(summary: pd.DataFrame, n_rows: int, n_rejected: int, out: Path) -> None:
    switching = summary[summary["changes_clock"]]
    table = summary[["timezone", "countries", "cities", "offsets_seen", "clock_change_days",
                     "api_static_offset", "days_api_offset_wrong"]]
    out.write_text(f"""# Dates and time zones report

Generated by `src/dates.py`.

- Weather rows converted: {n_rows:,} (rejected: {n_rejected:,}, see `data/rejected/weather_rejected_dates.csv`)
- Date format accepted: `{DATE_FORMAT}` (anything else is rejected and logged)
- Each local day is stored with its UTC start and end (`day_start_utc`, `day_end_utc`),
  its UTC offset on that day and an `is_dst` flag. Monthly figures group by the local month.

## Daylight saving differences (weather year)

Morocco is a special case: its normal time is UTC+1 and it goes back to UTC+0
during Ramadan, so in the IANA database the "daylight saving" part is negative.

{len(switching)} of {len(summary)} time zones change their clocks during the year:
{", ".join(f"{r.timezone} ({r.countries})" for r in switching.itertuples()) or "none"}.
The others keep one offset all year.

Open-Meteo returns one `utc_offset_seconds` per response. It ignores the clock
changes, so for switching zones it is wrong on part of the year
(`days_api_offset_wrong`). The pipeline computes the offset per day from the
IANA time zone instead.

{markdown_table(table)}
""", encoding="utf-8")


def main() -> None:
    cfg = load_config()
    log.info("=" * 60)
    log.info("dates.py — START")

    ids = {"geonameid": str}
    weather = load_clean_weather(
        pd.read_csv(path(cfg, "inputs", "cleaned_weather"), dtype={"date_local": str}),
        pd.read_csv(path(cfg, "inputs", "city_matches"), dtype=ids),
        pd.read_csv(path(cfg, "inputs", "cleaned_geonames"), dtype=ids),
        pd.read_csv(path(cfg, "inputs", "cleaned_wikipedia")))
    log.info("Cleaned weather rows in: %d (%d cities)", len(weather), weather["weather_file"].nunique())

    valid, rejected = parse_dates(weather, cfg["weather"]["start_date"], cfg["weather"]["end_date"])
    dated = add_utc_columns(valid)
    offsets = api_offsets(dated["weather_file"].unique(), path(cfg, "paths", "weather_raw"))
    dated = dated.merge(offsets, on="weather_file", how="left")
    dated["api_offset_wrong"] = dated["utc_offset_hours"] != dated["api_utc_offset_hours"]

    cols = ["geonameid", "city", "country", "country_code", "latitude", "longitude",
            "weather_file", "timezone", "date_local", "month_local", "day_start_local", "day_start_utc",
            "day_end_utc", "hours_in_day", "utc_offset_hours", "is_dst",
            "api_utc_offset_hours", "api_offset_wrong",
            "temperature_2m_mean", "temperature_2m_max", "temperature_2m_min",
            "precipitation_sum"]
    out = path(cfg, "outputs", "weather_dates")
    out.parent.mkdir(parents=True, exist_ok=True)
    dated[cols].to_csv(out, index=False, encoding="utf-8")
    log.info("Saved %s: %d rows", out.relative_to(ROOT), len(dated))

    rej_path = path(cfg, "outputs", "rejected_dates")
    rej_path.parent.mkdir(parents=True, exist_ok=True)
    rejected.drop(columns=["date_local"]).to_csv(rej_path, index=False, encoding="utf-8")
    log.info("Saved %s: %d rows", rej_path.relative_to(ROOT), len(rejected))

    summary = dst_summary(dated)
    summary.to_csv(path(cfg, "outputs", "dst_summary"), index=False, encoding="utf-8")
    write_dst_report(summary, len(dated), len(rejected), path(cfg, "outputs", "dst_report"))
    for r in summary[summary["changes_clock"]].itertuples():
        log.info("DST: %s (%s) %s, clock changes on %s", r.timezone, r.countries,
                 r.offsets_seen, r.clock_change_days)
    log.info("dates.py — END")


if __name__ == "__main__":
    main()
