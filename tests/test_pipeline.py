"""Validation, publishing and the pipeline order (Zeinab). Run the pipeline once before these."""
import pandas as pd
import pytest

import pipeline
import publish
import validate
from common import FINAL, INTERIM


@pytest.fixture
def tables():
    return {key: pd.read_csv(INTERIM / f"{name}.csv") for key, name in validate.TABLES.items()}


def failed(tables):
    checks = validate.run_checks(tables)
    return set(checks.loc[~checks["passed"], "check"])


def test_stages_follow_the_course_order():
    assert list(pipeline.STAGES) == ["discovery", "cleaning", "transformation", "integration",
                                     "validation", "publishing"]


def test_current_data_passes(tables):
    assert failed(tables) == set()


@pytest.mark.parametrize("column, value, check", [
    ("latitude", 51.5, "Latitude inside the Arab world"),
    ("arabic_name", "Cairo", "Arabic name is in Arabic letters"),
    ("population", 0, "Population above zero where present"),
    ("annual_temp_max", 999, "Temperatures in the realistic range"),
    ("timezone", "Nowhere", "Time zone is a valid IANA name"),
    ("match_score", 10, "Match score at or above the threshold"),
    ("weather_records", 364, "Every day of the period has weather"),
])
def test_bad_value_fails_its_check(tables, column, value, check):
    tables["cities"].loc[0, column] = value
    assert check in failed(tables)


def test_duplicate_city_fails(tables):
    tables["cities"].loc[1, "geonameid"] = tables["cities"].loc[0, "geonameid"]
    assert "One row per city (unique geonameid)" in failed(tables)


def test_download_stops_without_contact_email(monkeypatch):
    monkeypatch.setattr("sys.argv", ["pipeline", "--sample", "1", "--contact-email", ""])
    monkeypatch.setattr(pipeline, "download_sample", lambda *a: pytest.fail("must not download"))
    assert pipeline.main() == 1


def test_nothing_is_published_when_validation_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(publish, "FINAL", tmp_path)
    monkeypatch.setattr(publish.validate, "main", lambda: False)
    with pytest.raises(RuntimeError):
        publish.main()
    assert list(tmp_path.iterdir()) == []


def test_published_tables_and_dictionary_agree():
    cities = pd.read_csv(FINAL / "arab_world_cities.csv")
    assert cities.shape == (46, 27)
    assert cities["geonameid"].is_unique
    assert len(pd.read_csv(FINAL / "monthly_climate.csv")) == 46 * 12
    dictionary = pd.read_csv(FINAL / "data_dictionary.csv")
    for file in publish.TABLES:
        listed = dictionary.loc[dictionary["table"] == file, "column_name"].tolist()
        assert listed == pd.read_csv(FINAL / file, nrows=0).columns.tolist()
