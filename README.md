# Data-Wrangling-Project

## Wikipedia cities table (Role 3)

With Python 3.11 or newer, run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python src/wikipedia_scraping.py
```

The script reads the saved Wikipedia HTML in `data/raw/` offline and writes
`data/interim/wikipedia_cities.csv`. It identifies the city table by its
column names. The current snapshot contains 46 city rows from 20 countries.

| Column | Meaning |
| --- | --- |
| `city`, `country` | Wikipedia names with whitespace normalized and citation markers removed |
| `population_raw` | Text of the source population cell, including its number formatting |
| `population_wiki` | Population count as a whole number |
| `population_year` | Estimate year when stated in the population cell |
| `population_footnotes` | Citation markers from that same cell |

The current snapshot gives no year in the population cells. The separate
founding-date column describes the city’s history. Population definitions may
differ between sources, so the Wikipedia count stays in its own column.

To collect a new snapshot, pass a fresh dated path and replace the example
email with your contact address. The downloader checks robots.txt, identifies
itself, waits between requests and reuses an existing file at the given path.
Use that same `--html` path to replay the extraction offline.

```sh
python src/wikipedia_scraping.py --download --contact-email you@example.org --html data/raw/wikipedia_arab_cities_YYYY-MM-DD.html
```

Run the stage checks with `python -m unittest discover -s tests`.

### Arabic alternate names (Role 3)

Run `python src/arabic_aliases.py` to read the saved GeoNames archive and write
`data/interim/geonames_arabic_aliases.csv`. Each row keeps the GeoNames ID,
country code, original alternate name and a normalized comparison key.
For example, the Egyptian city alias `الإسكندرية` produces `الاسكندرية`.
The key folds common alef variants and final alif maqsura, removes tatweel
and vowel marks, and standardizes whitespace. Source spellings stay available
for review. The filter detects Arabic script, which several languages use.
Use these keys within the same country and review ambiguous city matches.

## --------------------------------------------

## Cleaning stage (member 4 — `src/clean.py`)

Run: `python src/clean.py` (reads only `data/raw/`, writes `data/interim/`, `data/rejected/`, `reports/`).
Tests: `python -m pytest tests -q`.

Key cleaning decisions (details and numbers in `reports/cleaning_summary.md`):

1. **Population 0 -> missing.** Every city in `cities15000` has 15 000+ people by definition, so 0 means "unknown". It becomes NaN with a `population_missing` flag and is never imputed.
2. **Elevation from DEM.** `elevation` is ~98% empty for Arab cities; it is filled from the SRTM `dem` column (`-9999` -> NaN first) and `elevation_source` records which one was used.
3. **City sections are not cities.** Feature codes PPLX/PPLW/PPLQ/PPLH (neighbourhoods, destroyed/abandoned places) are rejected; this is what stopped "Fez" matching "Fès al Bali".
4. **Fuzzy matching only within the same country**, on normalised names plus the exploded `alternatenames` cell. rapidfuzz `token_sort_ratio`: >= 90 accept, 80–89 accept + review, < 80 reject. Review file: `reports/city_match_review.csv`.
5. **Duplicates** (exact rows, repeated ids, same name+admin1+population, same city/date) are rejected, not deleted.
6. **Weather values are never invented**: missing days stay NaN; impossible values are rejected.
7. **Nothing is deleted**: every dropped row is in `data/rejected/` with `reject_reason`, and raw = clean + rejected is asserted per source.
