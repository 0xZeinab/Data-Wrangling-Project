"""
figures.py — Role 5: the 6 required figures
Project 13: Arab World Cities Dataset

Every figure is drawn with pandas plotting (DataFrame.plot / Series.plot) from
tables the pipeline computed, saved into reports/figures/, and gets a 1-2
sentence finding (with numbers from the data) in reports/visualization_notes.md.

  1. fig1_monthly_temperature_6_cities.png   line   (config: figures.line_cities)
  2. fig2_population_top20.png               horizontal bars
  3. fig3_elevation_vs_temperature.png       scatter, outlier labelled
  4. fig4_missing_before_after.png           horizontal bars
  5. fig5_dem_before_after.png               box plot
  6. fig6_main_merge_match.png               bars

Figures 4-6 use the cleaning stage outputs (Role 4, src/clean.py; config: inputs.*):
  4. the per-column missing shares clean.py measured (missingness_before_after.csv)
  5. raw GeoNames DEM (Arab subset of the zip) against geonames_clean.csv
  6. cleaned GeoNames cities against the accepted Wikipedia matches

Usage:
    python src/figures.py   (run after src/clean.py, src/integrate.py, src/transform.py)
"""

import zipfile

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # save files only, never open a window
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dates import ROOT, get_logger, load_config, path  # noqa: E402

log = get_logger("figures")

GEONAMES_COLS = [
    "geonameid", "name", "asciiname", "alternatenames", "latitude", "longitude",
    "feature_class", "feature_code", "country_code", "cc2", "admin1_code",
    "admin2_code", "admin3_code", "admin4_code", "population", "elevation",
    "dem", "timezone", "modification_date",
]
NUMERIC = ["latitude", "longitude", "population", "elevation", "dem"]


def save(ax, name: str, fig_dir) -> str:
    fig = ax.get_figure()
    fig.tight_layout()
    out = fig_dir / name
    fig.savefig(out, dpi=150)
    plt.close(fig)
    log.info("Saved figure %s", out.relative_to(ROOT))
    return name


# ── Inputs ────────────────────────────────────────────────────────────────────
def load_geonames_arab(cfg) -> pd.DataFrame:
    with zipfile.ZipFile(path(cfg, "sources", "geonames_zip")) as zf:
        with zf.open("cities15000.txt") as fh:
            df = pd.read_csv(fh, sep="\t", header=None, names=GEONAMES_COLS,
                             dtype=str, keep_default_na=False, na_values=[""])
    df = df[df["country_code"].isin(set(cfg["arab_iso_codes"].values()))].copy()
    for col in NUMERIC:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def read_stage_output(cfg, key: str, **kwargs) -> pd.DataFrame:
    """Read a cleaning-stage file named in config inputs; fail clearly if clean.py has not run."""
    file = path(cfg, "inputs", key)
    if not file.exists():
        raise FileNotFoundError(f"{file.relative_to(ROOT)} is missing: run python src/clean.py first")
    log.info("Reading %s", file.relative_to(ROOT))
    return pd.read_csv(file, **kwargs)


# ── Figures ───────────────────────────────────────────────────────────────────
def fig1_monthly_lines(wide: pd.DataFrame, cities: list[str], fig_dir):
    months = [c for c in wide.columns if c[:2] == "20"]
    table = wide.set_index("city").loc[cities, months].T
    table.index = pd.to_datetime(table.index).strftime("%b")
    ax = table.plot(kind="line", marker="o", figsize=(9, 5))
    ax.set_xticks(range(len(table.index)), table.index)
    ax.set(title="Average monthly temperature, 6 Arab cities (local months)",
           xlabel="Month", ylabel="Average daily mean temperature (°C)")
    ax.legend(title="City")
    ax.grid(alpha=0.3)
    hot = table.max().idxmax()
    swing = (table.max() - table.min())
    note = (f"{hot} is the hottest of the six, peaking at {table[hot].max():.1f} °C in "
            f"{table[hot].idxmax()}. {swing.idxmax()} has the widest seasonal swing "
            f"({swing.max():.1f} °C between its warmest and coldest month), "
            f"{swing.idxmin()} the narrowest ({swing.min():.1f} °C).")
    return save(ax, "fig1_monthly_temperature_6_cities.png", fig_dir), note


