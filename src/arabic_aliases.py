"""Build comparison keys for Arabic-script alternate names in GeoNames."""

import csv
import re
import unicodedata
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
GEONAMES = ROOT / "data/raw/cities15000.zip"
OUTPUT = ROOT / "data/interim/geonames_arabic_aliases.csv"
ARAB_LEAGUE = set("DZ BH KM DJ EG IQ JO KW LB LY MR MA OM PS QA SA SO SD SY TN AE YE".split())
ALEF_AND_YA = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ـ": None})
HARAKAT = re.compile(r"[\u064b-\u0652\u0670]")


def normalize_arabic_name(name):
    """Fold common spelling variants for lookup while preserving the source alias."""
    text = unicodedata.normalize("NFKC", name).translate(ALEF_AND_YA)
    text = HARAKAT.sub("", text)
    return " ".join(text.split())


def has_arabic_letters(text):
    return any(unicodedata.name(char, "").startswith("ARABIC LETTER") for char in text)


def extract_aliases(path=GEONAMES):
    # GeoNames has no header: columns 0, 3 and 8 are ID, alternate names and country.
    cities = pd.read_csv(path, sep="\t", header=None, usecols=[0, 3, 8],
                         dtype=str, keep_default_na=False, quoting=csv.QUOTE_NONE)
    cities.columns = ["geonameid", "alternate_names", "country_code"]
    rows = []
    for city in cities[cities.country_code.isin(ARAB_LEAGUE)].itertuples(index=False):
        for alias in dict.fromkeys(city.alternate_names.split(",")):
            key = normalize_arabic_name(alias)
            if has_arabic_letters(key):
                rows.append((city.geonameid, city.country_code, alias, key))
    return pd.DataFrame(rows, columns=["geonameid", "country_code", "alias_raw", "alias_normalized"])


if __name__ == "__main__":
    aliases = extract_aliases()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    aliases.to_csv(OUTPUT, index=False, encoding="utf-8", lineterminator="\n")
    print(f"Saved {len(aliases)} aliases for {aliases.geonameid.nunique()} cities.")
