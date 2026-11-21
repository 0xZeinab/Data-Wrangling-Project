# Data Quality Report — GeoNames Dataset

## 1. Dataset Overview

The GeoNames `cities15000` dataset was selected as the primary geographic data source for the Arab World Cities project.

The dataset contains information about cities and populated places, including names, geographic coordinates, country codes, population, elevation, and time zones.

### Initial Dataset Statistics

| Metric | Value |
|---|---:|
| Total Rows | 34,248 |
| Total Columns | 19 |
| Memory Usage | Approximately 5 MB |
| Duplicate Rows | 0 |
| Duplicate GeoNames IDs | 0 |

The dataset was successfully loaded using Pandas as a tab-separated UTF-8 text file without a header row. Column names were assigned according to the official GeoNames data format.

## 2. Dataset Schema

The dataset contains the following 19 columns:

| Column | Description |
|---|---|
| geonameid | Unique GeoNames identifier |
| name | Name of the geographical feature |
| asciiname | ASCII representation of the name |
| alternatenames | Alternative names and spellings |
| latitude | Geographic latitude |
| longitude | Geographic longitude |
| feature_class | Main feature classification |
| feature_code | Specific feature classification |
| country_code | ISO country code |
| cc2 | Alternate country codes |
| admin1_code | First-level administrative division |
| admin2_code | Second-level administrative division |
| admin3_code | Third-level administrative division |
| admin4_code | Fourth-level administrative division |
| population | Population estimate |
| elevation | Elevation above sea level in meters |
| dem | Digital elevation model value |
| timezone | IANA time zone identifier |
| modification_date | Last modification date |

## 3. Data Types Analysis

The dataset contains three main data types:

| Data Type | Number of Columns |
|---|---:|
| Integer (int64) | 3 |
| Float (float64) | 3 |
| Object | 13 |

The numeric columns include geographic coordinates, population, elevation, and elevation model values. Text columns include names, administrative codes, feature classifications, and time zones.

The initial data types were retained during profiling. No type conversions were performed on the raw data.

## 4. Descriptive Statistics

The initial descriptive analysis revealed the following observations:

- The dataset contains 32,374 unique city names in the `name` column.
- The `asciiname` column contains 32,223 unique values.
- The `feature_class` column contains only one distinct value (`P`), indicating that all records belong to populated-place features.
- The `feature_code` column contains 17 distinct values.
- Population values range from 0 to 24,874,500.
- Latitude values range from approximately -54.81 to 78.22.
- Longitude values range from approximately -176.17 to 179.36.
- The `elevation` column contains only 4,496 non-null values.

Repeated city names do not necessarily indicate duplicate records because different cities may share the same name across countries or regions.

## 5. Missing Values Analysis

Missing values were calculated for all 19 columns.

### Missing Values Summary

| Column | Missing Count | Missing Percentage |
|---|---:|---:|
| cc2 | 34,227 | 99.94% |
| admin4_code | 31,094 | 90.79% |
| elevation | 29,752 | 86.87% |
| admin3_code | 19,297 | 56.34% |
| admin2_code | 5,199 | 15.18% |
| alternatenames | 3,343 | 9.76% |
| admin1_code | 25 | 0.07% |
| country_code | 19 | 0.06% |
| geonameid | 0 | 0.00% |
| name | 0 | 0.00% |
| asciiname | 0 | 0.00% |
| latitude | 0 | 0.00% |
| longitude | 0 | 0.00% |
| feature_class | 0 | 0.00% |
| feature_code | 0 | 0.00% |
| population | 0 | 0.00% |
| dem | 0 | 0.00% |
| timezone | 0 | 0.00% |
| modification_date | 0 | 0.00% |

### Missing Values Observations

- The `cc2` column is almost entirely empty and may not be useful for the main analysis.
- The `admin4_code` and `admin3_code` columns have substantial missing values.
- The `elevation` column has a high missing percentage (86.87%), which may limit its usefulness in elevation-related visualizations.
- Missing `alternatenames` values may affect city-name matching during integration with Wikipedia.
- The `country_code` column has only 19 missing records, but this field is important for identifying Arab countries.

Missing values will be evaluated according to their relevance to the project rather than automatically removed.

## 6. Duplicate Records Analysis

Two duplicate checks were performed:

| Check | Result |
|---|---:|
| Fully duplicated rows | 0 |
| Duplicated geonameid values | 0 |

No duplicate records or duplicate GeoNames identifiers were detected.

The `geonameid` field can therefore serve as the unique identifier for GeoNames records during subsequent processing.

## 7. Special Values Investigation

Additional checks identified two types of special numeric values.

### 7.1 Zero Population

Three records were found with `population = 0`.

