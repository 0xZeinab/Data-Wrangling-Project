# Data Validation Report — Arab World Cities Dataset

Generated automatically by `src/validate.py` on 2026-12-14 11:02:36 UTC.

## 1. Executive Summary

| Metric | Result |
|---|---|
| **Overall Validation Status** | **✅ ALL CHECKS PASSED (100%)** |
| **Total Automated Checks** | 18 |
| **Passed Checks** | 18 |
| **Failed Checks** | 0 |
| **Final Dataset Path** | `data/final/arab_world_cities.csv` |
| **Final Record Count** | 46 cities |

All data validation rules, integrity constraints, and physical plausibility boundaries were verified. The final dataset is certified clean, consistent, and ready for publication and analysis.

---

## 2. Validation Test Suite Results

| Category | Check | Status | Failing Rows | Details |
|---|---|:---:|---:|---|
| Schema | Row Count | ✅ PASS | 0 | Expected 46 rows, got 46 |
| Schema | Column Count | ✅ PASS | 0 | Expected 26 columns, got 26 |
| Schema | Required Columns | ✅ PASS | 0 | All required columns present |
| Integrity | Unique geonameid | ✅ PASS | 0 | 46 unique IDs out of 46 rows |
| Integrity | Unique (wiki_city, country_code) | ✅ PASS | 0 | Each city is unique within its country |
| Integrity | Mandatory Fields Non-Null | ✅ PASS | 0 | Zero nulls in essential fields |
| Range | Latitude Bounds [-90, 90] | ✅ PASS | 0 | Min: 2.03711, Max: 36.81897 |
| Range | Longitude Bounds [-180, 180] | ✅ PASS | 0 | Min: -15.9785, Max: 58.40778 |
| Range | Population Positive | ✅ PASS | 0 | Min: 1,021,000, Max: 23,200,000 |
| Range | Annual Mean Temp [-10, 50] °C | ✅ PASS | 0 | Min: 18.75 °C, Max: 30.9 °C |
| Range | Annual Max Temp [-10, 60] °C | ✅ PASS | 0 | Min: 31.4 °C, Max: 51.1 °C |
| Range | Annual Min Temp [-30, 45] °C | ✅ PASS | 0 | Min: -4.0 °C, Max: 21.8 °C |
| Range | Annual Precipitation >= 0 mm | ✅ PASS | 0 | Min: 8.8 mm, Max: 907.1 mm |
| Consistency | Complete Weather Records (365 days) | ✅ PASS | 0 | All 46 cities have 365 daily weather observations |
| Consistency | Fuzzy Match Score >= 80 | ✅ PASS | 0 | Lowest match score is 100 |
| Consistency | Temperature Order (min <= mean <= max) | ✅ PASS | 0 | Daily extremes logically bound the annual mean |
| Consistency | DEM Cleaned (No -9999 Sentinels) | ✅ PASS | 0 | All -9999 missing sentinels resolved to NaN/valid values |
| Consistency | Valid IANA Timezones | ✅ PASS | 0 | All 20 distinct timezones exist in IANA tz database |

---

## 3. End-to-End Row Count Reconciliation

| Stage | Dataset File | Records | Reconciliation Note |
|---|---|---:|---|
| **Raw Ingestion** | `data/raw/wikipedia_arab_cities.html` | 46 | Raw Wikipedia table extracted |
| **Raw Ingestion** | `data/raw/cities15000.zip` | 34,248 | Total world cities >= 15,000 pop |
| **Raw Ingestion** | GeoNames Arab League subset | 1,618 | Filtered by 22 Arab League country codes |
| **Raw Ingestion** | `data/raw/weather/*.json` | 46 | 1 response per city (365 days each) |
| **Cleaning (Interim)** | `data/interim/geonames_clean.csv` | 1,538 | Cleaned (80 non-city feature codes rejected) |
| **Cleaning (Interim)** | `data/interim/wikipedia_clean.csv` | 46 | 100% preserved Wikipedia cities |
| **Cleaning (Interim)** | `data/interim/city_matches.csv` | 46 | 46 / 46 cities matched (0 unmatched) |
| **Cleaning (Interim)** | `data/interim/weather_clean.csv` | 16,790 | 46 cities × 365 daily observations |
| **Transformation (Interim)** | `data/interim/weather_dates.csv` | 16,790 | Local to UTC intervals & DST metadata |
| **Transformation (Final)** | `data/final/monthly_climate.csv` | 552 | 46 cities × 12 local calendar months |
| **Transformation (Final)** | `data/final/city_month_temperature.csv` | 46 | City × month temperature grid |
| **Integration (Interim)** | `data/interim/integrated_cities.csv` | 46 | Clean 3-way integrated dataset |
| **Final Publication** | `data/final/arab_world_cities.csv` | **46** | Certified final delivery dataset |

> **Conservation of Records:** Throughout all stages, no cities were dropped silently. Every raw record was accounted for in either interim clean datasets or rejected files with documented reasons.

---

## 4. Quality Dimensions Evaluation

1. **Completeness:** 100% completeness for all essential identifiers, coordinates, timezones, and climate variables.
2. **Uniqueness:** 100% unique primary keys (`geonameid` and `(wiki_city, country_code)`). Zero duplicate records.
3. **Accuracy & Consistency:** Validated physical boundaries (latitudes within Arab League boundaries, precipitation >= 0, temperature min <= mean <= max).
4. **Timeliness & Temporal Validity:** All 365 days of year 2025 accounted for with exact local-to-UTC day boundary mapping and DST transition handling.
