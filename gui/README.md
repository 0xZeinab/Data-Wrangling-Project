# Madar · Offline climate atlas

## Open the GUI

Download or clone the project, then extract the entire folder if you downloaded a ZIP.

- **Windows** — Double-click `Start-GUI.bat` in the project root.
- **Windows, macOS or Linux** — Open `gui/web/index.html` in a modern browser.

The included 2025 snapshot works without a server, Python, an API key or an internet connection. Keep the files in `gui/web` together. Only optional links to external sources need internet access.

## Connect the GUI to the pipeline

The atlas reads a local snapshot. Run the following commands from the repository root using the Python environment described in [How to Run](../README.md#3-how-to-run). If your final CSV files are already current, skip the first command.

```sh
python src/pipeline.py
python gui/refresh.py
```

On Windows, you can run `Start-GUI.bat --refresh` instead of the second command to refresh and open the atlas in one step. If an older tab is already open, reload it.

The refresh script uses only the Python standard library. It reads two files and joins them by GeoNames ID.

| Input | What the GUI uses |
| --- | --- |
| [arab_world_cities.csv](../data/final/arab_world_cities.csv) | City names, countries, coordinates, population, elevation and annual climate |
| [monthly_climate.csv](../data/final/monthly_climate.csv) | Monthly mean temperature, average daily highs and lows, and monthly precipitation |

The script checks for the same 46 cities and all 12 months of 2025 before replacing `gui/web/data.js`. It leaves the source CSVs unchanged. For another directory containing those two CSVs, use `python gui/refresh.py "path/to/final"`. A standalone download of the GUI folder can use this option without the rest of the pipeline.

## Make a single portable file

Run the following command from the repository root after refreshing the data.

```sh
python gui/bundle.py
```

Copy the resulting `gui/Madar-Offline.html` to another device and open it directly. Run the command again after changing the data or interface. This step is optional.

## Explore the atlas

- **Globe** — Drag to rotate, scroll or pinch to zoom, and select a country and region. Use the crosshair to return to the selection. Play cycles through the months.
- **Overview** — Filter by country or month. Select a map marker or ranking to open a city profile.
- **Compare cities** — Select up to four cities and switch between temperature and precipitation.
- **Data explorer** — Search city records or use the monthly temperature and precipitation views.
- **Methodology** — Review sources, checks and limitations.

The top toolbar changes the light or dark interface across all five pages. The globe's Day and Night buttons control Earth lighting separately.

## Coverage and credits

The original dataset covers 46 cities in 20 countries. The globe also shows 262 reference points in regions without a project city. These are estimates at individual points, not region-wide averages. They are excluded from city comparisons and rankings.

Egypt's 25 additional points use daily [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), aggregated into monthly and annual means for temperature and totals for precipitation. The other 237 points use [NASA POWER](https://power.larc.nasa.gov/docs/services/api/temporal/monthly/) MERRA-2 monthly temperature and precipitation rates multiplied by the number of days for precipitation totals. These sources use different models and spatial resolutions.

The separate reference snapshots in `web/points.js` and `web/boundaries.js` stay fixed when the city CSVs change. Boundaries and terrain come from [Natural Earth](https://www.naturalearthdata.com/). Boundaries may differ from current official divisions. The globe uses [ThreeGlobe example textures](https://github.com/vasturiano/three-globe/tree/master/example/img) and [Three.js clouds](https://threejs.org/examples/textures/planets/earth_clouds_1024.png). Lighting and clouds are illustrative. Fonts and icons are bundled with their licenses in `web/assets`.
