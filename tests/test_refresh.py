"""The monthly refresh must add a month without touching earlier ones."""

import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import refresh_data  # noqa: E402

from flint import metrics  # noqa: E402
from flint.brief import write_brief  # noqa: E402


@pytest.fixture
def copy(tmp_path):
    return Path(shutil.copy(metrics.DB_PATH, tmp_path / "flint.db"))


def rows(path, until):
    db = sqlite3.connect(path)
    try:
        return [db.execute(f"SELECT * FROM {t} WHERE {c} <= ? ORDER BY 1, 2", (until,)).fetchall() for t, c in (("activity", "date"), ("users", "signup_date"), ("plan_changes", "date"))]
    finally:
        db.close()


def test_a_year_can_be_added_without_changing_the_past(copy):
    last = metrics.latest_month()
    until = int(last.replace("-", "")) * 100 + 31
    before = rows(copy, until)
    added = refresh_data.refresh(copy, f"{int(last[:4]) + 1}{last[4:]}")
    assert len(added) == 12
    assert rows(copy, until) == before
    db = sqlite3.connect(copy)
    assert {m for (m,) in db.execute("SELECT month FROM briefs")} >= set(added)
    db.close()
    assert refresh_data.refresh(copy, added[-1]) == []


def test_a_bad_month_is_not_saved(copy, monkeypatch):
    before = copy.read_bytes()
    monkeypatch.setattr(refresh_data, "add_month", lambda db, month: None)
    with pytest.raises(SystemExit, match="was not saved"):
        refresh_data.refresh(copy, f"{int(metrics.latest_month()[:4]) + 1}-12")
    assert copy.read_bytes() == before
    assert [p.name for p in copy.parent.iterdir()] == ["flint.db"]


def test_brief_uses_the_model_only_when_its_figures_are_right(llm):
    good = '{"headline": "Fewer upgrades on Android", "detail": "The rate fell to 4.1%."}'
    llm.replies += [good.replace("4.1%", "9.7%"), good]
    brief = write_brief("2026-11", llm.config)
    assert (brief["headline"], brief["written_by"]) == ("Fewer upgrades on Android", "second")
    llm.replies += [503, 503, "not json", 503, 503, "{}"]
    brief = write_brief("2026-11", llm.config)
    assert brief["written_by"] == "template" and "Android" in brief["headline"]
