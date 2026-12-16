# Arab World Cities Dataset (Project 13)

DSC 412 Data Wrangling.

An offline climate atlas shows the result: double-click [Start-GUI.bat](Start-GUI.bat) or see the [GUI guide](gui/README.md).

## 1. Question

How do temperature and rain in the largest Arab cities relate to their elevation and population?
We answer with one table of 46 cities in 20 countries, joining geography, population and one year (2025) of daily weather.

## 2. Sources

| Source | How we get it | What it gives | Main defects |
|---|---|---|---|
| [GeoNames cities15000](https://download.geonames.org/export/dump/) | File download | Coordinates, time zone, elevation, alternate names | No header, `elevation` 98% empty, -9999 in `dem`, many names packed in one cell |
| [Open-Meteo archive](https://open-meteo.com/en/docs/historical-weather-api) | API, one request per city | Daily temperature and rain | Parallel lists, one fixed UTC offset that ignores daylight saving |
| [Wikipedia list of Arab cities](https://en.wikipedia.org/wiki/List_of_largest_cities_in_the_Arab_world) | Scraping | The list of cities and their population | Numbers as text, footnotes, no population year, other spellings |

Each source is scored in [source_evaluation.md](reports/source_evaluation.md). Every raw file is dated and hashed in [MANIFEST.csv](data/raw/MANIFEST.csv).

## 3. How to run

Everything runs on one Python: the `.venv` in the project folder, created with Python 3.13.5 (3.12 is the minimum). No API key is needed.

```sh
git clone https://github.com/0xZeinab/Data-Wrangling-Project.git
cd Data-Wrangling-Project
python -m venv .venv
.venv\Scripts\activate            # Linux or macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python src/pipeline.py
```

The last line runs everything offline from `data/raw` in a few seconds. In a terminal where `.venv` is not active, write `.venv\Scripts\python.exe` instead of `python`.

On Windows, double-click [Run-Menu.bat](Run-Menu.bat) to choose a command from a list. It prints each command, runs it and says whether it succeeded.

| Command | Use |
|---|---|
| `python src/pipeline.py --stage cleaning` | Run one stage again after changing `config.yaml` |
| `python src/pipeline.py --sample 10` | Download 10 records per source to `data/sample`; raw files stay untouched |
| `python src/pipeline.py --download` | Fetch raw files that are missing, then run |
| `python -m pytest` | Run the tests |

Downloads read the team email from `config.yaml` (`http.contact_email`) and send it only in the User-Agent to Wikipedia; `--contact-email` replaces it for one run. Scheduling is described in [schedule.md](schedule.md).

### Pipeline order

| Stage | Module | What happens | Output |
|---|---|---|---|
| 1. Discovery | `profiling.py` (download: `api_weather.py`, `wikipedia_scraping.py`) | Check the hashes, profile the raw data | `reports/data_quality_report.md` |
| 2. Cleaning | `clean.py` | Clean each source on its own | `data/interim/*_clean.csv`, `data/rejected/` |
| 3. Transformation | `dates.py`, `transform.py`, `arabic_aliases.py` | Local and UTC dates, monthly averages, city x month table, Arabic names | `data/interim/` |
| 4. Integration | `city_match.py`, `integrate.py` | Match the cities, merge everything into one table | `data/interim/integrated_*.csv` |
| 5. Validation | `validate.py` | 19 checks; a failed check stops the run | `reports/validation_report.md` |
| 6. Publishing | `publish.py`, `figures.py` | Copy the checked tables, write the dictionary and figures | `data/final/`, `reports/figures/` |

### Notebooks

[defense_questions.ipynb](notebooks/defense_questions.ipynb) answers the six Project 13 questions and shows where each answer is in the code, with proof from the data.

The three `*_profiling.ipynb` files in `notebooks` are the first exploration of the raw sources in Google Colab.

`notebooks/other` holds extra walkthroughs that are not part of the pipeline: [00_overview.ipynb](notebooks/other/00_overview.ipynb) to [06_publishing_figures.ipynb](notebooks/other/06_publishing_figures.ipynb) show every stage step by step, with saved outputs.
They call the functions in `src` and write nothing to the project. `requirements.txt` already installs what they need. In VS Code, install the Python and Jupyter extensions, open the project folder (not a single file), open a notebook, choose **Select Kernel** and pick `.venv`. In the browser: `python -m notebook notebooks`.

## 4. Row counts

| Step | Rows in | Rows out | Left out | Reason |
|---|---:|---:|---:|---|
| GeoNames cleaning | 34,248 | 1,538 | 32,710 | 32,630 outside the Arab League, 79 city sections or abandoned places, 1 duplicate |
| Wikipedia cleaning | 46 | 46 | 0 | |
| Weather cleaning | 16,790 | 16,790 | 0 | 46 cities x 365 days |
| GeoNames + Wikipedia | 1,538 + 46 | 46 | 1,492 | GeoNames places that are not in the Wikipedia list |
| Monthly averages | 16,790 | 552 | 0 | 46 cities x 12 months |

Final files in `data/final`, described in [data_dictionary.csv](data/final/data_dictionary.csv):

| File | Rows x columns |
|---|---:|
| `arab_world_cities.csv` | 46 x 27 |
| `monthly_climate.csv` | 552 x 11 |
| `city_month_temperature.csv` | 46 x 15 |

## 5. Key cleaning decisions

1. **Population 0 becomes missing.** Every Arab place in the GeoNames file has over 15,000 people (the smallest has 15,030), so 0 means "unknown".
2. **Elevation is filled from `dem`.** Missing values fall from 98.5% to 0.13%. The -9999 code is removed first, and `elevation_source` keeps the origin.
3. **City sections are rejected.** Otherwise Fez could match "Fes al Bali", its old quarter.
4. **Cities are matched inside the same country only.** Tripoli exists in Libya and in Lebanon. We compare the normalized name with every GeoNames spelling; 6 of 46 cities match only through an alternate name, such as Mecca and Makkah. The notes in [city_match_review.csv](reports/city_match_review.csv) give the coordinates and both populations behind each decision.
5. **Local and UTC time are both kept.** Monthly averages use the local day; the UTC interval allows comparison between countries.
6. **Both populations stay in the table.** `population` is the Wikipedia figure because Wikipedia defines our city list; GeoNames would fill a gap.
7. **No row disappears.** Rejected rows are saved with a `reject_reason`, and raw = clean + rejected is checked on every run.

Every rule with its row count: [cleaning_changelog.csv](reports/cleaning_changelog.csv).

## 6. Figures

All findings are in [visualization_notes.md](reports/visualization_notes.md).

1. [Monthly temperature, 6 cities](reports/figures/fig1_monthly_temperature_6_cities.png): Baghdad has the hottest month (39.7 °C in July) and swings 27.8 °C between its coldest and warmest month, Khartoum only 11.0 °C.
2. [20 largest cities](reports/figures/fig2_population_top20.png): Cairo (23.2 M) is 2.9 times Baghdad (8.0 M).
3. [Elevation and temperature](reports/figures/fig3_elevation_vs_temperature.png): the fitted line falls 2.3 °C per 1,000 m, but elevation explains only 9% of the differences (R² = 0.09). Khartoum is the outlier, 7.1 °C warmer than the line predicts.
4. [Missing values](reports/figures/fig4_missing_before_after.png): `elevation` goes from 98.5% to 0.13% missing.
5. [Elevation before and after](reports/figures/fig5_dem_before_after.png): two -9999 codes stretched the scale, so each stage has its own panel.
6. [Main merge](reports/figures/fig6_main_merge_match.png): 46 cities matched, 1,492 only in GeoNames, 0 only in Wikipedia.

## 7. Limitations

- Wikipedia gives no year for its population figures and mixes city-proper with metropolitan counts, so close ranks are not reliable.
- Weather comes from a grid point near each city, not from a station inside it.
- One year of weather is not a climate average.
- Only the 46 cities of the Wikipedia list are covered; Comoros and Djibouti have none.
- `arabic_name` is chosen by a rule from the GeoNames spellings. 7 of the 46 names are corrected in `config.yaml`, with the reason.

## 8. Team roles

| Member | Role | Files |
|---|---|---|
| Salma | Files and profiling | `src/profiling.py`, `data/raw/MANIFEST.csv`, `reports/source_evaluation.md`, `notebooks/*_profiling.ipynb` |
| Omar | API and integration | `src/api_weather.py`, `src/integrate.py` |
| Amr | Scraping and text | `src/wikipedia_scraping.py`, `src/arabic_aliases.py` |
| Amira | Cleaning and matching | `src/clean.py`, `src/city_match.py` |
| Ali | Dates, transformation, figures | `src/dates.py`, `src/transform.py`, `src/figures.py` |
| Zeinab | Validation and publishing | `src/pipeline.py`, `src/validate.py`, `src/publish.py`, `schedule.md` |

`src/common.py` and `config.yaml` are shared. For the discussion, [discussion_guide.md](reports/discussion_guide.md) maps every cover-sheet item and question to its place in the project.
