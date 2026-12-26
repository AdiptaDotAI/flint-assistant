"""Add every finished month that is missing from data/flint.db, and write its headline.

    python scripts/refresh_data.py             add missing months, up to the last finished one
    python scripts/refresh_data.py --rebuild   start again from the beginning
    python scripts/refresh_data.py --until 2027-03

New months are built and checked in a copy. The real file is only replaced if every check passes.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sqlite3
import sys
import tomllib
from contextlib import closing
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from flint import metrics  # noqa: E402
from flint.agent import resolve_llm_config  # noqa: E402
from flint.brief import write_brief  # noqa: E402
from flint.simulate import FIRST_MONTH, SCHEMA, WARM_UP, add_month  # noqa: E402


def kept_months(db: sqlite3.Connection) -> list[str]:
    return [f"{m // 100}-{m % 100:02d}" for (m,) in db.execute("SELECT DISTINCT date / 100 FROM activity ORDER BY 1")]


def fingerprint(db: sqlite3.Connection, until: str) -> str:
    """Identifies everything recorded up to a month, to prove that adding a month left it alone."""
    last = int(until.replace("-", "")) * 100 + 31
    digest = hashlib.sha256()
    for table, column in (("users", "signup_date"), ("activity", "date"), ("plan_changes", "date")):
        for row in db.execute(f"SELECT * FROM {table} WHERE {column} <= ? ORDER BY 1, 2, 3", (last,)):
            digest.update(repr(row).encode())
    return digest.hexdigest()


def check_month(db: sqlite3.Connection, month: str, before: str | None) -> None:
    """Stop if a new month looks wrong."""
    def counts(m: str) -> dict[str, int]:
        low, high = int(m.replace("-", "")) * 100, int(m.replace("-", "")) * 100 + 31
        queries = {
            "active listeners": "SELECT COUNT(DISTINCT user_id) FROM activity WHERE date BETWEEN ? AND ?",
            "days with activity": "SELECT COUNT(DISTINCT date) FROM activity WHERE date BETWEEN ? AND ?",
            "sign-ups": "SELECT COUNT(*) FROM users WHERE signup_date BETWEEN ? AND ?",
            "upgrades": "SELECT COUNT(*) FROM plan_changes WHERE change = 'Upgraded' AND date BETWEEN ? AND ?",
            "cancellations": "SELECT COUNT(*) FROM plan_changes WHERE change = 'Cancelled' AND date BETWEEN ? AND ?",
        }
        return {name: db.execute(q, (low, high)).fetchone()[0] for name, q in queries.items()}

    now = counts(month)
    problems = []
    if now["days with activity"] != pd.Period(month).days_in_month:
        problems.append(f"only {now['days with activity']} days have activity")
    if before:
        old = counts(before)
        problems += [f"{name} went from {old[name]} to {n}" for name, n in now.items() if not old[name] / 3 <= n <= old[name] * 3]
    strays = db.execute("SELECT COUNT(*) FROM activity LEFT JOIN users USING (user_id) WHERE signup_date IS NULL OR signup_date > date").fetchone()[0]
    if strays:
        problems.append(f"{strays} rows belong to nobody or come before sign-up")
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        problems.append("the database file is damaged")
    if problems:
        raise SystemExit(f"{month} was not saved: " + "; ".join(problems))


def llm_config():
    secrets = ROOT / ".streamlit" / "secrets.toml"
    return resolve_llm_config(tomllib.loads(secrets.read_text()) if secrets.exists() else None)


def refresh(path: Path, until: str, *, rebuild: bool = False, config=None) -> list[str]:
    """Returns the months added."""
    path.parent.mkdir(exist_ok=True)
    draft = path.with_suffix(".draft.db")
    draft.unlink(missing_ok=True)
    fresh = rebuild or not path.exists()
    if not fresh:
        shutil.copy(path, draft)
    try:
        with closing(sqlite3.connect(draft)) as db:
            if fresh:
                db.executescript(SCHEMA)
                have: list[str] = []
                todo = pd.period_range(WARM_UP, until, freq="M")
            else:
                have = kept_months(db)
                todo = pd.period_range(pd.Period(have[-1]) + 1, until, freq="M")
            if not len(todo):
                return []
            before = fingerprint(db, have[-1]) if have else None
            added = []
            for month in map(str, todo):
                add_month(db, month)
                if month >= FIRST_MONTH:
                    check_month(db, month, (have + added)[-1] if have + added else None)
                    added.append(month)
            if have and fingerprint(db, have[-1]) != before:
                raise SystemExit("Nothing was saved: earlier months would have changed")
            db.commit()
            db.execute("VACUUM")
            real, metrics.DB_PATH = metrics.DB_PATH, draft
            try:
                # Only the newest month is worth a model call. The rest use the plain wording.
                briefs = [write_brief(m, config if m == added[-1] else None) for m in added if metrics.previous_month(m)]
            finally:
                metrics.DB_PATH = real
            db.executemany("INSERT OR REPLACE INTO briefs VALUES (:month, :metric, :headline, :detail, :written_by)", briefs)
            db.commit()
        os.replace(draft, path)
        return added
    finally:
        draft.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rebuild", action="store_true", help="start again from the beginning")
    parser.add_argument("--until", help="last month to add, YYYY-MM")
    options = parser.parse_args()
    finished = str(pd.Period(date.today(), "M") - 1)
    if options.until and options.until > finished:
        parser.error(f"{options.until} hasn't finished yet. The last finished month is {finished}")
    done = refresh(metrics.DB_PATH, options.until or finished, rebuild=options.rebuild, config=llm_config())
    print(f"Added {', '.join(done)}" if done else "Already up to date")
