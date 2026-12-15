"""city_match.py — the only Wikipedia -> GeoNames city matcher in the project.

A city is compared only with GeoNames cities of the SAME country, because the same
name exists in several countries (Tripoli in Libya and Tripoli in Lebanon).
Each candidate is compared by its name, its ASCII name and all its alternate names,
so "Fez" finds "Fes" and "Mecca" finds "Makkah". Thresholds: config.yaml, matching.
"""

import re
import unicodedata

import pandas as pd
from rapidfuzz import fuzz, process

from common import CFG, checked_merge

RULES = CFG["matching"]
ARTICLE = re.compile(r"^(al|el|ad|ar|as|ash|at|az|an) (?=.)")
LATIN_NAME = r"[ -ɏḀ-ỿʻ-ʿ‘’]{3,}"
AIRPORT_CODE = r"[A-Z]{3,4}"
# Between equal scores prefer the capital, then regional seats, then the larger population.
IMPORTANCE = {"PPLC": 0, "PPLA": 1, "PPLA2": 2, "PPLA3": 3, "PPLA4": 4}


def normalize_city(name: str) -> str:
    """'Al-Hufūf' -> 'hufuf', 'Fès' -> 'fes', 'Kuwait City' -> 'kuwait'."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"[-_./,()]", " ", text)
    text = " ".join(re.sub(r"[^a-z0-9 ]", "", text).split())
    return re.sub(r"(?<=.) city$", "", ARTICLE.sub("", text))


def name_variants(geonames: pd.DataFrame) -> pd.DataFrame:
    """One row per city and spelling: name, asciiname and the exploded alternatenames."""
    names = geonames.assign(alternatenames=geonames["alternatenames"].str.split(","))
    names = names.melt(id_vars=["geonameid", "country_code"],
                       value_vars=["name", "asciiname", "alternatenames"],
                       var_name="matched_by", value_name="matched_name")
    names = names.explode("matched_name").dropna(subset=["matched_name"])
    names["matched_name"] = names["matched_name"].str.strip()
    usable = (names["matched_name"].str.fullmatch(LATIN_NAME)
              & ~names["matched_name"].str.fullmatch(AIRPORT_CODE))
    names = names[usable].copy()
    names["key"] = names["matched_name"].map(normalize_city)
    return names[names["key"] != ""].drop_duplicates(["geonameid", "key"])


def best_candidates(city: str, names: pd.DataFrame) -> pd.DataFrame:
    """Score every spelling in `names`, keep the best one per city, best city first."""
    scores = process.cdist([normalize_city(city)], names["key"], scorer=fuzz.token_sort_ratio)[0]
    return (names.assign(score=scores.astype(float).round(1))
                 .sort_values(["score", "importance", "population"], ascending=[False, True, False])
                 .drop_duplicates("geonameid")
                 .head(RULES["candidates_in_review"]))


def evidence(city, found) -> str:
    """What a reviewer needs to confirm that both records are the same city."""
    text = f"{found.geo_name} ({found.feature_code}, {found.latitude:.2f}, {found.longitude:.2f})"
    wiki, geo = city.wiki_population, found.population
    if pd.isna(wiki) or not geo:
        return text
    text += f"; population {wiki / 1e6:.2f} M in Wikipedia, {geo / 1e6:.2f} M in GeoNames"
    far_apart = max(wiki / geo, geo / wiki) > 5
    return text + (", large gap: metropolitan area against city proper" if far_apart else "")


def review_note(score: float, matched_by: str) -> str:
    """The rule that decided the best candidate, written to the review file."""
    accept, review = RULES["accept_score"], RULES["review_score"]
    if score < accept:
        return f"rejected: score below {accept}"
    if score < review:
        return f"accepted: score between {accept} and {review}, check by hand"
    if score < 100:
        return f"accepted: score {review} or more, same country"
    name = "a GeoNames alternate name" if matched_by == "alternatenames" else "the main name"
    return f"accepted: exact match on {name}, same country"


def match_cities(wiki: pd.DataFrame, geonames: pd.DataFrame,
                 stats: list) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Match every Wikipedia city. Returns (matches, review).

    matches: one row per Wikipedia city, geonameid is missing when nothing was accepted.
    review : the best candidates of every city with the reason for the decision.
    stats  : list that receives the counts of the two merges.
    """
    details = geonames[["geonameid", "name", "feature_code", "population", "latitude",
                        "longitude"]].rename(
        columns={"name": "geo_name"})
    details["importance"] = details["feature_code"].map(IMPORTANCE).fillna(9)
    details["population"] = details["population"].astype(float).fillna(0)
    names = checked_merge(name_variants(geonames), details, "geonameid",
                          "name variants + GeoNames details", stats, "inner", "many_to_one")

    review = []
    for city in wiki.itertuples():
        pool = names[names["country_code"] == city.country_code]        # same country only
        override = RULES["manual_overrides"].get(f"{city.wiki_city}|{city.country_code}")
        if override:
            found = pool[pool["geonameid"] == str(override)].head(1).assign(score=100.0)
        else:
            found = best_candidates(city.wiki_city, pool)
        found = found.assign(wiki_city=city.wiki_city, candidate=range(1, len(found) + 1))
        found["reviewer_note"] = [
            "rejected: not the best candidate" if row.candidate > 1
            else ("accepted: manual override from config.yaml" if override
                  else review_note(row.score, row.matched_by)) + ". " + evidence(city, row)
            for row in found.itertuples()]
        review.append(found)
    review = pd.concat(review, ignore_index=True)

    accepted = review[(review["candidate"] == 1) & (review["score"] >= RULES["accept_score"])]
    # One GeoNames city can serve only one Wikipedia city: the higher score keeps it.
    accepted = accepted.sort_values("score", ascending=False)
    taken = accepted.index[accepted.duplicated("geonameid")]
    review.loc[taken, "reviewer_note"] = "rejected: this GeoNames city already has a better match"
    accepted = accepted.drop(index=taken)
    review["accepted"] = review.index.isin(accepted.index)

    key = ["wiki_city", "country_code"]
    matches = checked_merge(
        wiki[key], accepted[key + ["geonameid", "geo_name", "matched_name", "matched_by", "score"]],
        key, "Wikipedia + accepted matches", stats)
    return matches, review[key + ["candidate", "geonameid", "geo_name", "feature_code",
                                  "matched_name", "matched_by", "score", "accepted",
                                  "reviewer_note"]]
