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


# ── Shared style ──────────────────────────────────────────────────────────────
# Okabe-Ito colors, made for color-blind readers. Each city also gets its own marker.
BLUE, ORANGE, GREY = "#0072b2", "#d55e00", "#767676"
LINE_COLORS = [BLUE, ORANGE, "#009e73", "#e69f00", "#cc79a7", "#56b4e9"]
LINE_STYLES = ["o-", "s-", "^-", "D-", "v-", "P-"]
plt.rcParams.update({"axes.titleweight": "bold", "axes.titlepad": 12, "axes.axisbelow": True,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "grid.alpha": 0.3, "legend.frameon": False})


def finish(ax, name: str, title: str, xlabel: str, ylabel: str, grid: str = "both") -> str:
    """Title, axis labels, grid and file: the same steps for every figure."""
    ax.set(title=title, xlabel=xlabel, ylabel=ylabel)
    ax.grid(axis=grid)
    return save(ax.get_figure(), name)


def save(fig, name: str) -> str:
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
    year = table.index[0][:4]
    table.index = pd.to_datetime(table.index).strftime("%b")
    ax = table.plot(kind="line", style=LINE_STYLES, color=LINE_COLORS, figsize=(10, 5.5))
    ax.set_xticks(range(len(table)), table.index)
    ax.legend(title="City", loc="center left", bbox_to_anchor=(1, 0.5))
    peak, swing = table.max(), table.max() - table.min()
    hot = peak.idxmax()
    ax.annotate(f"{hot} {peak[hot]:.1f} °C", (table.index.get_loc(table[hot].idxmax()), peak[hot]),
                xytext=(0, 8), textcoords="offset points", ha="center")
    ax.margins(y=0.1)
    note = (f"{hot} has the hottest month of the six ({peak[hot]:.1f} °C in {table[hot].idxmax()}), "
            f"and {table.mean().idxmax()} has the highest average over the year. "
            f"The gap between warmest and coldest month is widest in {swing.idxmax()} "
            f"({swing.max():.1f} °C) and narrowest in {swing.idxmin()} ({swing.min():.1f} °C).")
    return finish(ax, "fig1_monthly_temperature_6_cities.png",
                  f"Average monthly temperature in 6 Arab cities, {year}",
                  "Month (local calendar month of each city)", "Average temperature (°C)"), note


def fig2_population(cities: pd.DataFrame):
    top = (cities.dropna(subset=["population"])
                 .nlargest(20, "population")
                 .set_index("wiki_city")["population"] / 1e6).sort_values()
    ax = top.plot(kind="barh", width=0.7, figsize=(9, 7), color=BLUE)
    ax.bar_label(ax.containers[0], fmt="%.2f", padding=4)
    note = (f"{top.index[-1]} ({top.iloc[-1]:.1f} M) is {top.iloc[-1] / top.iloc[-2]:.1f} times the next city, "
            f"{top.index[-2]} ({top.iloc[-2]:.1f} M); the 20th city has {top.iloc[0]:.1f} M. "
            "Wikipedia mixes city-proper and metro definitions, so close ranks are not reliable.")
    return finish(ax, "fig2_population_top20.png", "Population of the 20 largest Arab cities",
                  "Population (millions; Wikipedia figure, GeoNames if missing)", "City", grid="x"), note


def fig3_elevation_scatter(df: pd.DataFrame):
    df = df.dropna(subset=["dem", "annual_temp_mean"]).copy()
    slope, intercept = np.polyfit(df["dem"], df["annual_temp_mean"], 1)
    r_squared = df["dem"].corr(df["annual_temp_mean"]) ** 2
    df["residual"] = df["annual_temp_mean"] - (slope * df["dem"] + intercept)
    outlier = df.loc[df["residual"].abs().idxmax()]
    ax = df.plot(kind="scatter", x="dem", y="annual_temp_mean", figsize=(9, 5.5), s=40,
                 color=BLUE, alpha=0.7)
    ends = np.array([df["dem"].min(), df["dem"].max()])
    ax.plot(ends, slope * ends + intercept, color=GREY, linestyle="--",
            label=f"Linear fit (R² = {r_squared:.2f})")
    ax.scatter(outlier["dem"], outlier["annual_temp_mean"], s=70, color=ORANGE,
               label="Largest distance from the line")
    for _, city in pd.concat([df.nlargest(3, "dem"), outlier.to_frame().T]).iterrows():
        above = city["residual"] > 0   # keep the name on the side away from the line
        ax.annotate(city["wiki_city"], (city["dem"], city["annual_temp_mean"]), ha="center",
                    xytext=(0, 9 if above else -17), textcoords="offset points")
    ax.margins(y=0.1)
    ax.legend()
    side = "warmer" if outlier["residual"] > 0 else "cooler"
    note = (f"The fitted line falls {abs(slope) * 1000:.1f} °C per 1,000 m across {len(df)} cities, but elevation "
            f"explains only {r_squared:.0%} of the differences in temperature (R² = {r_squared:.2f}). "
            f"The biggest outlier is {outlier['wiki_city']} "
            f"({outlier['dem']:.0f} m, {outlier['annual_temp_mean']:.1f} °C), "
            f"{abs(outlier['residual']):.1f} °C {side} than the line predicts.")
    return finish(ax, "fig3_elevation_vs_temperature.png",
                  f"Elevation against yearly average temperature, {len(df)} Arab cities",
                  "Elevation (m, GeoNames DEM)", "Yearly average temperature (°C)"), note


