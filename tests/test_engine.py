import sqlite3
from datetime import datetime, timezone

import pytest

from my_scent import engine
from my_scent.demo.create_db import create


@pytest.fixture()
def db(tmp_path, monkeypatch):
    path = tmp_path / "perfumes.db"
    create(path)
    monkeypatch.setattr(engine, "DB_PATH", path)
    return path


def names(**context):
    return [r["name"] for r in engine.recommander(**context)]


def test_fresh_perfume_wins_on_a_hot_school_day(db):
    assert names(temperature=30, weather="soleil", occasion="cours")[0] == "Agrume"


def test_warm_perfume_wins_on_a_cold_date(db):
    assert names(temperature=3, weather="froid", occasion="date")[0] == "Vanille noire"


def test_recently_worn_perfume_loses_points(db):
    context = dict(temperature=30, weather="soleil", occasion="cours")
    before = engine.recommander(**context)[0]
    with sqlite3.connect(db) as con:
        con.execute(
            "INSERT INTO wear_history (perfume_id, worn_at) VALUES (?, ?)",
            (before["id"], datetime.now(timezone.utc).isoformat()),
        )
    after = next(r for r in engine.recommander(**context) if r["id"] == before["id"])
    assert after["score"] == pytest.approx(before["score"] - 1.2, abs=0.011)


def test_top_n_limits_results(db):
    assert len(names(temperature=15, weather="sec", occasion="daily", top_n=2)) == 2
