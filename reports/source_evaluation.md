# Source Evaluation — Arab World Cities Dataset

## 1. Project Overview

This report evaluates the three heterogeneous data sources used to build the Arab World Cities Dataset. Each source is assessed based on reliability, readability, cleanliness, and longevity.

The evaluation includes both the initial assessment based on the project specifications and observations obtained from inspecting the downloaded files and the actual API and web responses.

The three sources are:

1. GeoNames cities15000 downloadable dataset.
2. Open-Meteo Historical Weather API.
3. Wikipedia — List of Largest Cities in the Arab World.

---

## 2. Source 1: GeoNames

- **Source name:** GeoNames
- **Source type:** Downloadable tab-separated text file (ZIP archive).
- **Source URL:** https://download.geonames.org/export/dump/cities15000.zip
- **Data provided:** City names, country codes, geographical coordinates, elevation, population, time zones, and alternate names.

### Evaluation

| Criterion | Assessment | Explanation |
|---|---|---|
| Reliability | High | GeoNames is a dedicated geographical database providing structured geographical information. |
| Readability | Medium | The downloaded file is tab-separated, uses UTF-8 encoding, and has no header row. Column names must be assigned using the official GeoNames readme. |
| Cleanliness | Medium | The dataset contains missing values, zero population values, and alternate names stored in a single field. |
| Longevity | High | GeoNames provides downloadable geographical datasets and maintains publicly accessible data exports. |

### Actual Data Inspection

The downloaded GeoNames dataset was inspected using Python and pandas.

- Total records: **34,248**.
- Total columns: **19**.
- Data types: 3 integer columns, 3 floating-point columns, and 13 object columns.
- Unique city names: 32,374.
- Unique country codes: 243.
- Duplicate rows: 0.
- Duplicate GeoNames IDs: 0.

### Arab Countries Subset

The dataset was filtered using the 22 Arab League country codes.

- Arab-country records: **1,618**.
- Number of Arab countries represented: **22**.
- Percentage of the original dataset: approximately **4.72%**.

### Observed Data Quality Issues

The inspection identified the following missing values:

| Column | Missing Values | Missing Percentage |
|---|---:|---:|
| cc2 | 34,227 | 99.94% |
| admin4_code | 31,094 | 90.79% |
| elevation | 29,752 | 86.87% |
| admin3_code | 19,297 | 56.34% |
| admin2_code | 5,199 | 15.18% |
| alternatenames | 3,343 | 9.76% |
| admin1_code | 25 | 0.07% |
| country_code | 19 | 0.06% |

Additional observations:

- Three records have a population value of zero; these records are outside the selected Arab-country subset.
- The `dem` column contains -9999 values, which represent missing elevation-model data.
- The `feature_class` column contains only the value `P`, representing populated places.
- Latitude and longitude values require geographical validation during the validation stage.

### Known Defects

- No header row.
- Some cities have zero population values.
- Missing values exist in several administrative and geographical columns.
- Alternate names are stored in one field.
- Time zone information requires proper interpretation.
- Some elevation-related fields contain special missing-value indicators.

### Planned Handling

- Assign column names using the official GeoNames readme.
- Preserve the original raw ZIP archive.
- Extract the Arab League countries using country codes.
- Treat zero population as missing during the cleaning stage.
- Interpret special missing-value indicators appropriately.
- Inspect alternate names and time zone fields.
- Validate geographical coordinates in later pipeline stages.

---

## 3. Source 2: Open-Meteo Historical Weather API

- **Source name:** Open-Meteo
- **Source type:** REST API.
- **Source URL:** https://open-meteo.com/en/docs/historical-weather-api
- **Data provided:** Historical daily weather observations, including mean, maximum, and minimum temperature and precipitation.

### Evaluation

| Criterion | Assessment | Explanation |
|---|---|---|
| Reliability | High | Open-Meteo provides a dedicated historical weather API with documented parameters and structured responses. |
| Readability | Medium | Responses are provided in JSON format and require parsing and conversion into tabular data. |
| Cleanliness | Medium | Daily weather values are returned as parallel lists, requiring consistent date alignment and validation. |
| Longevity | Medium | The API is publicly documented, but endpoint availability and response behavior should be monitored. |

### Actual API Inspection

A sample historical weather request was performed for Cairo, Egypt, covering the full year 2025.

**Request configuration:**

- Requested location: Cairo, Egypt.
- Requested latitude: 30.0444.
- Requested longitude: 31.2357.
- Start date: 2025-01-01.
- End date: 2025-12-31.
- Time zone: Africa/Cairo.
- Frequency: Daily.

**Requested weather variables:**

- `temperature_2m_mean`
- `temperature_2m_max`
- `temperature_2m_min`
- `precipitation_sum`

### Actual Response Observations

- HTTP response status: **200 (successful)**.
- Returned records: **365 daily observations**.
- Returned weather variables: **4**.
- Resulting DataFrame shape: **365 rows × 5 columns**, including the date column.
- Returned time zone: `Africa/Cairo`.
- Returned grid-point coordinates: approximately latitude 30.052723 and longitude 31.190199.

The returned coordinates differ slightly from the requested coordinates because the API provides weather data for its corresponding grid point.

### Observed Data Quality Results

| Check | Result |
|---|---|
| Date range | 2025-01-01 to 2025-12-31 |
| Expected daily records | 365 |
| Actual daily records | 365 |
| Missing values | 0 |
| Duplicate dates | 0 |
| Negative precipitation values | 0 |
| Minimum temperature ≤ Mean temperature | True |
| Mean temperature ≤ Maximum temperature | True |

