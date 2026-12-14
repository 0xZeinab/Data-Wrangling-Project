"""figures.py — the 6 required figures, drawn with pandas from tables the pipeline computed.

Each figure is saved in reports/figures and gets a finding, with numbers taken from
the data, in reports/visualization_notes.md.
"""

import logging

import matplotlib

matplotlib.use("Agg")  # save files only, never open a window
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from common import ARAB_ISO, CFG, FIGURES, FINAL, INTERIM, REPORTS, read_geonames, save_text  # noqa: E402

log = logging.getLogger("figures")


def save(ax, name: str) -> str:
    fig = ax.get_figure()
    fig.tight_layout()
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / name, dpi=150)
    plt.close(fig)
    log.info("Saved figure %s", name)
    return name


# ── Figures ───────────────────────────────────────────────────────────────────
def fig1_monthly_lines(wide: pd.DataFrame, cities: list[str]):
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
    return save(ax, "fig1_monthly_temperature_6_cities.png"), note


def fig2_population(cities: pd.DataFrame):
    top = (cities.dropna(subset=["population"])
                 .nlargest(20, "population")
                 .set_index("wiki_city")["population"] / 1e6).sort_values()
    ax = top.plot(kind="barh", figsize=(8, 7), color="#4C72B0")
    ax.set(title="Population of the 20 largest Arab cities",
           xlabel="Population (millions; Wikipedia figure, GeoNames if missing)", ylabel="City")
    ax.grid(axis="x", alpha=0.3)
    note = (f"{top.index[-1]} ({top.iloc[-1]:.1f} M) is {top.iloc[-1] / top.iloc[-2]:.1f} times the next city, "
            f"{top.index[-2]} ({top.iloc[-2]:.1f} M); the 20th city has {top.iloc[0]:.1f} M. "
            "Wikipedia mixes city-proper and metro definitions, so close ranks are not reliable.")
    return save(ax, "fig2_population_top20.png"), note


def fig3_elevation_scatter(df: pd.DataFrame):
    df = df.dropna(subset=["dem", "annual_temp_mean"]).copy()
    slope, intercept = np.polyfit(df["dem"], df["annual_temp_mean"], 1)
    df["residual"] = df["annual_temp_mean"] - (slope * df["dem"] + intercept)
    outlier = df.loc[df["residual"].abs().idxmax()]
    ax = df.plot(kind="scatter", x="dem", y="annual_temp_mean", figsize=(8, 5.5), s=30)
    xs = np.linspace(df["dem"].min(), df["dem"].max(), 50)
    ax.plot(xs, slope * xs + intercept, color="grey", linestyle="--", label="Linear fit")
    for _, r in df.nlargest(3, "dem").iterrows():
        ax.annotate(r["wiki_city"], (r["dem"], r["annual_temp_mean"]), xytext=(5, 3),
                    textcoords="offset points", fontsize=8)
    ax.annotate(f"{outlier['wiki_city']} (outlier)", (outlier["dem"], outlier["annual_temp_mean"]),
                xytext=(5, -12), textcoords="offset points", fontsize=8, color="crimson")
    ax.set(title="Elevation against yearly average temperature",
           xlabel="Elevation (m, GeoNames DEM)", ylabel="Yearly average temperature (°C)")
    ax.legend()
    ax.grid(alpha=0.3)
    side = "warmer" if outlier["residual"] > 0 else "cooler"
    note = (f"Temperature falls about {abs(slope) * 1000:.1f} °C per 1,000 m of elevation "
            f"across {len(df)} cities. The biggest outlier is {outlier['wiki_city']} "
            f"({outlier['dem']:.0f} m, {outlier['annual_temp_mean']:.1f} °C), "
            f"{abs(outlier['residual']):.1f} °C {side} than its elevation predicts.")
    return save(ax, "fig3_elevation_vs_temperature.png"), note


