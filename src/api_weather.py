"""api_weather.py — download one year of daily weather per city from Open-Meteo.

The API has no pages: its "pagination" is one request per city. Responses are
saved exactly as received, and a file that already exists is never requested again.
"""

import logging
import time
from pathlib import Path

import pandas as pd
import requests

from common import CFG, WEATHER_DIR, WEATHER_VARS, http_session

log = logging.getLogger("api_weather")


def fetch_weather(cities: pd.DataFrame, folder: Path = WEATHER_DIR) -> list[Path]:
    """Download the missing weather files.

    `cities` needs weather_file, latitude, longitude and timezone. A city that
    still fails after the retries is logged and skipped, the others continue.
    Returns the files that were downloaded.
    """
    http, dates, url = CFG["http"], CFG["weather"], CFG["sources"]["weather"]["url"]
    folder.mkdir(parents=True, exist_ok=True)
    saved = []
    with http_session() as session:
        for city in cities.itertuples():
            out = folder / city.weather_file
            if out.exists():
                continue
            params = {"latitude": city.latitude, "longitude": city.longitude,
                      "start_date": dates["start_date"], "end_date": dates["end_date"],
                      "daily": ",".join(WEATHER_VARS), "timezone": city.timezone}
            try:
                reply = session.get(url, params=params, timeout=http["timeout_sec"])
                reply.raise_for_status()
                out.write_bytes(reply.content)
                saved.append(out)
                log.info("Downloaded %s", out.name)
            except requests.RequestException as error:
                log.error("FAILED %s: %s", city.weather_file, error)
            time.sleep(http["delay_sec"])
    return saved
