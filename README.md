# Data-Wrangling-Project

## Wikipedia cities table (Role 3)

With Python 3.11 or newer, run these commands from the repository root.

```sh
python -m pip install -r requirements.txt
python src/wikipedia_scraping.py
```

The script reads the saved Wikipedia HTML in `data/raw/` offline and writes
`data/interim/wikipedia_cities.csv`. It identifies the city table by its
column names. The current snapshot contains 46 city rows from 20 countries.

| Column | Meaning |
| --- | --- |
| `city`, `country` | Wikipedia names with whitespace normalized and citation markers removed |
| `population_raw` | Text of the source population cell, including its number formatting |
| `population_wiki` | Population count as a whole number |
| `population_year` | Estimate year when stated in the population cell |
| `population_footnotes` | Citation markers from that same cell |

The current snapshot gives no year in the population cells. The separate
founding-date column describes the city’s history. Population definitions may
differ between sources, so the Wikipedia count stays in its own column.

To collect a new snapshot, pass a fresh dated path and replace the example
email with your contact address. The downloader checks robots.txt, identifies
itself, waits between requests and reuses an existing file at the given path.
Use that same `--html` path to replay the extraction offline.

```sh
python src/wikipedia_scraping.py --download --contact-email you@example.org --html data/raw/wikipedia_arab_cities_YYYY-MM-DD.html
```

Run the stage checks with `python -m unittest discover -s tests`.