def fig2_population(cities: pd.DataFrame, fig_dir):
    top = (cities.dropna(subset=["population"])
                 .nlargest(20, "population")
                 .set_index("wiki_city")["population"] / 1e6).sort_values()
    ax = top.plot(kind="barh", figsize=(8, 7), color="#4C72B0")
    ax.set(title="Population of the 20 largest Arab cities",
           xlabel="Population (millions; Wikipedia figure, GeoNames if missing)", ylabel="City")
    ax.grid(axis="x", alpha=0.3)
    note = (f"{top.index[-1]} ({top.iloc[-1]:.1f} M) is almost three times the next city, "
            f"{top.index[-2]} ({top.iloc[-2]:.1f} M); the 20th city has {top.iloc[0]:.1f} M. "
            "Wikipedia mixes city-proper and metro definitions, so close ranks are not reliable.")
    return save(ax, "fig2_population_top20.png", fig_dir), note


def fig3_elevation_scatter(df: pd.DataFrame, fig_dir):
    df = df.dropna(subset=["dem", "year_temp_mean_c"]).copy()
    slope, intercept = np.polyfit(df["dem"], df["year_temp_mean_c"], 1)
    df["residual"] = df["year_temp_mean_c"] - (slope * df["dem"] + intercept)
    outlier = df.loc[df["residual"].abs().idxmax()]
    ax = df.plot(kind="scatter", x="dem", y="year_temp_mean_c", figsize=(8, 5.5), s=30)
    xs = np.linspace(df["dem"].min(), df["dem"].max(), 50)
    ax.plot(xs, slope * xs + intercept, color="grey", linestyle="--", label="Linear fit")
    for _, r in df.nlargest(3, "dem").iterrows():
        ax.annotate(r["city"], (r["dem"], r["year_temp_mean_c"]), xytext=(5, 3),
                    textcoords="offset points", fontsize=8)
    ax.annotate(f"{outlier['city']} (outlier)", (outlier["dem"], outlier["year_temp_mean_c"]),
                xytext=(5, -12), textcoords="offset points", fontsize=8, color="crimson")
    ax.set(title="Elevation against yearly average temperature",
           xlabel="Elevation (m, GeoNames DEM)", ylabel="Yearly average temperature (°C)")
    ax.legend()
    ax.grid(alpha=0.3)
    side = "warmer" if outlier["residual"] > 0 else "cooler"
    note = (f"Temperature falls about {abs(slope) * 1000:.1f} °C per 1,000 m of elevation "
            f"across {len(df)} cities. The biggest outlier is {outlier['city']} "
            f"({outlier['dem']:.0f} m, {outlier['year_temp_mean_c']:.1f} °C), "
            f"{abs(outlier['residual']):.1f} °C {side} than its elevation predicts.")
    return save(ax, "fig3_elevation_vs_temperature.png", fig_dir), note


def fig4_missing(miss: pd.DataFrame, fig_dir):
    """Missing shares as measured by clean.py, so the figure and the cleaning
    report show the same numbers. Dropped columns have no 'after' bar."""
    geo = miss[miss["source"] == "geonames"].copy()
    dropped = geo["note"].fillna("").str.contains("dropped")
    geo["label"] = geo["column"].where(~dropped, geo["column"] + " (dropped)")
    share = (geo.set_index("label")[["missing_pct_before", "missing_pct_after"]]
                .rename(columns={"missing_pct_before": "Before cleaning",
                                 "missing_pct_after": "After cleaning"}))
    share = share[(share.fillna(0) > 0).any(axis=1)]
    share = share.sort_values(["After cleaning", "Before cleaning"], na_position="first")
    ax = share.plot(kind="barh", figsize=(8, 5))
    ax.set(title="Share of missing values per column, GeoNames Arab cities",
           xlabel="Missing values (% of rows)", ylabel="Column")
    ax.grid(axis="x", alpha=0.3)
    elev = share.loc["elevation"]
    gone = list(geo.loc[dropped, "column"])
    note = (f"`elevation` drops from {elev['Before cleaning']:.1f}% to "
            f"{elev['After cleaning']:.2f}% missing because cleaning fills it from the DEM "
            f"column; {', '.join(f'`{c}`' for c in gone) or 'no column'} "
            f"{'was' if len(gone) == 1 else 'were'} dropped as almost empty and unused.")
    return save(ax, "fig4_missing_before_after.png", fig_dir), note


def fig5_dem_box(raw: pd.DataFrame, clean: pd.DataFrame, fig_dir):
    """DEM elevation is the main numeric column: it fills the 98%-empty
    `elevation` column, and its raw values contain the -9999 "no data" code."""
    both = pd.DataFrame({"Before cleaning": raw["dem"].reset_index(drop=True),
                         "After cleaning": clean["dem"].reset_index(drop=True)})
    ax = both.plot(kind="box", figsize=(7, 5.5))
    ax.set(title="DEM elevation before and after cleaning, GeoNames Arab cities",
           xlabel="Stage", ylabel="Elevation (m above sea level)")
    ax.grid(axis="y", alpha=0.3)
    sentinel = int((raw["dem"] == -9999).sum())
    note = (f"Before cleaning, {sentinel} cities carry the -9999 'no data' code, which stretches "
            f"the scale down to {raw['dem'].min():,.0f} m. After it is set to missing "
            f"({len(raw):,} raw rows, {len(clean):,} kept), elevations run from "
            f"{clean['dem'].min():,.0f} m to {clean['dem'].max():,.0f} m "
            f"(median {clean['dem'].median():,.0f} m).")
    return save(ax, "fig5_dem_before_after.png", fig_dir), note


