"""Extract the Wikipedia population table for the Arab World Cities project."""

import argparse
import os
import re
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.robotparser import RobotFileParser

import pandas as pd
import requests


ROOT = Path(__file__).resolve().parents[1]
PAGE_URL = "https://en.wikipedia.org/wiki/List_of_largest_cities_in_the_Arab_world"
ROBOTS_URL = "https://en.wikipedia.org/robots.txt"
RAW_HTML = ROOT / "data/raw/wikipedia_arab_cities.html"
OUTPUT_CSV = ROOT / "data/interim/wikipedia_cities.csv"
FOOTNOTE = re.compile(r"\[[^\[\]]+\]")
NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)"
YEAR = r"(?:18|19|20)\d{2}"


def download_if_missing(path, contact_email):
    """Check the site's access rules before retrieving an uncached snapshot."""
    if path.exists():
        return
    if not contact_email or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", contact_email):
        raise ValueError("Supply a contact email to download an uncached page.")

    agent = "ArabWorldCitiesCourse/1.0"
    headers = {"User-Agent": f"{agent} (contact: {contact_email})"}
    with requests.Session() as session:
        session.headers.update(headers)
        rules = session.get(ROBOTS_URL, timeout=30, allow_redirects=False)
        if rules.status_code != 200:
            raise RuntimeError(f"Could not verify robots.txt (HTTP {rules.status_code}).")
        robots = RobotFileParser()
        robots.parse(rules.text.splitlines())
        if not robots.can_fetch(agent, PAGE_URL):
            raise PermissionError("robots.txt disallows this page for our scraper.")
        rate = robots.request_rate(agent)
        interval = rate.seconds / rate.requests if rate and rate.requests else 0
        time.sleep(max(1, robots.crawl_delay(agent) or 0, interval))
        page = session.get(PAGE_URL, timeout=30, allow_redirects=False)
        if page.status_code != 200:
            raise RuntimeError(f"Wikipedia returned HTTP {page.status_code}.")

    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".html", delete=False) as temp:
        staged = Path(temp.name)
    try:
        staged.write_bytes(page.content)
        extract_cities(staged)  # Keep error pages out of the raw cache.
        try:
            if not path.exists():
                staged.replace(path)  # Publish a complete snapshot without replacing one.
        except OSError:
            pass
    finally:
        staged.unlink(missing_ok=True)


def parse_population(raw):
    """Keep citation markers and accept an optional year after the count."""
    notes = " ".join(FOOTNOTE.findall(raw))
    text = FOOTNOTE.sub("", raw).strip()
    if text in {"", "—", "–", "-", "N/A"}:
        return None, None, notes
    match = re.fullmatch(rf"({NUMBER})(?:\s*\(({YEAR})(?:\s+(?:est\.?|census))?\))?", text,
                         flags=re.IGNORECASE)
    if not match:
        raise ValueError(f"Unrecognized population format: {raw!r}")
    count, year = match.groups()
    return int(count.replace(",", "")), int(year) if year else None, notes


def extract_cities(path=RAW_HTML):
    tables = pd.read_html(path, encoding="utf-8", thousands=None, keep_default_na=False)
    required = {"City", "Country", "Population"}
    matches = [table for table in tables if required.issubset(table.columns)]
    if len(matches) != 1 or matches[0].empty:
        raise ValueError(f"Expected one nonempty city population table, found {len(matches)}.")
    source = matches[0]
    cities = pd.DataFrame()
    for label in ["City", "Country"]:
        names = source[label].astype("string").str.replace(FOOTNOTE, "", regex=True)
        cities[label.lower()] = names.str.split().str.join(" ")
    cities["population_raw"] = source["Population"].astype("string")
    parsed = [parse_population(value) for value in cities["population_raw"]]
    cities["population_wiki"] = pd.array([row[0] for row in parsed], dtype="Int64")
    cities["population_year"] = pd.array([row[1] for row in parsed], dtype="Int64")
    cities["population_footnotes"] = [row[2] for row in parsed]
    return cities


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", type=Path, default=RAW_HTML)
    parser.add_argument("--output", type=Path, default=OUTPUT_CSV)
    parser.add_argument("--download", action="store_true", help="Fetch only if the HTML is missing.")
    parser.add_argument("--contact-email", help="Contact address for a live download.")
    args = parser.parse_args()
    if args.output.resolve() == args.html.resolve():
        parser.error("Choose an output file separate from the raw HTML snapshot.")
    if args.download:
        download_if_missing(args.html, args.contact_email)
    if not args.html.is_file():
        parser.error("Missing cached HTML. Provide --html or use --download with --contact-email.")
    cities = extract_cities(args.html)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=args.output.parent, delete=False) as temp:
        staged = Path(temp.name)
    try:
        cities.to_csv(staged, index=False, encoding="utf-8", lineterminator="\n")
        staged.replace(args.output)
    finally:
        staged.unlink(missing_ok=True)
    print(f"Saved {len(cities)} city rows to {args.output}.")


if __name__ == "__main__":
    main()
