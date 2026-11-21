# Source Evaluation — Arab World Cities Dataset

## 1. Project Overview

This report evaluates the three data sources used to build the Arab World Cities Dataset. Each source is assessed based on reliability, readability, cleanliness, and longevity.

## 2. Source 1: GeoNames

- **Source name:** GeoNames
- **Source type:** Downloadable text file
- **Source URL:** https://download.geonames.org/export/dump/cities15000.zip
- **Data provided:** City names, country codes, geographical coordinates, elevation, population, time zones, and alternate names.

### Evaluation

| Criterion | Initial Assessment | Explanation |
|---|---|---|
| Reliability | High | GeoNames is a dedicated geographical database. |
| Readability | Medium | The file is tab-separated but has no header row. |
| Cleanliness | Medium | Some cities have zero population, and alternate names are stored in one field. |
| Longevity | High | GeoNames provides downloadable geographical datasets. |

### Known Defects
- No header row.
- Population values of zero for some cities.
- Alternate names stored in one cell.
- Time zone information requires proper interpretation.

### Planned Handling
- Assign column names using the official GeoNames readme.
- Treat zero population as missing.
- Preserve the original raw file.
- Inspect alternate names and time zone fields.

## 3. Source 2: Open-Meteo Historical Weather API

- **Source name:** Open-Meteo
- **Source type:** REST API
- **Source URL:** https://open-meteo.com/en/docs/historical-weather-api
- **Data provided:** Historical daily weather observations for selected cities.

### Evaluation

| Criterion | Initial Assessment | Explanation |
|---|---|---|
| Reliability | High | Provides a dedicated historical weather API. |
| Readability | Medium | JSON responses require parsing. |
| Cleanliness | Medium | Daily weather values are returned as parallel lists. |
| Longevity | To be verified | API availability and endpoint behavior should be monitored. |

### Known Defects
- Daily values are returned as parallel lists.
- A separate request is required for each city.
- API requests may fail or return incomplete responses.

### Planned Handling
- Save original JSON responses.
- Use request timeouts and retry handling.
- Convert parallel lists into structured tabular data.
- Record failed requests.

## 4. Source 3: Wikipedia

- **Source name:** Wikipedia — Largest Cities in the Arab World
- **Source type:** HTML Web Page
- **Source URL:** https://en.wikipedia.org/wiki/List_of_largest_cities_in_the_Arab_world
- **Data provided:** City names and population figures.

### Evaluation

| Criterion | Initial Assessment | Explanation |
|---|---|---|
| Reliability | Medium | Information is collaboratively maintained and references may vary. |
| Readability | High | Data is presented in HTML tables. |
| Cleanliness | Low | Population figures have different years and definitions. |
| Longevity | Medium | The page may change over time. |

### Known Defects
- Population figures refer to different years.
- Population definitions may refer to city proper or metropolitan areas.
- Footnotes are attached to population values.
- English city spellings may differ from GeoNames.

### Planned Handling
- Save the original HTML page.
- Extract population values and their corresponding years.
- Remove footnote markers from extracted values while preserving source information.
- Normalize city names before matching.
- Review uncertain matches manually.

## 5. Evaluation Summary

The three sources provide complementary information:

- GeoNames provides geographical and population information.
- Open-Meteo provides historical weather information.
- Wikipedia provides additional population figures and city references.

Combining these sources requires careful cleaning, standardization, and validation to ensure consistency and traceability.

**Note:** These are initial assessments based on the project specifications. They will be reviewed and updated after inspecting the downloaded files and actual API and web responses.
