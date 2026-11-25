# Integration Report — Arab World Cities Dataset

Generated automatically by `src/integrate.py`.

---

## Overview

Three sources were merged to build the final Arab World Cities dataset:

| Source | Role | Rows in |
|---|---|---:|
| GeoNames cities15000 (cleaned interim) | Primary geographic base | 1,538 (Arab subset) |
| Wikipedia largest Arab cities (cleaned interim) | City list + population | 46 |
| Open-Meteo weather API | Annual climate summary | 46 cities |

---

## Merge 1 — GeoNames <- Wikipedia

**Purpose:** Attach GeoNames coordinates, timezone, elevation, and geographic  
identifiers to each Wikipedia city entry.

| Property | Value |
|---|---|
| Join key | `asciiname` + `country_code` (within-country fuzzy match) |
| Algorithm | rapidfuzz `token_sort_ratio`, threshold = 80 |
| Cardinality | many-to-one (GeoNames) : one-to-one (Wikipedia) |
| GeoNames rows in | 1,538 |
| Wikipedia rows in | 46 |
| Matched | 46 |
| Unmatched Wikipedia cities | 0 |
| Rows out | 46 |

### Unmatched Wikipedia Cities

| City | Country | Reason |
|---|---|---|
| — | — | All cities matched |

---

## Merge 2 — Cities <- Weather

**Purpose:** Attach annual climate statistics to each matched city.

| Property | Value |
|---|---|
| Join key | `wiki_city` + `country_code` |
| Cardinality | one-to-one |
| Cities in | 46 |
| Cities with weather data | 46 |
| Cities without weather data | 0 |
| Rows out | 46 |

---

## Merge 3 — Final Integrated Dataset

**Purpose:** Select canonical columns and resolve population conflicts.

Population rule: use Wikipedia figure where available; fall back to GeoNames.

| Property | Value |
|---|---|
| Rows in | 46 |
| Rows out | 46 |
| Columns | 26 |
| Cities with GeoNames match | 46 |
| Cities with weather data | 46 |
| Cities with elevation data | 46 |

Output: `data/processed/integrated_cities.csv`

---

## Final Dataset Preview

```
  wiki_city         wiki_country country_code  latitude  longitude  annual_temp_mean  weather_records
      Cairo                Egypt           EG  30.06263   31.24967             24.04              365
    Baghdad                 Iraq           IQ  33.34058   44.40088             26.52              365
     Riyadh         Saudi Arabia           SA  24.68773   46.72185             28.07              365
   Khartoum                Sudan           SD  15.55177   32.53241             30.90              365
      Dubai United Arab Emirates           AE  25.07725   55.30927             28.36              365
 Alexandria                Egypt           EG  31.20176   29.91582             21.49              365
      Amman               Jordan           JO  31.95522   35.94503             19.28              365
Kuwait City               Kuwait           KW  29.36700   47.97429             27.86              365
 Casablanca              Morocco           MA  33.58831   -7.61138             18.88              365
    Algiers              Algeria           DZ  36.73225    3.08746             19.40              365
```

---

## Row Count Reconciliation

| Stage | Rows |
|---|---:|
| Wikipedia cities (input) | 46 |
| After Merge 1 (GeoNames attached) | 46 |
| After Merge 2 (Weather attached) | 46 |
| Final integrated_cities.csv | 46 |

> Row count is preserved throughout all merges (left-join strategy).  
> Unmatched cities appear with NULL values in the corresponding columns.

---

## Notes

- **Fuzzy matching threshold**: 80/100 (rapidfuzz token_sort_ratio).  
  Cities below this threshold are flagged as unmatched and kept with NULL GeoNames fields.
- **Population resolution**: Wikipedia figures are used where available because they  
  represent the specific cities in the Arab world list. GeoNames population is used as  
  a fallback.
- **Weather coverage**: Only cities successfully fetched by `api_weather.py` have  
  climate statistics. See `logs/pipeline.log` for failed requests.
- **Raw data preserved**: All original JSON responses are stored untouched in  
  `data/raw/weather/`. Hashes are recorded in `data/raw/MANIFEST.csv`.
