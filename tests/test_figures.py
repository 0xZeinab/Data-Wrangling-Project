"""The six figures and their findings (Ali). Run the pipeline once before these."""
import pandas as pd

import figures


def test_six_figures_and_findings_are_written(monkeypatch, tmp_path):
    monkeypatch.setattr(figures, "FIGURES", tmp_path / "figures")
    monkeypatch.setattr(figures, "REPORTS", tmp_path)
    figures.main()
    images = sorted((tmp_path / "figures").glob("*.png"))
    notes = (tmp_path / "visualization_notes.md").read_text(encoding="utf-8")
    assert [image.name[:4] for image in images] == [f"fig{n}" for n in range(1, 7)]
    assert all(image.stat().st_size > 0 and f"(figures/{image.name})" in notes for image in images)


def test_scatter_finding_names_the_outlier(monkeypatch, tmp_path):
    monkeypatch.setattr(figures, "FIGURES", tmp_path)
    cities = pd.DataFrame({"wiki_city": list("ABCDE"), "dem": [0, 500, 1000, 1500, 2000],
                           "annual_temp_mean": [30, 28, 36, 24, 22]})
    _, finding = figures.fig3_elevation_scatter(cities)
    assert "outlier is C" in finding and "warmer" in finding
