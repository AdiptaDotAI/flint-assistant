"""The product profile: complete, consistent and the only place that knows about the product."""

import re
import sqlite3

import pytest

from flint.metrics import DB_PATH, PROFILE, ROOT, SEGMENTS, dimension_values
from flint.profile import load

MUSIC = ROOT / "products" / "music.toml"


def test_every_field_in_the_database_is_defined():
    with sqlite3.connect(DB_PATH) as db:
        for table, described in PROFILE.data.items():
            assert {row[1] for row in db.execute(f"PRAGMA table_info({table})")} == set(described["fields"])


def test_other_names_belong_to_real_values():
    for key, segment in SEGMENTS.items():
        assert set(segment.aliases or {}) <= set(dimension_values(key))


@pytest.mark.parametrize("old, new, complaint", [
    ('of = "people who started payment"', "", None),
    ('tiles = ["active"', 'tiles = ["visits"', "no metric called visits"),
    ('unit = "money"', 'unit = "pounds"', "unit must be one of"),
    ('segment = "plan"', 'segment = "tier"', "no segment called tier"),
    ('plural = "devices"', 'plurl = "devices"', "plurl"),
])
def test_a_wrong_definition_is_refused(tmp_path, old, new, complaint):
    text = MUSIC.read_text()
    assert old in text
    path = tmp_path / "wrong.toml"
    path.write_text(text.replace(old, new, 1))
    if complaint is None:
        assert load(path).metrics["completion"].of == "listeners"  # Falls back to everyone.
        return
    with pytest.raises(ValueError, match=complaint):
        load(path)


def test_nothing_about_the_product_is_written_into_the_code():
    for name in ("app.py", *(f"flint/{n}.py" for n in ("agent", "brief", "charts", "profile", "scope", "tools"))):
        found = re.findall(r"(?i)\b(?:listeners?|listening|music|premium|songs?|playlists?)\b", (ROOT / name).read_text())
        assert not found, f"{name} mentions {set(found)}"