The weather variables were successfully converted into numerical columns, while the date column was initially represented as an object data type.

### Known Defects and Limitations

- Daily weather variables are returned as parallel lists.
- A separate API request is required for each city.
- API requests may fail or return incomplete responses.
- Returned coordinates may represent a nearby grid point rather than the exact requested coordinates.
- Weather observations must be associated with the correct city and time zone.
- The current inspection covers Cairo only and does not establish the quality or completeness of responses for all Arab cities.

### Planned Handling

- Preserve the original JSON responses.
- Use request timeouts and retry handling during API ingestion.
- Convert parallel lists into structured tabular data.
- Associate each weather response with its corresponding city.
- Validate response dates, missing values, and numerical consistency.
- Convert and standardize dates and time zones during the dates and transformation stage.
- Record failed or incomplete requests.

**Important:** The current Cairo response is a sample used for source inspection and profiling. Fetching one year of weather data for every selected city remains part of the API ingestion and integration stage.

---

## 4. Source 3: Wikipedia — Largest Cities in the Arab World

- **Source name:** Wikipedia — List of Largest Cities in the Arab World.
- **Source type:** HTML web page.
- **Source URL:** https://en.wikipedia.org/wiki/List_of_largest_cities_in_the_Arab_world
- **Data provided:** City names, countries, population figures, founding dates, and other table information.

### Evaluation

| Criterion | Assessment | Explanation |
|---|---|---|
| Reliability | Medium | The page is collaboratively maintained, and population figures depend on the references and definitions used. |
| Readability | High | City information is presented in HTML tables that can be extracted using pandas. |
| Cleanliness | Low | Population figures may refer to different years and geographical definitions, making direct comparison difficult. |
| Longevity | Medium | The page is publicly accessible but may change over time as information is edited. |

### Actual Web Page Inspection

The Wikipedia page was accessed using Python requests with a descriptive User-Agent.

- HTTP response status: **200 (successful)**.
- HTML response size: **286,946 bytes** at the initial inspection.
- Number of HTML tables detected: **3**.
- The city data was extracted from the second detected table (`tables[1]`).

The original HTML response was saved as a raw snapshot to preserve the collected source.

### Extracted Dataset Structure

The extracted city table contains:

- Total records: **46**.
- Total columns: **6**.
- Unique cities: **46**.
- Unique countries: **20**.

Extracted columns:

1. `Rank`
2. `Country`
3. `City`
4. `Population`
5. `Founding date`
6. `Image`

### Data Types and Missing Values

| Column | Data Type | Missing Values |
|---|---|---:|
| Rank | int64 | 0 |
| Country | object | 0 |
| City | object | 0 |
| Population | int64 | 0 |
| Founding date | object | 0 |
| Image | float64 | 46 |

The `Image` column contains no usable values in the extracted table and is therefore entirely missing.

### Observed Data Quality Results

- Duplicate rows: **0**.
- Duplicate city names: **0**.
- Duplicate country-city pairs: **0**.
- Non-positive population values: **0**.
- Rank values are sequential.
- Population values are sorted in descending order by rank.

Population statistics:

| Statistic | Population |
|---|---:|
| Count | 46 |
| Mean | 3,171,152 |
| Minimum | 1,021,000 |
| Median | 1,945,000 |
| Maximum | 23,200,000 |

The extracted population column was successfully interpreted as numerical data during profiling.

### Known Defects and Limitations

- Population figures refer to different years.
- Population definitions may refer to city proper or metropolitan areas.
- Footnotes and source-specific information may require additional interpretation.
- English city spellings may differ from GeoNames.
- The `Image` column is entirely missing in the extracted table.
- Population figures cannot be assumed to be directly comparable without examining their references and definitions.

### Planned Handling

- Preserve the original HTML snapshot.
- Extract the city table into an interim CSV file.
- Inspect population values and their corresponding years and definitions where available.
- Remove footnote markers from population values while preserving relevant source information.
- Normalize city names before matching.
- Match cities within the same country.
- Review uncertain fuzzy matches manually.
- Document unmatched and ambiguous records during the integration and cleaning stages.

---

## 5. Evaluation Summary

The three sources provide complementary information for building the Arab World Cities Dataset.

| Source | Main Contribution | Main Limitations |
|---|---|---|
| GeoNames | Geographical information, coordinates, population, elevation, and time zones. | Missing values, zero population values, and alternate names stored in one field. |
| Open-Meteo | Historical daily weather observations. | Parallel-list JSON structure, separate requests per city, and possible incomplete API responses. |
| Wikipedia | Additional city population figures, country information, and city references. | Different population years and definitions, possible spelling differences, and missing image information. |

### Overall Assessment

GeoNames provides the geographical foundation of the project, Wikipedia provides supplementary city population information, and Open-Meteo provides historical weather observations.

The sources have different structures, coverage, and quality characteristics. Combining them requires careful standardization, cleaning, matching, and validation.

The initial profiling results establish a baseline for the subsequent pipeline stages. Raw source files must remain unchanged to ensure reproducibility and traceability.

### Scope and Status of This Evaluation

This report documents source evaluation and the initial inspection of the collected data.

The following activities remain part of subsequent team responsibilities:

- Full weather data ingestion for all selected cities.
- Ethical scraping and additional population text processing.
- Missing-value treatment and fuzzy matching.
- Date and time-zone transformation.
- Data integration and match review.
- Final validation and publishing.

The findings in this report should be updated if additional data collection reveals new source limitations or quality issues.
