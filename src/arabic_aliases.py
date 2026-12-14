"""arabic_aliases.py — one Arabic name per city, from the GeoNames alternate names."""

import re
import unicodedata

import pandas as pd

from common import CFG

HARAKAT = re.compile(r"[\u064b-\u0652\u0670\u0640]")       # short vowels and tatweel
ARABIC_ONLY = re.compile(r"(?!ئ)[\u0621-\u063a\u0641-\u064a ]+")   # no Persian, Urdu or Kurdish spelling
SAME_LETTER = str.maketrans("أإآٱىة", "اااايه")


def clean_spelling(name: str) -> str:
    """Remove harakat and tatweel, final alef maqsura -> ya, shrink letters repeated 3+ times."""
    text = HARAKAT.sub("", unicodedata.normalize("NFKC", name)).replace("ى", "ي")
    return " ".join(re.sub(r"(.)\1{2,}", r"\1", text).split())


def normalize_arabic_name(name: str) -> str:
    """Comparison key: 'الإسكندرية', 'الاسكندرية' and 'اسكندريه' all become 'اسكندريه'."""
    return re.sub(r"^ال(?=..)", "", clean_spelling(name).translate(SAME_LETTER))


def arabic_names(geonames: pd.DataFrame) -> pd.DataFrame:
    """Explode the packed alternatenames cell and choose one Arabic name per city.

    The name written in the most variants wins, then the one with fewer words, then the shorter.
    Among its variants we keep the fullest spelling: with the article, hamza and ta marbuta.
    Names corrected after a review are in config.yaml, arabic_name_overrides.
    """
    names = (geonames[["geonameid", "alternatenames"]].dropna()
             .assign(variant=lambda d: d["alternatenames"].str.split(",")).explode("variant"))
    names["arabic_name"] = names["variant"].map(clean_spelling)
    names = names[names["arabic_name"].str.fullmatch(ARABIC_ONLY)].copy()
    names["key"] = names["arabic_name"].map(normalize_arabic_name)
    names["variants"] = names.groupby(["geonameid", "key"])["key"].transform("count")
    names["words"] = names["key"].str.count(" ")
    names["length"] = names["key"].str.len()
    names["no_article"] = ~names["arabic_name"].str.startswith("ال")
    # In Unicode order the hamza forms come before plain alef, and ta marbuta before ha.
    best = (names.sort_values(["variants", "words", "length", "no_article", "arabic_name"],
                              ascending=[False, True, True, True, True])
                 .drop_duplicates("geonameid")[["geonameid", "arabic_name"]]
                 .assign(name_source="GeoNames").set_index("geonameid"))
    for geonameid, name in CFG["arabic_name_overrides"].items():
        if str(geonameid) in best.index:
            best.loc[str(geonameid)] = [name, "override"]
    return best.sort_index().reset_index()