def fig4_missing(missing: pd.DataFrame):
    """Missing shares measured by clean.py. Dropped columns have no 'after' bar."""
    geo = missing[missing["source"] == "geonames"].copy()
    dropped = geo["missing_pct_after"].isna()
    geo["label"] = geo["column"].where(~dropped, geo["column"] + " (dropped)")
    share = (geo.set_index("label")[["missing_pct_before", "missing_pct_after"]]
                .set_axis(["Before cleaning", "After cleaning"], axis=1))
    share = share[(share.fillna(0) > 0).any(axis=1)].sort_values("Before cleaning", ascending=False)
    ax = share.plot(kind="barh", width=0.75, figsize=(9, 6), color=[ORANGE, BLUE])
    ax.invert_yaxis()  # largest share at the top, "before" above "after"
    for bars, stage in zip(ax.containers, share):
        ax.bar_label(bars, ["" if pd.isna(v) else f"{v:.2f}%" for v in share[stage]],
                     padding=4, fontsize=9)
    ax.set_xlim(0, 112)
    ax.set_xticks(range(0, 101, 20))
    ax.legend(loc="lower right")
    elevation = share.loc["elevation"]
    names = " and ".join(f"`{c}`" for c in geo.loc[dropped, "column"])
    note = (f"`elevation` drops from {elevation['Before cleaning']:.1f}% to "
            f"{elevation['After cleaning']:.2f}% missing because cleaning fills it from `dem`; "
            f"{names} were dropped as almost empty and unused.")
    return finish(ax, "fig4_missing_before_after.png",
                  "Missing values before and after cleaning, GeoNames Arab cities",
                  "Missing values (% of rows)", "Column", grid="x"), note


def fig5_dem_box(raw: pd.DataFrame, clean: pd.DataFrame):
    """DEM elevation is the main numeric column: it fills the 98%-empty
    `elevation` column, and its raw values contain the -9999 "no data" code."""
    both = pd.DataFrame({"Before cleaning": raw["dem"].reset_index(drop=True),
                         "After cleaning": clean["dem"].reset_index(drop=True)})
    # One panel and one scale per stage: on a shared scale -9999 would flatten both boxes.
    axes = both.plot(kind="box", subplots=True, sharey=False, figsize=(10, 5.5), widths=0.4,
                     color={"boxes": BLUE, "whiskers": BLUE, "caps": BLUE, "medians": ORANGE},
                     flierprops={"markersize": 4, "alpha": 0.4})
    for ax, stage in zip(axes, both):
        ax.set(xlabel=f"{both[stage].count():,} values", ylabel="Elevation (m above sea level)")
        ax.grid(axis="y")
    sentinel = int((raw["dem"] == -9999).sum())
    axes.iloc[0].annotate(f"{sentinel} cities with -9999 (no data)", (1, raw["dem"].min()),
                          xytext=(0, 10), textcoords="offset points", ha="center")
    fig = axes.iloc[0].get_figure()
    fig.suptitle("DEM elevation before and after cleaning, GeoNames Arab cities (separate scales)",
                 fontweight="bold")
    note = (f"Before cleaning, {sentinel} cities carry the -9999 'no data' code, which stretches "
            f"the scale down to {raw['dem'].min():,.0f} m. After it is set to missing "
            f"({len(raw):,} raw rows, {len(clean):,} kept), elevations run from "
            f"{clean['dem'].min():,.0f} m to {clean['dem'].max():,.0f} m "
            f"(median {clean['dem'].median():,.0f} m).")
    return save(fig, "fig5_dem_before_after.png"), note


def fig6_merge(merges: pd.DataFrame):
    """Counts of the main merge, measured by integrate.py on both sides."""
    main_merge = merges.set_index("merge").loc["GeoNames + Wikipedia"]
    counts = pd.Series({"Matched (both sources)": main_merge["matched"],
                        "GeoNames only": main_merge["left_only"],
                        "Wikipedia only": main_merge["right_only"]}).astype(int)
    counts = counts.sort_values(ascending=False)
    ax = counts.plot(kind="bar", rot=0, width=0.6, figsize=(8, 5), color=BLUE)
    ax.bar_label(ax.containers[0], fmt="{:,.0f}", padding=4)
    ax.margins(y=0.1)
    note = (f"{counts['Matched (both sources)']} cities are in both sources and "
            f"{counts['Wikipedia only']} Wikipedia cities were left without a match, while "
            f"{counts['GeoNames only']:,} GeoNames places are not listed as separate cities on the Wikipedia page.")
    return finish(ax, "fig6_main_merge_match.png",
                  "Main merge: GeoNames Arab cities and Wikipedia largest cities",
                  "Merge result", "Rows", grid="y"), note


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