def fig4_missing(missing: pd.DataFrame):
    """Missing shares measured by clean.py. Dropped columns have no 'after' bar."""
    geo = missing[missing["source"] == "geonames"].copy()
    dropped = geo["missing_pct_after"].isna()
    geo["label"] = geo["column"].where(~dropped, geo["column"] + " (dropped)")
    share = (geo.set_index("label")[["missing_pct_before", "missing_pct_after"]]
                .set_axis(["Before cleaning", "After cleaning"], axis=1))
    share = share[(share.fillna(0) > 0).any(axis=1)].sort_values("Before cleaning")
    ax = share.plot(kind="barh", figsize=(8, 5))
    ax.set(title="Share of missing values per column, GeoNames Arab cities",
           xlabel="Missing values (% of rows)", ylabel="Column")
    ax.grid(axis="x", alpha=0.3)
    ax.legend(loc="lower right")
    elevation = share.loc["elevation"]
    names = " and ".join(f"`{c}`" for c in geo.loc[dropped, "column"])
    note = (f"`elevation` drops from {elevation['Before cleaning']:.1f}% to "
            f"{elevation['After cleaning']:.2f}% missing because cleaning fills it from `dem`; "
            f"{names} were dropped as almost empty and unused.")
    return save(ax, "fig4_missing_before_after.png"), note


def fig5_dem_box(raw: pd.DataFrame, clean: pd.DataFrame):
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
    return save(ax, "fig5_dem_before_after.png"), note


def fig6_merge(merges: pd.DataFrame):
    """Counts of the main merge, measured by integrate.py on both sides."""
    main_merge = merges.iloc[0]
    counts = pd.Series({"Matched (both sources)": main_merge["matched"],
                        "GeoNames only": main_merge["left_only"],
                        "Wikipedia only": main_merge["right_only"]}).astype(int).sort_values()
    ax = counts.plot(kind="bar", logy=True, figsize=(7, 5), color=["#C44E52", "#55A868", "#4C72B0"])
    ax.set_ylim(0.8, counts.max() * 2)  # a log axis cannot show 0, so 0 is written at the floor
    for i, v in enumerate(counts):
        ax.annotate(f"{v:,}", (i, max(v, 1)), ha="center", va="bottom")
    ax.set(title="Main merge: GeoNames Arab cities and Wikipedia largest cities",
           xlabel="Merge result", ylabel="Rows (log scale)")
    ax.tick_params(axis="x", rotation=0)
    ax.grid(axis="y", alpha=0.3)
    note = (f"{counts['Matched (both sources)']} cities are in both sources and "
            f"{counts['Wikipedia only']} Wikipedia cities were left without a match, while "
            f"{counts['GeoNames only']:,} smaller GeoNames places are not in the Wikipedia list.")
    return save(ax, "fig6_main_merge_match.png"), note


def main() -> None:
    cities = pd.read_csv(FINAL / "arab_world_cities.csv")
    by_month = pd.read_csv(FINAL / "city_month_temperature.csv")
    raw = read_geonames()
    raw = raw[raw["country_code"].isin(ARAB_ISO.values())]
    raw["dem"] = pd.to_numeric(raw["dem"])
    clean = pd.read_csv(INTERIM / "geonames_clean.csv")

    results = {
        "Average monthly temperature for 6 cities":
            fig1_monthly_lines(by_month, CFG["figures"]["line_cities"]),
        "Population of the 20 largest cities": fig2_population(cities),
        "Elevation against yearly average temperature": fig3_elevation_scatter(cities),
        "Share of missing values per column, before and after cleaning":
            fig4_missing(pd.read_csv(INTERIM / "missing_before_after.csv")),
        "Elevation (dem) before and after cleaning": fig5_dem_box(raw, clean),
        "Rows matched in the main merge and rows in only one source":
            fig6_merge(pd.read_csv(INTERIM / "merge_counts.csv")),
    }
    notes = ["# Visualization notes", "",
             "Generated by `src/figures.py`. Every number is computed from the pipeline outputs.",
             "Months are each city's local calendar months.", ""]
    for i, (title, (file, finding)) in enumerate(results.items(), start=1):
        notes += [f"## Figure {i}: {title}", "", f"![{title}](figures/{file})", "", finding, ""]
    save_text("\n".join(notes), REPORTS / "visualization_notes.md")
