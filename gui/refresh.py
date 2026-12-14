"""Refresh the offline atlas from this project's two final CSV tables."""

import calendar
import csv
import json
import sys
from pathlib import Path

source = (
    Path(sys.argv[1])
    if len(sys.argv) > 1
    else Path(__file__).resolve().parent.parent / "data" / "final"
)


def rows(f):
    with (source / f).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


cities = rows("arab_world_cities.csv")
monthly = rows("monthly_climate.csv")
# The globe links each supported city ID to an administrative boundary.
web = Path(__file__).resolve().parent / "web"
boundaries = (web / "boundaries.js").read_text(encoding="utf-8")
regions = json.loads(
    boundaries.split("const regions=", 1)[1].split(";\nconst world=", 1)[0]
)
supported = {city: r["code"] for r in regions for city in r["cities"]}
actual = {c["geonameid"]: c["country_code"] for c in cities}
if actual != supported or len(cities) != len(supported):
    raise SystemExit("The city IDs or country codes do not match the atlas boundaries.")
if len(monthly) != len(cities) * 12:
    raise SystemExit("Expected exactly twelve monthly rows per city.")
expected = [(f"2025-{i:02}", calendar.monthrange(2025, i)[1]) for i in range(1, 13)]
data = []
for c in cities:
    months = sorted(
        [m for m in monthly if m["geonameid"] == c["geonameid"]],
        key=lambda m: m["month_local"],
    )
    if [(m["month_local"], int(m["days"])) for m in months] != expected:
        raise SystemExit(f"Missing or duplicate month for {c['wiki_city']} in 2025.")
    if any(x in c["wiki_city"] + c["wiki_country"] for x in '<>"'):
        raise SystemExit("Unsupported characters in a city or country name.")
    data.append(
        dict(
            id=c["geonameid"],
            name=c["wiki_city"],
            country=c["wiki_country"],
            code=c["country_code"],
            lat=float(c["latitude"]),
            lng=float(c["longitude"]),
            elev=int(float(c["elevation"])),
            pop=int(c["population"]),
            temp=float(c["annual_temp_mean"]),
            high=float(c["annual_temp_max"]),
            low=float(c["annual_temp_min"]),
            rain=float(c["annual_precip_total"]),
            zone=c["timezone"],
            match=c["match_type"],
            months=[
                dict(
                    temp=float(m["temp_mean_c"]),
                    high=float(m["temp_max_c"]),
                    low=float(m["temp_min_c"]),
                    rain=float(m["precip_total_mm"]),
                )
                for m in months
            ],
        )
    )
snapshot = (
    "const cities=" + json.dumps(data, allow_nan=False, separators=(",", ":")) + ";\n"
)
dest = web / "data.js"
temp = dest.with_suffix(".tmp")
temp.write_text(snapshot, encoding="utf-8")
temp.replace(dest)
print(f"Updated {dest} with {len(data)} cities and {len(monthly)} monthly records.")