| GeoNames ID | Name | Country Code |
|---:|---|---|
| 20722 | Thomas Magena home | KE |
| 22056 | Plymouth | MS |
| 25665 | Ngerulmud | PW |

These records belong to Kenya (KE), Montserrat (MS), and Palau (PW).

All three countries are outside the project's Arab-world scope. They will therefore not be included in the Arab-country subset.

The original records will remain unchanged in the raw dataset.

### 7.2 DEM Special Values

A total of 58 records contain `-9999` in the `dem` column.

According to the GeoNames documentation, this value indicates unavailable elevation information in the underlying elevation data.

These values should be treated as missing during the cleaning stage rather than interpreted as actual elevation measurements.

The raw values will be preserved in the original source file.

## 8. Arab Countries Filtering

The project focuses on cities in the 22 Arab countries.

The following ISO country codes were used to extract the initial Arab-world subset:

DZ, BH, KM, DJ, EG, IQ, JO, KW, LB, LY, MR, MA, OM, PS, QA, SA, SO, SD, SY, TN, AE, YE.

### Filtering Results

| Metric | Value |
|---|---:|
| Original Dataset Rows | 34,248 |
| Arab Countries Dataset Rows | 1,618 |
| Columns Retained | 19 |
| Countries Represented | 22 |
| Percentage of Original Records Retained | 4.72% |

### Records per Country

| Country Code | Number of Records |
|---|---:|
| AE | 63 |
| BH | 8 |
| DJ | 7 |
| DZ | 295 |
| EG | 242 |
| IQ | 105 |
| JO | 34 |
| KM | 3 |
| KW | 18 |
| LB | 18 |
| LY | 59 |
| MA | 180 |
| MR | 26 |
| OM | 28 |
| PS | 45 |
| QA | 26 |
| SA | 98 |
| SD | 76 |
| SO | 42 |
| SY | 90 |
| TN | 130 |
| YE | 25 |
| **Total** | **1,618** |

Algeria has the largest number of records (295), followed by Egypt (242) and Morocco (180).

Comoros has the smallest number of records (3).

These counts represent GeoNames records included in the `cities15000` source, not the total number of cities in each country.

## 9. Initial Data Quality Assessment

The GeoNames dataset provides a consistent structure and a unique identifier for each record.

However, several data quality concerns were identified:

1. High missing-value percentages in elevation and administrative fields.
2. Missing alternate names that may complicate matching with external city datasets.
3. Special `-9999` values in the DEM column.
4. A small number of records with zero population.
5. Differences in city-name spelling and representation that may affect integration with Wikipedia.

The dataset is suitable as the primary geographic source for the project, subject to the cleaning, filtering, and validation steps described in the pipeline.

## 10. Recommended Actions for Subsequent Pipeline Stages

| Issue | Recommended Action | Pipeline Stage |
|---|---|---|
| Missing country codes | Investigate the affected records | Cleaning |
| Missing elevation | Preserve missing values and assess their impact | Cleaning |
| DEM = -9999 | Convert to missing in the cleaned copy | Cleaning |
| Population = 0 | Investigate and apply a documented policy | Cleaning |
| Missing alternate names | Use alternative matching strategies where necessary | Integration |
| Different city-name spellings | Match names within the same country | Integration |
| Administrative missing values | Retain unless required for analysis | Cleaning |
| Arab-world scope | Use the defined country-code list | Transformation / Integration |

## 11. Raw Data Preservation

The original GeoNames dataset was not modified during the initial profiling process.

All profiling and filtering operations were performed on Pandas DataFrames.

The Arab-world subset was created as a separate DataFrame, preserving the original dataset.

No records were permanently deleted, and no missing or special values were replaced in the raw source.

## 12. Conclusion

The initial profiling stage successfully evaluated the GeoNames dataset and identified its structure, completeness, uniqueness, and potential quality issues.

The original dataset contains 34,248 records and 19 columns. After filtering by the 22 Arab-country codes, 1,618 records were retained for the project's initial Arab-world subset.

The findings provide a documented foundation for the upcoming cleaning, transformation, and integration stages.
13. Wikipedia Dataset — Initial Data Quality Assessment

13.1 Dataset Overview

The Wikipedia page "List of largest cities in the Arab world" was selected as the secondary source for city population information.

The page was accessed successfully using an HTTP request, and the HTML snapshot was saved for reproducibility.

Initial Dataset Statistics

| Metric | Value |
|---|---:|
| Total Rows | 46 |
| Total Columns | 6 |
| Unique Cities | 46 |
| Unique Countries | 20 |
| Duplicate Rows | 0 |
| Duplicate City Names | 0 |
| Duplicate Country-City Pairs | 0 |

The extracted table contains six columns: Rank, Country, City, Population, Founding date, and Image.

13.2 Missing Values Analysis

