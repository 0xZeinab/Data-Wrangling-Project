# Arab World Cities Dataset — Project 13 Report

**Offline climate atlas** &nbsp; Double-click [Start-GUI.bat](Start-GUI.bat) on Windows or open [gui/web/index.html](gui/web/index.html) from a local copy. See the [GUI guide](gui/README.md) to refresh the atlas from the pipeline outputs.

---

## 1. Question

How do climatic extremes (temperature and precipitation) correlate with urban population scale and geographical elevation across the primary metropolitan centers of the Arab world?
This dataset provides a unified, verified baseline combining geographic gazetteers, municipal census demographics, and 2025 daily meteorological reanalysis for 46 major Arab cities across 20 countries.

---

## 2. Sources

The dataset integrates three distinct data sources, each evaluated and verified byte-for-byte in [`data/raw/MANIFEST.csv`](file:///c:/Users/ASUS/Desktop/DW-project/data/raw/MANIFEST.csv) (see detailed evaluation in [`reports/integration_report.md`](file:///c:/Users/ASUS/Desktop/DW-project/reports/integration_report.md)):

1. **GeoNames Gazetteer (`cities15000.zip` / `cities15000.txt`)**
   - *Contents:* Global tabular database containing 34,248 cities with populations $\ge 15,000$. It provides geographic coordinates (latitude, longitude), administrative divisions (admin1–4), IANA timezones, ground elevation, SRTM3 Digital Elevation Model (DEM), and comma-delimited alternate names across multiple scripts.
   - *Main Defects:* The official `elevation` attribute is ~98% missing for Arab cities; the SRTM3 `dem` column contains unphysical `-9999` sentinel values for missing points; population records use `0` as an unknown indicator; non-city entities (neighbourhoods, suburban districts, and abandoned historical sites under feature codes `PPLX`, `PPLW`, `PPLQ`, `PPLH`) are mixed into the populated place class; and fields such as `cc2` and `admin4_code` are $>99.8\%$ empty.

2. **Wikipedia English Snapshot (`data/raw/wikipedia_arab_cities.html`)**
   - *Contents:* Scraped HTML snapshot of the official table of the largest metropolitan areas in the Arab world, containing 46 cities across 20 Arab League nations, along with official census population figures, estimated population years, and founding dates.
   - *Main Defects:* Inconsistent text formatting with comma digit separators and bracketed citation markers (e.g., `[1]`, `[a]`); complete absence of census estimate years in current population cells; naming discrepancies with international gazetteers (e.g., "Mecca" vs. "Makkah", "Fez" vs. "Fes", "Gaza City" vs. "Gaza"); and lack of geographic coordinates or administrative codes.

3. **Open-Meteo Historical Weather API (`data/raw/weather/*.json`)**
   - *Contents:* 46 pre-cached JSON files providing 365 daily observations for the complete calendar year 2025 per city, including daily mean temperature ($2\text{ m}$), daily maximum/minimum temperatures, daily precipitation sums, API grid elevations, and reported UTC offsets.
   - *Main Defects:* Daily time series returned as parallel JSON lists susceptible to length desynchronization; grid coordinates snap to reanalysis model cells (up to $0.25^\circ$ or ~25 km away from true city coordinates); reported `utc_offset_seconds` is static and ignores Daylight Saving Time (DST) clock changes during the year (e.g., in Egypt, Lebanon, Palestine, and Morocco); and remote APIs require rate limiting and network availability.

---

## 3. How to Run

### Installation
The project requires Python 3.11 or newer. Setup a virtual environment and install the required scientific libraries:

```sh
# Clone repository and enter directory
git clone https://github.com/0xZeinab/DW-project.git
cd DW-project

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate       # On Windows: .venv\Scripts\activate

# Install pinned dependencies
python -m pip install -r requirements.txt
```

### API Keys
**No API keys are required.** The Open-Meteo Historical Weather archive is open-access and requires no credentials. Furthermore, all 46 city JSON weather files are pre-cached in `data/raw/weather/` and validated against [`data/raw/MANIFEST.csv`](file:///c:/Users/ASUS/Desktop/DW-project/data/raw/MANIFEST.csv), enabling **100% offline, reproducible execution**.

### One Command That Runs Everything
To execute all 9 stages of the end-to-end pipeline (profiling, scraping, Arabic normalization, cleaning, integration, dates/DST, climate transformation, visualization, and quality validation):

```sh
python pipeline.py
```

*The complete offline pipeline runs in ~7.5 seconds and terminates with exit code 0.*

### Verification & Testing
To run only the manifest verification and the 18 automated quality assertions:
```sh
python pipeline.py --verify-only
```

To run the complete test suite (22 unit tests):
```sh
python -m unittest discover tests
```

---

## 4. Row Counts

Every pipeline stage satisfies strict row conservation:

$$\text{Raw Records} = \text{Clean Interim Records} + \text{Rejected Records}$$

| Data Source | Raw Rows | Cleaned Rows | Rejected Rows | Conservation Status | Primary Rejection Reasons |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **GeoNames Gazetteer** | 34,248 | 1,538 | 32,710 | **Conserved (100%)** | 32,630 non-Arab countries (`G1`), 79 non-city feature codes (`PPLX`/suburbs, `G8`), 1 duplicate entity (`G11`). |
| **Wikipedia Cities** | 46 | 46 | 0 | **Conserved (100%)** | All 46 cities matched within their respective countries (`W1`–`W3`). |
| **Open-Meteo Daily Weather** | 16,790 | 16,790 | 0 | **Conserved (100%)** | 46 cities × 365 calendar days for year 2025 (`WX1`–`WX5`). |
| **Integration (Merge 1: Geo + Wiki)** | 46 | 46 | 0 | **Conserved (100%)** | 46 Wikipedia cities matched to 46 GeoNames entities (0 unmatched). |
| **Integration (Merge 2: Cities + Wx)** | 46 | 46 | 0 | **Conserved (100%)** | 46 cities joined to 46 weather summaries (0 missing weather). |
| **Transformation (Monthly Climate)** | — | 552 | 0 | **Conserved (100%)** | 46 cities × 12 local calendar months (`data/final/monthly_climate.csv`). |
| **Final Canonical Dataset** | 46 | **46** | 0 | **Conserved (100%)** | Published canonical dataset: [`data/final/arab_world_cities.csv`](file:///c:/Users/ASUS/Desktop/DW-project/data/final/arab_world_cities.csv) (46 × 26). |

*Full audit trails and rejection reasons are documented in [`reports/cleaning_summary.md`](file:///c:/Users/ASUS/Desktop/DW-project/reports/cleaning_summary.md) and [`reports/validation_report.md`](file:///c:/Users/ASUS/Desktop/DW-project/reports/validation_report.md).*

---

## 5. Key Cleaning Decisions

1. **SRTM3 DEM Fallback for Elevation (`G4`, `G5`):**  
   The raw GeoNames `elevation` column is 98.45% missing for Arab cities. Instead of dropping the attribute or imputing arbitrary means, ground elevation was extracted from the satellite SRTM3 digital elevation model (`dem` column) after replacing the `-9999` sentinel with `NaN`. Provenance is tracked in `elevation_source` (`dem` vs. `elevation`), reducing missingness to 0.13%.

2. **Population Zero Treated as Missing (`G3`):**  
   Every populated place in `cities15000` has 15,000+ residents by definition. Therefore, a population value of `0` represents an unrecorded placeholder ("unknown") rather than a ghost city. These were converted to `NaN` with a `population_missing=True` flag and never artificially imputed.

3. **Rejection of Non-City Administrative Entities (`G8`):**  
   GeoNames feature codes `PPLX` (city section/subdivision), `PPLW` (destroyed place), `PPLQ` (abandoned place), and `PPLH` (historical site) were systematically rejected (79 rows). This prevented erroneous matches, such as Wikipedia's "Fez" matching the historical quarter "Fès al Bali" instead of the municipality of Fez.

4. **Strict Within-Country Fuzzy Matching (`C4`):**  
   Fuzzy string matching using `rapidfuzz.fuzz.token_sort_ratio` was strictly bounded to candidates within the same ISO country code. Decision bands: score $\ge 90$ auto-accepted, $80\text{--}89$ accepted with manual audit flag, $< 80$ rejected. This eliminated cross-country false positives, notably distinguishing Tripoli (Libya) from Tripoli (Lebanon).

5. **Arabic Script and Alternate Names Normalization (`M3`):**  
   GeoNames comma-delimited `alternatenames` were exploded and normalized by folding alef variants (`أ/إ/آ/ٱ` $\rightarrow$ `ا`), converting alif maqsura (`ى` $\rightarrow$ `ي`), and stripping tatweel and harakat (diacritics). This expanded matching candidate coverage and resolved 26% of cities that failed on asciiname alone (e.g., Al Hufūf, Makkah, Al Ain City).

6. **Local Calendar Day Preservation with Exact UTC Intervals (`D1`–`D4`):**  
   Daily weather observations represent local calendar days without clock times. Rather than naively forcing timezone conversions that alter date boundaries, `date_local` was preserved while computing the exact UTC interval (`utc_start`, `utc_end`), real DST status, and variable day lengths (23, 24, or 25 hours on clock change days).

7. **Zero Silent Deletions (`R1`):**  
   No row was silently deleted. All 32,710 out-of-scope or duplicate records were routed to gzip-compressed files in `data/rejected/` with structured columns (`reject_reason`, `reject_rule`, `source`), guaranteeing full row reconciliation.

---

## 6. Figures

The 6 analytical figures in [`reports/figures/`](file:///c:/Users/ASUS/Desktop/DW-project/reports/figures/) reveal key empirical findings (detailed in [`reports/visualization_notes.md`](file:///c:/Users/ASUS/Desktop/DW-project/reports/visualization_notes.md)):

1. **Figure 1: Monthly Temperature Profiles for 6 Representative Cities ([`fig1_monthly_temperature_6_cities.png`](file:///c:/Users/ASUS/Desktop/DW-project/reports/figures/fig1_monthly_temperature_6_cities.png))**  
   *Finding:* Inland desert metropolises (Riyadh, Baghdad) exhibit extreme continental seasonality with summer monthly means exceeding $38^\circ\text{C}$ and thermal amplitudes $>24^\circ\text{C}$, whereas coastal Atlantic/Mediterranean cities (Casablanca, Alexandria) demonstrate maritime moderation with seasonal ranges $<13^\circ\text{C}$.

2. **Figure 2: Top 20 Arab World Cities by Population ([`fig2_population_top20.png`](file:///c:/Users/ASUS/Desktop/DW-project/reports/figures/fig2_population_top20.png))**  
   *Finding:* Cairo is the unchallenged megacity of the Arab world ($>23$ million metropolitan population), displaying significant divergence between metropolitan census figures (Wikipedia) and core municipal administrative boundaries in GeoNames (~9.6 million).

3. **Figure 3: Elevation Against Yearly Average Temperature ([`fig3_elevation_vs_temperature.png`](file:///c:/Users/ASUS/Desktop/DW-project/reports/figures/fig3_elevation_vs_temperature.png))**  
   *Finding:* Temperature falls by roughly $2.3^\circ\text{C}$ per $1,000\text{ m}$ of elevation across the 46 cities (e.g., high-altitude cities such as Sanaa and Khamis Mushait remain cooler around $19\text{--}20^\circ\text{C}$), while the largest statistical outlier from the trend line is Khartoum ($381\text{ m}$, $30.9^\circ\text{C}$), sitting $7.1^\circ\text{C}$ warmer than its elevation predicts.

4. **Figure 4: Share of Missing Values per Column, Before and After Cleaning ([`fig4_missing_before_after.png`](file:///c:/Users/ASUS/Desktop/DW-project/reports/figures/fig4_missing_before_after.png))**  
   *Finding:* Data cleaning eliminated missingness in core coordinates and timezones ($0.0\%$ post-cleaning), dropped unused nearly-empty columns (`cc2` at $99.81\%$, `admin4_code` at $100.0\%$), and reduced `elevation` missingness from $98.5\%$ down to $0.13\%$ via the SRTM3 DEM fallback.

5. **Figure 5: DEM Values Before and After Sentinel Removal ([`fig5_dem_before_after.png`](file:///c:/Users/ASUS/Desktop/DW-project/reports/figures/fig5_dem_before_after.png))**  
   *Finding:* Purging the `-9999` sentinel (2 rows) eliminated artificial negative distortion in the topographic scale, leaving valid Arab-region elevations from $-366\text{ m}$ to $2,626\text{ m}$ (median $121\text{ m}$).

6. **Figure 6: Rows Matched in the Main Merge vs. Found in Only One Source ([`fig6_main_merge_match.png`](file:///c:/Users/ASUS/Desktop/DW-project/reports/figures/fig6_main_merge_match.png))**  
   *Finding:* All 46 Wikipedia cities matched a GeoNames entity (0 Wikipedia-only leftovers), while 1,492 smaller GeoNames Arab places have no corresponding Wikipedia row (plotted on a logarithmic y-axis).

---

## 7. Limitations

1. **Census Year Heterogeneity:**  
   Wikipedia census figures reflect differing national census enumeration years across countries (e.g., Egypt 2024 vs. Yemen 2004 vs. Sudan 2008). Direct demographic comparisons between cities reflect varying temporal baselines.

2. **Metropolitan Agglomeration vs. Municipal Boundary Variance:**  
   Population definitions differ by jurisdiction: some country sources report metropolitan urban agglomerations (e.g., Greater Cairo), while GeoNames often indexes municipal administrative boundaries (e.g., Cairo Governorate).

3. **Weather Reanalysis Grid Resolution:**  
   Open-Meteo historical reanalysis data snaps coordinates to a $0.25^\circ \times 0.25^\circ$ model grid (~25 km resolution). Reported temperatures reflect regional grid averages rather than localized urban heat island (UHI) microclimates.

4. **Single-Year Meteorological Window (2025):**  
   The weather dataset covers only the 365 calendar days of 2025. While valuable for contemporary cross-sectional analysis, it does not constitute a 30-year climatological normal baseline.

5. **Gazetteer City Threshold:**  
   The dataset is intentionally restricted to the 46 primary metropolitan cities catalogued in the Wikipedia Arab World list; secondary cities and rural settlements are outside its analytical scope.

---

## 8. Team Roles & Owned Files

| Member | Focus Role | Owned Code & Test Files | Primary Deliverables |
| :--- | :--- | :--- | :--- |
| **Member 1 (Salma)** | **Files & Profiling** | [`src/profiling.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/profiling.py)<br>[`tests/test_profiling.py`](file:///c:/Users/ASUS/Desktop/DW-project/tests/test_profiling.py) | [`data/raw/MANIFEST.csv`](file:///c:/Users/ASUS/Desktop/DW-project/data/raw/MANIFEST.csv) (49 SHA-256 hashes), raw data acquisition, GeoNames profiling report. |
| **Member 2 (Omar)** | **API & Integration** | [`src/api_weather.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/api_weather.py)<br>[`src/integrate.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/integrate.py) | Open-Meteo API ingestion, 3-way dataset merge, [`reports/integration_report.md`](file:///c:/Users/ASUS/Desktop/DW-project/reports/integration_report.md). |
| **Member 3 (Amr)** | **Scraping & Text** | [`src/wikipedia_scraping.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/wikipedia_scraping.py)<br>[`src/arabic_aliases.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/arabic_aliases.py)<br>[`tests/test_wikipedia_scraping.py`](file:///c:/Users/ASUS/Desktop/DW-project/tests/test_wikipedia_scraping.py)<br>[`tests/test_arabic_aliases.py`](file:///c:/Users/ASUS/Desktop/DW-project/tests/test_arabic_aliases.py) | Wikipedia HTML scraping, Arabic script normalization, 2,139 alternate name comparison keys. |
| **Member 4 (Amira)** | **Cleaning & Matching** | [`src/clean.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/clean.py)<br>[`src/city_match.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/city_match.py)<br>[`tests/test_clean.py`](file:///c:/Users/ASUS/Desktop/DW-project/tests/test_clean.py) | Multi-source cleaning, rejection routing (`data/rejected/`), [`reports/cleaning_summary.md`](file:///c:/Users/ASUS/Desktop/DW-project/reports/cleaning_summary.md), [`reports/city_match_review.csv`](file:///c:/Users/ASUS/Desktop/DW-project/reports/city_match_review.csv). |
| **Member 5 (Ali)** | **Dates & Transform** | [`src/dates.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/dates.py)<br>[`src/transform.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/transform.py)<br>[`src/figures.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/figures.py)<br>[`tests/test_role5.py`](file:///c:/Users/ASUS/Desktop/DW-project/tests/test_role5.py) | IANA timezones, DST intervals, 552-row monthly climate aggregation, 6 figures in [`reports/figures/`](file:///c:/Users/ASUS/Desktop/DW-project/reports/figures/), [`reports/visualization_notes.md`](file:///c:/Users/ASUS/Desktop/DW-project/reports/visualization_notes.md). |
| **Member 6 (Zeinab)** | **Validation & Publishing** | [`pipeline.py`](file:///c:/Users/ASUS/Desktop/DW-project/pipeline.py)<br>[`src/validate.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/validate.py)<br>[`tests/test_role6.py`](file:///c:/Users/ASUS/Desktop/DW-project/tests/test_role6.py) | Master offline orchestrator, canonical published dataset [`data/final/arab_world_cities.csv`](file:///c:/Users/ASUS/Desktop/DW-project/data/final/arab_world_cities.csv), [`data_dictionary.csv`](file:///c:/Users/ASUS/Desktop/DW-project/data_dictionary.csv), [`schedule.md`](file:///c:/Users/ASUS/Desktop/DW-project/schedule.md), [`reports/validation_report.md`](file:///c:/Users/ASUS/Desktop/DW-project/reports/validation_report.md). |
