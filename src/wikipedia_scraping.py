"""wikipedia_scraping.py — ethical scraper for the Wikipedia list of Arab cities.

The page is downloaded once into data/raw; every later run reads that snapshot.
"""

import re
import time
from pathlib import Path
from urllib.robotparser import RobotFileParser

import pandas as pd

from common import CFG, WIKIPEDIA_HTML, http_session

FOOTNOTE = re.compile(r"\[[^\[\]]+\]")                     # [4], [a]
POPULATION = re.compile(                                   # 1,234,567 (2020 census)
    r"(?P<number>\d{1,3}(?:,\d{3})+|\d+)"
    r"(?:\s*\((?P<year>(?:18|19|20)\d{2})(?:\s+(?:est\.?|census))?\))?", re.IGNORECASE)


def download_page(path: Path, contact_email: str) -> bool:
    """Fetch the page once, after checking robots.txt. Returns False if already cached."""
    if path.exists():
        return False
    if not contact_email or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", contact_email):
        raise ValueError("Wikipedia download needs a contact email (config.yaml, http.contact_email).")
    source, http = CFG["sources"]["wikipedia"], CFG["http"]
    with http_session(contact_email) as session:
        rules = session.get(source["robots_url"], timeout=http["timeout_sec"])
        rules.raise_for_status()
        robots = RobotFileParser()
        robots.parse(rules.text.splitlines())
        if not robots.can_fetch(http["user_agent"], source["url"]):
            raise PermissionError("robots.txt disallows this page for our scraper.")
        time.sleep(max(1, http["delay_sec"], float(robots.crawl_delay(http["user_agent"]) or 0)))
        page = session.get(source["url"], timeout=http["timeout_sec"])
        page.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(page.content)
    return True


def split_footnotes(text: str) -> tuple[str, str]:
    """'968 CE[4][5]' -> ('968 CE', '[4] [5]')."""
    return " ".join(FOOTNOTE.sub("", text).split()), " ".join(FOOTNOTE.findall(text))


def parse_population(raw: str) -> tuple[int | None, int | None, str]:
    """Separate the number, its year and its footnotes.

    '1,234,567 (2020 census)[4]' -> (1234567, 2020, '[4]')
    """
    text, notes = split_footnotes(raw)
    if text in {"", "—", "–", "-", "N/A"}:
        return None, None, notes
    match = POPULATION.fullmatch(text)
    if not match:
        raise ValueError(f"Unrecognized population format: {raw!r}")
    year = match["year"]
    return int(match["number"].replace(",", "")), int(year) if year else None, notes


def extract_cities(path: Path = WIKIPEDIA_HTML) -> pd.DataFrame:
    """Read the cities table from the saved page, one row per city."""
    tables = pd.read_html(path, encoding="utf-8", thousands=None, keep_default_na=False)
    tables = [t for t in tables if {"City", "Country", "Population"}.issubset(t.columns)]
    if len(tables) != 1 or tables[0].empty:
        raise ValueError(f"Expected one city population table, found {len(tables)}.")
    table = tables[0].astype(str)

    population = [parse_population(v) for v in table["Population"]]
    founding = [split_footnotes(v) for v in table["Founding date"]]
    return pd.DataFrame({
        "wiki_rank": pd.to_numeric(table["Rank"]),
        "wiki_city": [split_footnotes(v)[0] for v in table["City"]],
        "wiki_country": [split_footnotes(v)[0] for v in table["Country"]],
        "population_raw": table["Population"],
        "wiki_population": pd.array([p[0] for p in population], dtype="Int64"),
        "population_year": pd.array([p[1] for p in population], dtype="Int64"),
        "population_footnotes": [p[2] for p in population],
        "founding_date_raw": table["Founding date"],
        "founding_date": [f[0] for f in founding],
        "founding_footnotes": [f[1] for f in founding],
    })
