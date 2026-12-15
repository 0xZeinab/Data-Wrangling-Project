"""common.py — config, logging and small helpers shared by every stage."""

import logging
import sys
import time
from pathlib import Path

import pandas as pd
import requests
import yaml
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))

INTERIM, REJECTED, FINAL, SAMPLE, REPORTS, FIGURES, LOGS = (
    ROOT / CFG["paths"][k]
    for k in ("interim", "rejected", "final", "sample", "reports", "figures", "logs"))
MANIFEST = ROOT / CFG["sources"]["manifest"]
GEONAMES_ZIP = ROOT / CFG["sources"]["geonames"]["file"]
WIKIPEDIA_HTML = ROOT / CFG["sources"]["wikipedia"]["file"]
WEATHER_DIR = ROOT / CFG["sources"]["weather"]["folder"]

ARAB_ISO = CFG["arab_iso_codes"]          # country name -> ISO code
WEATHER_VARS = CFG["weather"]["variables"]

# The file has no header row; these names come from the GeoNames readme.
GEONAMES_COLS = ["geonameid", "name", "asciiname", "alternatenames", "latitude", "longitude",
                 "feature_class", "feature_code", "country_code", "cc2", "admin1_code",
                 "admin2_code", "admin3_code", "admin4_code", "population", "elevation",
                 "dem", "timezone", "modification_date"]


def setup_logging() -> None:
    """Log to logs/pipeline.log and the console with UTC timestamps."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    LOGS.mkdir(parents=True, exist_ok=True)
    logging.Formatter.converter = time.gmtime
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s UTC %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
        handlers=[logging.FileHandler(LOGS / "pipeline.log", encoding="utf-8"),
                  logging.StreamHandler(sys.stdout)])


def read_geonames(path: Path = GEONAMES_ZIP) -> pd.DataFrame:
    """Read the GeoNames file as text.

    Only an empty cell counts as missing: pandas would otherwise read Namibia's
    country code "NA" as a missing value.
    """
    return pd.read_csv(path, sep="\t", header=None, names=GEONAMES_COLS, dtype=str,
                       keep_default_na=False, na_values=[""], quoting=3, encoding="utf-8")


def weather_file_name(city: str, country_code: str) -> str:
    """Raw weather file of a city: ('Abu Dhabi', 'AE') -> 'abu_dhabi_AE.json'."""
    return f"{city.lower().replace(' ', '_')}_{country_code}.json"


def checked_merge(left, right, key, name, stats, how="left", validate="one_to_one"):
    """Merge on `key`, stop if the cardinality is wrong, and record the counts in `stats`."""
    merged = left.merge(right, on=key, how=how, validate=validate)
    left_keys, right_keys = left.set_index(key).index, right.set_index(key).index
    in_right, in_left = left_keys.isin(right_keys), right_keys.isin(left_keys)
    stats.append({"merge": name, "key": key if isinstance(key, str) else " + ".join(key),
                  "cardinality": validate, "how": how,
                  "left_rows": len(left), "right_rows": len(right),
                  "matched": int(in_right.sum()), "left_only": int((~in_right).sum()),
                  "right_only": int((~in_left).sum()), "rows_after": len(merged)})
    logging.getLogger("merge").info(
        "%(merge)s: %(left_rows)d + %(right_rows)d rows -> %(rows_after)d (matched %(matched)d, "
        "left only %(left_only)d, right only %(right_only)d)", stats[-1])
    return merged


def save_csv(df: pd.DataFrame, path: Path, **kwargs) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8", lineterminator="\n", **kwargs)
    logging.getLogger("save").info("%s: %d rows x %d columns",
                                   path.relative_to(ROOT).as_posix(), *df.shape)


def save_text(text: str, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def markdown_table(df: pd.DataFrame) -> str:
    head = "| " + " | ".join(df.columns) + " |\n|" + "---|" * len(df.columns)
    return "\n".join([head] + ["| " + " | ".join(str(v) for v in row) + " |"
                               for row in df.itertuples(index=False)])


def http_session(contact_email: str | None = None) -> requests.Session:
    """Session with a descriptive User-Agent and retries with growing waits."""
    http = CFG["http"]
    session = requests.Session()
    contact = f" (contact: {contact_email})" if contact_email else ""
    session.headers["User-Agent"] = http["user_agent"] + contact
    retry = Retry(total=http["max_retries"], backoff_factor=http["backoff_factor"],
                  status_forcelist=http["retry_on_status"], allowed_methods=["GET"])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session