def fig6_merge(geo: pd.DataFrame, matches: pd.DataFrame, fig_dir):
    """Cleaned GeoNames cities vs the Wikipedia cities clean.py matched."""
    ok = matches["geonameid"].notna()
    matched_ids = set(matches.loc[ok, "geonameid"].astype(str))
    counts = pd.Series({
        "Matched (both sources)": len(matched_ids),
        "GeoNames only": int((~geo["geonameid"].astype(str).isin(matched_ids)).sum()),
        "Wikipedia only": int((~ok).sum()),
    }).sort_values()
    ax = counts.plot(kind="bar", logy=True, figsize=(7, 5), color=["#C44E52", "#55A868", "#4C72B0"])
    ax.set_ylim(bottom=0.8)  # a log axis cannot show 0, so 0 is written at the floor
    for i, v in enumerate(counts):
        ax.annotate(f"{v:,}", (i, max(v, 1)), ha="center", va="bottom")
    ax.set(title="Main merge: GeoNames Arab cities and Wikipedia largest cities",
           xlabel="Merge result", ylabel="Rows (log scale)")
    ax.tick_params(axis="x", rotation=0)
    ax.grid(axis="y", alpha=0.3)
    note = (f"All {counts['Matched (both sources)']} Wikipedia cities found a GeoNames match "
            f"({counts['Wikipedia only']} left over), while {counts['GeoNames only']:,} smaller "
            "GeoNames places have no Wikipedia row; the y-axis is logarithmic.")
    return save(ax, "fig6_main_merge_match.png", fig_dir), note


def main() -> None:
    cfg = load_config()
    log.info("=" * 60)
    log.info("figures.py — START")
    fig_dir = path(cfg, "paths", "figures")
    fig_dir.mkdir(parents=True, exist_ok=True)

    wide = pd.read_csv(path(cfg, "outputs", "city_month_temperature"), dtype={"geonameid": str})
    yearly = pd.read_csv(path(cfg, "outputs", "city_climate_year"), dtype={"geonameid": str})
    cities = pd.read_csv(path(cfg, "outputs", "integrated_cities"), dtype={"geonameid": str})
    geo = load_geonames_arab(cfg)
    clean = read_stage_output(cfg, "cleaned_geonames", dtype={"geonameid": str})
    matches = read_stage_output(cfg, "city_matches", dtype={"geonameid": str})
    miss = read_stage_output(cfg, "missingness")

    line_cities = [c for c in cfg["figures"]["line_cities"] if c in set(wide["city"])]
    if len(line_cities) < len(cfg["figures"]["line_cities"]):
        log.warning("Line chart: no weather for %s",
                    sorted(set(cfg["figures"]["line_cities"]) - set(line_cities)))
    scatter = yearly.merge(cities[["geonameid", "dem"]], on="geonameid", how="inner")

    results = [
        ("Average monthly temperature for 6 cities", fig1_monthly_lines(wide, line_cities, fig_dir)),
        ("Population of the 20 largest cities", fig2_population(cities, fig_dir)),
        ("Elevation against yearly average temperature", fig3_elevation_scatter(scatter, fig_dir)),
        ("Share of missing values per column, before and after cleaning",
         fig4_missing(miss, fig_dir)),
        ("Main numeric column (DEM elevation) before and after cleaning",
         fig5_dem_box(geo, clean, fig_dir)),
        ("Rows matched in the main merge vs found in only one source",
         fig6_merge(clean, matches, fig_dir)),
    ]

    lines = ["# Visualization notes", "",
             "Generated by `src/figures.py`; every number below is computed from the pipeline outputs.",
             "Times and months are each city's local time unless labelled otherwise.", ""]
    for i, (title, (file, note)) in enumerate(results, start=1):
        lines += [f"## Figure {i}: {title}", "", f"![{title}](figures/{file})", "", note, ""]
    path(cfg, "outputs", "visualization_notes").write_text("\n".join(lines), encoding="utf-8")
    log.info("Saved reports/visualization_notes.md")
    log.info("figures.py — END")


if __name__ == "__main__":
    main()
