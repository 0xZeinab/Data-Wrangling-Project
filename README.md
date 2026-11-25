# Arab World Cities Dataset

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Pipeline Status](https://img.shields.io/badge/pipeline-passing-brightgreen.svg)](file:///c:/Users/ASUS/Desktop/DW-project/pipeline.py)
[![Data Quality Checks](https://img.shields.io/badge/assertions-18%2F18%20passed-success.svg)](file:///c:/Users/ASUS/Desktop/DW-project/reports/validation_report.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

An end-to-end, multi-source data engineering and data wrangling project that integrates geographic, demographic, and meteorological data for the largest cities in the Arab world into a clean, canonical analytical dataset.

---

## 1. Project Overview

The **Arab World Cities Dataset** combines three heterogeneous data sources covering 22 Arab League nations:
1. **GeoNames Gazetteer (`cities15000.zip`)**: Global geographic repository providing geographical coordinates, elevation, SRTM digital elevation models, IANA time zones, administrative subdivisions, and alternate Arabic names.
2. **Wikipedia English Snapshot (`wikipedia_arab_cities.html`)**: Demographic rankings, official census counts, and historical founding dates for the largest urban centers across the Arab world.
3. **Open-Meteo Historical Weather API**: High-resolution daily surface reanalysis records for the entire calendar year 2025 (mean/max/min temperatures, precipitation sums, and API grid elevations).

The canonical published dataset is located at [`data/final/arab_world_cities.csv`](file:///c:/Users/ASUS/Desktop/DW-project/data/final/arab_world_cities.csv) (46 rows × 26 columns) with a complete data dictionary at [`data_dictionary.csv`](file:///c:/Users/ASUS/Desktop/DW-project/data_dictionary.csv).

---

## 2. Team Roles & Responsibilities

| Role | Responsibility | Primary Code Assets | Deliverables & Artifacts |
| :--- | :--- | :--- | :--- |
| **Role 1 (M1)** | **Files & Profiling** | [`src/profiling.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/profiling.py) | [`data/raw/MANIFEST.csv`](file:///c:/Users/ASUS/Desktop/DW-project/data/raw/MANIFEST.csv), hash verification, GeoNames profiling. |
| **Role 2 (M2)** | **API & Integration** | [`src/api_weather.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/api_weather.py), [`src/integrate.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/integrate.py) | Open-Meteo ingestion, 3-way join, [`reports/integration_report.md`](file:///c:/Users/ASUS/Desktop/DW-project/reports/integration_report.md). |
| **Role 3 (M3)** | **Scraping & Text** | [`src/wikipedia_scraping.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/wikipedia_scraping.py), [`src/arabic_aliases.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/arabic_aliases.py) | Wikipedia HTML extraction, Arabic text normalization, alias lookup keys. |
| **Role 4 (M4)** | **Cleaning & Matching** | [`src/clean.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/clean.py), [`src/city_match.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/city_match.py) | Fuzzy candidate scoring, rejection tracking, [`reports/cleaning_summary.md`](file:///c:/Users/ASUS/Desktop/DW-project/reports/cleaning_summary.md). |
| **Role 5 (M5)** | **Dates & Transform** | [`src/dates.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/dates.py), [`src/transform.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/transform.py), [`src/figures.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/figures.py) | IANA timezones, monthly climate (552 rows), 6 analytical figures in [`reports/figures/`](file:///c:/Users/ASUS/Desktop/DW-project/reports/figures/). |
| **Role 6 (M6)** | **Validation & Pub.** | [`pipeline.py`](file:///c:/Users/ASUS/Desktop/DW-project/pipeline.py), [`src/validate.py`](file:///c:/Users/ASUS/Desktop/DW-project/src/validate.py) | Master orchestrator, [`data_dictionary.csv`](file:///c:/Users/ASUS/Desktop/DW-project/data_dictionary.csv), [`schedule.md`](file:///c:/Users/ASUS/Desktop/DW-project/schedule.md), [`reports/validation_report.md`](file:///c:/Users/ASUS/Desktop/DW-project/reports/validation_report.md). |

---

## 3. Data Pipeline Architecture

```mermaid
flowchart TD
    subgraph Raw Data Layer
        A1["GeoNames Archive (cities15000.zip)"]
        A2["Wikipedia Snapshot (HTML)"]
        A3["Open-Meteo Weather JSON (46 files)"]
        A4["data/raw/MANIFEST.csv (49 SHA-256 Hashes)"]
    end

    subgraph Cleaning & Extraction
        A1 --> B1["src/arabic_aliases.py"]
        A2 --> B2["src/wikipedia_scraping.py"]
        A1 & A2 & A3 --> C1["src/clean.py"]
        C1 --> D1["data/interim/geonames_clean.csv"]
        C1 --> D2["data/interim/wikipedia_clean.csv"]
        C1 --> D3["data/interim/weather_clean.csv"]
        C1 --> D4["data/rejected/* (audit log)"]
        C1 --> D5["data/interim/city_matches.csv"]
    end

    subgraph Integration & Transformation
        D1 & D2 & D5 --> E1["src/integrate.py"]
        D3 & D5 --> E2["src/dates.py"]
        E2 --> F1["src/transform.py"]
        F1 --> G1["data/processed/monthly_climate.csv (552 rows)"]
        F1 --> G2["data/processed/city_month_temperature.csv"]
        E1 & G1 --> H1["src/figures.py (6 Visualizations)"]
    end

    subgraph Validation & Publishing
        E1 --> V1["src/validate.py"]
        V1 --> PUB1["data/final/arab_world_cities.csv (46 x 26)"]
        V1 --> PUB2["data_dictionary.csv"]
        V1 --> PUB3["reports/validation_report.md (18/18 PASS)"]
    end
```

---

## 4. Row Count Conservation & Reconciliation

A core tenet of this pipeline is that **no row is silently dropped**. Every excluded record is categorized in `data/rejected/` with a specific rule code and explanation:

$$\text{Raw Records} = \text{Cleaned Interim Records} + \text{Rejected Records}$$

| Data Source | Raw Rows | Cleaned Rows | Rejected Rows | Conservation Status | Primary Rejection Reasons |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **GeoNames Gazetteer** | 34,248 | 1,538 | 32,710 | **Conserved (100%)** | Non-Arab country codes (32,630), PPLX/neighbourhoods (79), duplicates (1). |
| **Wikipedia Cities** | 46 | 46 | 0 | **Conserved (100%)** | All 46 cities matched within their respective countries. |
| **Open-Meteo Daily Weather** | 16,790 | 16,790 | 0 | **Conserved (100%)** | 46 cities × 365 calendar days (2025). |
| **Integrated Master** | 46 | 46 | 0 | **Conserved (100%)** | 1:1 join across GeoNames, Wikipedia, and Weather. |
| **Monthly Climate Aggregation** | — | 552 | 0 | **Conserved (100%)** | 46 cities × 12 local calendar months. |

---

## 5. Key Design Decisions

1. **Elevation via SRTM3 DEM Fallback:**
   The raw GeoNames `elevation` column is ~98% missing for Arab cities. The pipeline extracts ground elevation from the SRTM3 digital elevation model (`dem` column), maps the `-9999` sentinel to `NaN`, and flags the provenance via `elevation_source` (`dem` vs `elevation`).
2. **Within-Country Fuzzy Matching:**
   To prevent incorrect cross-border matches (e.g., Tripoli in Lebanon vs. Tripoli in Libya), fuzzy matching (`rapidfuzz.fuzz.token_sort_ratio`) operates strictly within the matching ISO country code. Thresholds: $\ge 90$ auto-accepted, $80\text{--}89$ flagged for manual review, $<80$ rejected.
3. **Local Calendar Days with UTC Intervals:**
   Open-Meteo daily weather represents local calendar days. To avoid timezone distortion across the Arab world (UTC+0 to UTC+4), daily observations preserve `date_local` while calculating exact UTC start/end timestamps, daylight saving status, and day lengths (23, 24, or 25 hours).
4. **Offline Evaluation Guarantee:**
   The entire pipeline can execute without network access by defaulting to `--skip-download` and utilizing the 49 validated raw files in `data/raw/`.

---

## 6. Quickstart & Installation

### Requirements
- Python 3.11, 3.12, 3.13, or 3.14
- Standard scientific stack (`pandas`, `requests`, `matplotlib`, `pyyaml`, `rapidfuzz`)

### Setup
```sh
# Clone the repository
git clone https://github.com/0xZeinab/DW-project.git
cd DW-project

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
python -m pip install -r requirements.txt
```

---

## 7. Execution Guide

### 7.1 Single-Command Pipeline Execution
Run all 9 pipeline stages end-to-end completely offline:

```sh
python pipeline.py
```

*Example Output:*
```text
================================================================================
                    PIPELINE EXECUTION SUMMARY REPORT
================================================================================
#   Stage Name                Role                     Status    Time (s)  Output
--------------------------------------------------------------------------------
1   verification_profiling    Role 1 (Files & Profili  ✓ SUCCESS 1.18      data/raw/MANIFEST.csv
2   wikipedia_extraction      Role 3 (Scraping)        ✓ SUCCESS 0.04      data/interim/wikipedia_cities.csv
3   arabic_normalization      Role 3 (Text Processing  ✓ SUCCESS 0.27      data/interim/geonames_arabic_aliases.csv
4   cleaning_matching         Role 4 (Cleaning)        ✓ SUCCESS 1.85      data/interim/geonames_clean.csv
5   weather_integration       Role 2 (API & Integrati  ✓ SUCCESS 1.22      data/processed/weather_processed.csv
6   dates_timezones           Role 5 (Dates)           ✓ SUCCESS 0.70      data/processed/weather_dates.csv
7   reshaping_aggregation     Role 5 (Transform)       ✓ SUCCESS 0.14      data/processed/monthly_climate.csv
8   visualizations            Role 5 (Figures)         ✓ SUCCESS 1.92      reports/figures/fig1_monthly_temperature_6_cities.png
9   validation_publishing     Role 6 (Validation & Pu  ✓ SUCCESS 0.14      data/final/arab_world_cities.csv
--------------------------------------------------------------------------------
Total Stages Executed: 9 | Elapsed Time: 7.47 s | Status: PIPELINE COMPLETED SUCCESSFULLY
================================================================================
```

### 7.2 CLI Options
- **Verification only** (Stage 1 & Stage 9):
  ```sh
  python pipeline.py --verify-only
  ```
- **Run a single stage**:
  ```sh
  python pipeline.py --stage 4          # by number
  python pipeline.py --stage validate   # by name
  ```
- **Allow live asset downloads** (if raw files are absent):
  ```sh
  python pipeline.py --download
  ```

### 7.3 Running Tests
Run the comprehensive unit test suite:
```sh
python -m unittest discover tests
```

---

## 8. Repository Layout

```text
├── data/
│   ├── raw/                 # 49 raw assets & MANIFEST.csv (SHA-256 verified)
│   ├── interim/             # Cleaned single-source tables & match maps
│   ├── rejected/            # Full audit logs for all excluded records
│   ├── processed/           # Multi-source integrated & transformed tables
│   └── final/               # Canonical published dataset (arab_world_cities.csv)
├── logs/
│   └── pipeline.log         # UTC-timestamped execution log
├── reports/
│   ├── figures/             # 6 analytical charts (PNG)
│   ├── cleaning_summary.md  # Data cleaning methodology & change logs
│   ├── integration_report.md# Merge statistics & cardinality
│   ├── dst_report.md        # Daylight saving analysis
│   └── validation_report.md # 18/18 automated quality assertions
├── src/
│   ├── profiling.py         # M1: Raw verification & profiling
│   ├── api_weather.py       # M2: Open-Meteo API ingestion
│   ├── integrate.py         # M2: 3-way dataset integration
│   ├── wikipedia_scraping.py# M3: Wikipedia scraping
│   ├── arabic_aliases.py    # M3: Arabic script normalization
│   ├── city_match.py        # M4: Shared fuzzy matcher
│   ├── clean.py             # M4: Cleaning & reconciliation
│   ├── dates.py             # M5: IANA time zones & DST
│   ├── transform.py         # M5: Monthly climate aggregations
│   ├── figures.py           # M5: Analytical visualizations
│   └── validate.py          # M6: Quality assertions & publishing
├── tests/                   # Complete unit test suite (17+ tests)
├── data_dictionary.csv      # Complete column documentation (26 cols)
├── pipeline.py              # Master offline orchestrator
├── schedule.md              # Production automation guide
├── config.yaml              # Project parameters & bounds
└── requirements.txt         # Pinned runtime dependencies
```

---

## 9. License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
