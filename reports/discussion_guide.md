# Discussion guide

Where each cover-sheet item and each Project 13 question is answered in the project.

## Cover sheet

| Item (2 marks each) | Show | Say |
|---|---|---|
| Ingestion & provenance | `data/raw/`, `MANIFEST.csv`, `src/api_weather.py`, `src/wikipedia_scraping.py`, `reports/source_evaluation.md` | Three source types: file, API, scraping. Files are dated, hashed and never edited. The scraper reads robots.txt, identifies itself, waits and caches. |
| Profiling & cleaning | `reports/data_quality_report.md`, `src/clean.py`, `reports/cleaning_changelog.csv`, `data/rejected/` | One function per source. Every rule has a row count, and raw = clean + rejected. |
| Dates, transformation & text | `src/dates.py`, `src/transform.py`, `src/arabic_aliases.py`, `reports/dst_report.md` | Local day and UTC interval, groupby for monthly averages, pivot for the city x month table, explode and normalization for Arabic names. |
| Integration & validation | `src/city_match.py`, `src/integrate.py`, `reports/city_match_review.csv`, `reports/integration_report.md`, `reports/validation_report.md` | One matcher, one merge helper with enforced cardinality, 19 checks that run before publishing. |
| Visualization & publishing | `src/figures.py`, `src/publish.py`, `reports/visualization_notes.md`, `data/final/`, `schedule.md` | Six figures with computed findings, a generated data dictionary, one command to rebuild everything. |

## Course stages and our modules

| Course stage | Our stage | Note |
|---|---|---|
| Discovery | 1. Discovery | The course counts API download as integration work; here all downloads happen before stage 1, so the raw files are fixed first |
| Cleaning | 2. Cleaning | Each source alone |
| Transformation | 3. Transformation | Each source alone, so the merge joins one row per city with one row per city |
| Integration | 4. Integration | City matching runs at the start of this stage, because it compares two cleaned sources |
| Validation | 5. Validation | Before publishing |
| Publishing | 6. Publishing | Only if validation passed |

The Project 13 page lists the fuzzy match under cleaning. It is its own module (`src/city_match.py`) and works only on cleaned names, so it can be shown as either step.

## Project 13 questions

1. **Why is a population of 0 not a real value?** Every Arab place in the file has over 15,000 people (the smallest has 15,030), so 0 can only mean "unknown". Outside the Arab countries the file also has some smaller capitals. Rule G3. The raw file has 3 such rows, all outside the Arab countries, so G3 changes 0 rows in our subset.
2. **Wikipedia or GeoNames population?** Wikipedia, because it defines the 46 cities. Cairo is 23.2 M there (metropolitan) and 9.6 M in GeoNames (city). Both stay in the final table as `wiki_population` and `geo_population`.
3. **How is the number separated from its year?** `parse_population()` in `src/wikipedia_scraping.py`: footnotes are taken out first, then one pattern reads the number and an optional year. An unknown format raises an error. In our snapshot no cell has a year, so `population_year` is empty; the tests show the rule on `1,234,567 (2020 census)[4][7]`.
4. **Why match inside the same country?** The same name exists in several countries, such as Tripoli in Libya and Lebanon. See `match_cities()` and `test_match_stays_in_the_same_country`.
   All 46 matches were also compared with Wikidata on 2026-12-15: 45 have the same GeoNames id there, within 0.2 degrees. Hofuf has no GeoNames id in Wikidata, but its name, region and coordinates fit.
5. **How are time zones stored?** As IANA names. `date_local` is the local day; `day_start_utc` and `day_end_utc` are its exact UTC limits. Cairo 2025-07-01 starts at 2025-06-30T21:00:00Z.
6. **What does the elevation scatter show?** The fitted line falls 2.3 °C per 1,000 m, but elevation explains only 9% of the differences (R² = 0.09), so it is a weak link. Khartoum is the outlier: 381 m and 30.9 °C, 7.1 °C above the line.

## Live checks the instructor may ask for

| Request | Do |
|---|---|
| Hash a raw file again | `Get-FileHash data\raw\cities15000_2026-11-21.zip`, then compare with `MANIFEST.csv` |
| Rebuild offline | `python src/pipeline.py`, then compare with the README row counts |
| Run the download on 10 records | `python src/pipeline.py --sample 10` (email from `config.yaml`), then open `data/sample` |
| Change a setting | Edit `matching.accept_score` in `config.yaml`, run `--stage integration`, open `reports/city_match_review.csv` |
| Trace a final row | `weather_file` names its raw JSON, `geonameid` finds it in GeoNames, `wiki_city` finds it in the saved page |