Missing values were calculated for all six columns.

Missing Values Summary

| Column | Missing Count | Missing Percentage |
|---|---:|---:|
| Image | 46 | 100.00% |
| Rank | 0 | 0.00% |
| Country | 0 | 0.00% |
| City | 0 | 0.00% |
| Population | 0 | 0.00% |
| Founding date | 0 | 0.00% |

Missing Values Observations

The Image column is completely empty and does not contribute to the project's required analysis.

The Founding date column is populated but is not required for the project's main objectives.

No missing values were detected in the City, Country, or Population columns.

13.3 Population Analysis

The descriptive analysis of the Population column revealed the following:

| Statistic | Value |
|---|---:|
| Count | 46 |
| Mean | 3,171,152 |
| Standard Deviation | 3,618,946 |
| Minimum | 1,021,000 |
| Median | 1,945,000 |
| Maximum | 23,200,000 |

All 46 population values are positive.

The population values are sorted in descending order according to the Rank column.

The Rank column contains sequential values, with no missing ranks.

13.4 Country Distribution

The dataset represents 20 countries.

Cities per Country — Top Five

| Country | Number of Cities |
|---|---:|
| Saudi Arabia | 7 |
| Iraq | 6 |
| Morocco | 6 |
| United Arab Emirates | 3 |
| Yemen | 3 |

Saudi Arabia has the largest number of listed cities, followed by Iraq and Morocco.

13.5 Data Quality Observations

The initial profiling revealed the following observations:

- The dataset has a consistent tabular structure.
- No duplicate rows or duplicate city names were detected.
- The Image column contains 100% missing values.
- Population estimates may refer to different years.
- Population definitions may differ between cities and sources, such as city proper, urban area, or metropolitan area.
- City names and country labels may differ from their GeoNames representations.

Population values should therefore be evaluated carefully before being used in direct comparisons with GeoNames.

13.6 Recommended Actions

| Issue | Recommended Action | Pipeline Stage |
|---|---|---|
| Empty Image column | Exclude from the analytical dataset | Cleaning |
| Founding date column | Retain in raw snapshot and exclude if unnecessary | Cleaning |
| Different population definitions or years | Document source context | Integration / Validation |
| Different city-name spellings | Normalize names and match within the same country | Integration |
| Population values | Preserve original values and verify before comparison | Validation |

13.7 Raw Data Preservation

The original Wikipedia HTML snapshot was saved separately in the raw data directory.

The extracted table was saved as an interim CSV file.

The raw HTML snapshot was not modified, and all extraction and profiling operations were performed separately.

14. Multi-Source Data Quality Considerations

The two sources provide complementary information:

GeoNames provides geographic identifiers, coordinates, country codes, population, elevation, and time zones.

Wikipedia provides a list of selected large Arab-world cities and their reported population estimates.

The sources differ in coverage, structure, and population definitions.

GeoNames contains 1,618 records after filtering by the 22 Arab-country codes, whereas the extracted Wikipedia table contains 46 city records from 20 countries.

These record counts should not be interpreted as directly comparable measures of city coverage.

The integration stage will require country-aware city-name matching, careful handling of population differences, and documentation of unmatched records.

15. Updated Conclusion

The initial profiling stage evaluated two complementary data sources for the Arab World Cities project.

GeoNames provides the primary geographic dataset, containing 34,248 original records and 19 columns. Filtering by the 22 Arab-country codes produced an initial subset of 1,618 records.

Wikipedia provides a secondary dataset containing 46 selected city records across 20 countries, with population information.

Both sources were successfully retrieved and profiled. Their structural characteristics, missing values, duplicate records, and

16. Open-Meteo Historical Weather API — Initial Data Quality Assessment

16.1 Dataset Overview

The Open-Meteo Historical Weather API was selected as the third data source to provide historical daily weather information for cities in the Arab world.

An initial API request was performed using Cairo, Egypt, as a test location for the year 2025.

The request returned a successful HTTP response (Status Code: 200).

Initial Dataset Statistics

| Metric | Value |
|---|---:|
| Total Rows | 365 |
| Total Columns | 5 |
| Date Range | 2025-01-01 to 2025-12-31 |
| Missing Values | 0 |
| Duplicate Rows | 0 |
| Duplicate Dates | 0 |
| File Format | JSON |
| File Size | 12,461 bytes |

The extracted daily dataset contains the following columns:

- time
- temperature_2m_mean
- temperature_2m_max
- temperature_2m_min
- precipitation_sum

16.2 Data Types Analysis

The initial data types were identified as follows:

| Column | Data Type |
|---|---|
| time | object |
| temperature_2m_mean | float64 |
| temperature_2m_max | float64 |
| temperature_2m_min | float64 |
| precipitation_sum | float64 |

