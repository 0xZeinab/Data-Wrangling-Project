# Cleaning Summary — Arab World Cities

Generated automatically by `src/clean.py` (owner: member 4). Do not edit by hand.

## Missing-value policy

| Source | Column | Rule | Why |
|---|---|---|---|
| GeoNames | population | `0` -> NaN, `population_missing` flag | A city in a 15 000+ file cannot have 0 people; 0 is GeoNames' placeholder for "unknown". Treating it as a number would pull averages down and break the "population > 0" check. |
| GeoNames | dem | `-9999` -> NaN | Documented "no data" sentinel. |
| GeoNames | elevation | empty -> value of `dem` (SRTM), `elevation_source` column | `elevation` is almost always empty in the Arab subset; `dem` is a real measured surface height for the same point. The source column keeps it traceable. |
| GeoNames | cc2, admin4_code | dropped | >90% empty and not used anywhere. |
| Wikipedia | Population | footnotes and separators removed; 0/invalid -> NaN | Text like `23,200,000[4]` is not a number. |
| Wikipedia | Image | dropped | 100% empty. |
| Weather | daily values | kept as NaN | We never invent weather; monthly averages skip NaN. |

Population is never imputed: a missing population stays missing.

## Fuzzy matching (Wikipedia -> GeoNames)

* Only candidates **in the same country** are compared (e.g. Tripoli LY vs Tripoli LB).
* Names are normalised: accents removed, apostrophes removed, leading `Al-/El-` and trailing `City` removed.
* Candidates include GeoNames `name`, `asciiname` **and every Latin `alternatenames` entry** (exploded to `data/interim/geonames_names_long.csv`).
* Score: rapidfuzz `token_sort_ratio`. **>= 90 auto-accept, 80–89 accept + review, < 80 reject.**
* Ties: capital > admin seat > ordinary place, then larger population.
* Full decision list with top-3 candidates: `reports/city_match_review.csv`.

Matches accepted: **46** (auto 46, needs review 0, manual 0).

### Matches that are not automatic

| Wikipedia city | Country | GeoNames | Score | Status |
|---|---|---|---:|---|
| — | — | — | — | none |

### Cities that needed alternatenames

Without the exploded alternate names these cities would get a wrong candidate or a score
below the auto-accept line (90).

| Wikipedia city | asciiname-only pick (score) | Our pick |
|---|---|---|
| Mecca | Taymā’ (40) | Makkah via 'Mecca' (100) |
| Medina | Madinah (77) | Madinah via 'Al Medina' (100) |
| Hargeisa | Hargeysa (88) | Hargeysa via 'Hargeisa' (100) |
| Fez | Fes (67) | Fes via 'Fez' (100) |
| Hofuf | Al Hufūf (80) | Al Hufūf via 'Al Hofuf' (100) |

## Weather fetched at the wrong place

Weather files whose API point is more than 25 km from the matched city.
These must be re-fetched by the API lead with the coordinates from `data/interim/city_matches.csv`.

| City | File | API point | Matched city | Distance km |
|---|---|---|---|---:|
| Mecca | mecca_SA.json | 21.476, 39.162 | 21.427, 39.826 | 69 |
| Gaza City | gaza_city_PS.json | 31.740, 35.222 | 31.502, 34.467 | 76 |
| Medina | medina_SA.json | 21.476, 39.162 | 24.469, 39.614 | 336 |
| Fez | fez_MA.json | 33.568, -7.584 | 34.033, -5.000 | 244 |
| Hofuf | hofuf_SA.json | 21.476, 39.162 | 25.365, 49.588 | 1148 |

## Row reconciliation (raw = clean + rejected)

| Source | Raw rows | Clean rows | Rejected rows | Check |
|---|---:|---:|---:|---|
| geonames | 34,248 | 1,538 | 32,710 | OK |
| wikipedia | 46 | 46 | 0 | OK |
| weather | 16,790 | 16,790 | 0 | OK |

## Rejected rows by reason

| Source | Reason | Rows |
|---|---|---:|
| geonames | out_of_scope_not_arab_league_country | 32,630 |
| geonames | not_a_city_feature_code | 79 |
| geonames | near_duplicate_same_name_admin1_population | 1 |

Every rejected row is saved in `data/rejected/` with `reject_reason` and `reject_step`
(the step id matches `reports/cleaning_changelog.csv`).