The time column will be converted to datetime during the transformation stage. The original API response will remain unchanged.

16.3 Descriptive Statistics

The descriptive analysis revealed the following observations:

| Statistic | Mean Temperature (°C) | Maximum Temperature (°C) | Minimum Temperature (°C) | Precipitation (mm) |
|---|---:|---:|---:|---:|
| Count | 365 | 365 | 365 | 365 |
| Mean | 24.20 | 30.75 | 17.88 | 0.039 |
| Standard Deviation | 6.10 | 7.10 | 5.22 | 0.224 |
| Minimum | 12.10 | 16.00 | 6.80 | 0.00 |
| Median | 24.80 | 31.60 | 18.40 | 0.00 |
| Maximum | 35.40 | 44.40 | 27.40 | 2.70 |

These statistics describe the daily weather observations returned for the Cairo test location during 2025.

16.4 Missing Values Analysis

Missing values were checked for all five columns.

| Column | Missing Count | Missing Percentage |
|---|---:|---:|
| time | 0 | 0.00% |
| temperature_2m_mean | 0 | 0.00% |
| temperature_2m_max | 0 | 0.00% |
| temperature_2m_min | 0 | 0.00% |
| precipitation_sum | 0 | 0.00% |

No missing values were detected in the retrieved dataset.

16.5 Duplicate Records Analysis

Two duplicate checks were performed:

| Check | Result |
|---|---:|
| Fully duplicated rows | 0 |
| Duplicated dates | 0 |

No duplicate records or dates were detected.

16.6 Data Consistency Validation

Additional validation checks were performed to evaluate the consistency of the weather variables.

| Validation Check | Result |
|---|---|
| Date range starts on 2025-01-01 | True |
| Date range ends on 2025-12-31 | True |
| Expected number of records | 365 |
| Actual number of records | 365 |
| Minimum temperature ≤ Mean temperature | True |
| Mean temperature ≤ Maximum temperature | True |
| Negative precipitation values | 0 |

All performed consistency checks passed successfully.

16.7 Location and Time Zone Information

The API request used the following parameters:

| Parameter | Value |
|---|---|
| City | Cairo, Egypt |
| Requested Latitude | 30.0444 |
| Requested Longitude | 31.2357 |
| Returned Latitude | 30.052723 |
| Returned Longitude | 31.190199 |
| Requested Time Zone | Africa/Cairo |
| Year | 2025 |

The returned coordinates differ slightly from the requested coordinates because the API provides weather information for the selected grid location.

The returned location and time zone information should be preserved for traceability.

16.8 Data Quality Observations

The initial profiling revealed the following observations:

- The API returned a successful response.
- The dataset contains 365 daily records covering the complete year 2025.
- No missing values or duplicate dates were detected.
- Temperature measurements passed the basic consistency checks.
- No negative precipitation values were detected.
- The time column requires conversion to datetime during transformation.
- The current profiling results represent a single test location and do not establish the quality or completeness of weather data for all project cities.

16.9 Raw Data Preservation

The original API response was saved in JSON format in the raw data directory.

File name: openmeteo_cairo_2025.json

File size: 12,461 bytes.

SHA-256:

e5e1c5df8e50c21fc265dae8ddfb93e3b536b70f5057bd6d7d2b0caba7944900

The original JSON response was preserved without modification. A separate DataFrame was created for profiling and analysis.

16.10 Recommended Actions

| Issue | Recommended Action | Pipeline Stage |
|---|---|---|
| Time stored as object | Convert to datetime in the processed dataset | Transformation |
| Multiple city requests | Retrieve weather data using each city's coordinates | Ingestion |
| Different time zones | Preserve the requested time zone and document date handling | Transformation |
| API response structure | Validate daily arrays and their lengths | Validation |
| Raw response integrity | Preserve original JSON responses and their hashes | Publishing / Documentation |

16.11 Scope and Limitations

The current Open-Meteo profiling was performed using Cairo as a test location.

The results confirm that the API request and initial profiling process work successfully for this location.

Further requests are required to collect historical weather data for the remaining selected Arab-world cities.

The Cairo test dataset should not be treated as the final weather dataset for the entire project.

17. Updated Overall Conclusion

The initial profiling stage evaluated three complementary data sources for the Arab World Cities project.

GeoNames provides the primary geographic dataset, Wikipedia provides supplementary city population information, and Open-Meteo provides historical daily weather observations.

The initial profiling identified the structure, completeness, uniqueness, and potential quality issues of each source.

The Open-Meteo API was successfully tested using Cairo for the year 2025, producing 365 daily records with no missing values or duplicate dates.

The findings provide a documented foundation for the subsequent ingestion, cleaning, transformation, integration, and validation stages.

All original source data is preserved separately from extracted and processed datasets.
