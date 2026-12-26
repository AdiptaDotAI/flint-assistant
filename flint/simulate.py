"""Simulates one month at a time of a made-up music streaming app.

Each month starts from the listeners already in the database and only adds rows, so earlier months never change.
A few months contain a deliberate event (see `_story`), which gives Flint something real to find.
"""

from __future__ import annotations

import sqlite3
from typing import Any

import numpy as np
import pandas as pd

SEED = 20260
WARM_UP = "2025-02"  # Listeners start arriving here, so the app has a history when the data begins.
FIRST_MONTH = "2025-11"  # The first month whose activity is kept.
MONTHLY_SIGNUPS = 460

SCHEMA = """
CREATE TABLE users (
    user_id INTEGER PRIMARY KEY, signup_date INTEGER NOT NULL, country TEXT NOT NULL,
    device TEXT NOT NULL, age TEXT NOT NULL, channel TEXT NOT NULL
);
CREATE TABLE activity (
    date INTEGER NOT NULL, user_id INTEGER NOT NULL REFERENCES users, app_version TEXT NOT NULL,
    sessions INTEGER NOT NULL, songs INTEGER NOT NULL, minutes INTEGER NOT NULL,
    search INTEGER NOT NULL, playlists INTEGER NOT NULL, lyrics INTEGER NOT NULL, podcasts INTEGER NOT NULL,
    downloads INTEGER NOT NULL, sharing INTEGER NOT NULL, mixes INTEGER NOT NULL,
    viewed_upgrade INTEGER NOT NULL, started_payment INTEGER NOT NULL,
    PRIMARY KEY (date, user_id)
) WITHOUT ROWID;
CREATE TABLE plan_changes (
    date INTEGER NOT NULL, user_id INTEGER NOT NULL REFERENCES users, change TEXT NOT NULL, reason TEXT,
    PRIMARY KEY (date, user_id, change)
) WITHOUT ROWID;
CREATE TABLE releases (version TEXT PRIMARY KEY, released_on INTEGER NOT NULL);
CREATE TABLE briefs (month TEXT PRIMARY KEY, metric TEXT NOT NULL, headline TEXT NOT NULL, detail TEXT NOT NULL, written_by TEXT NOT NULL);
-- Listeners who haven't drifted away. Only the simulator uses this; Flint never reads it.
CREATE TABLE simulator_state (user_id INTEGER PRIMARY KEY);
"""

FEATURES = ["search", "playlists", "lyrics", "podcasts", "downloads", "sharing", "mixes"]
COUNTRIES = {"United States": 0.33, "India": 0.20, "United Kingdom": 0.17, "Brazil": 0.13, "Germany": 0.10, "Australia": 0.07}
ANDROID = {"United States": 0.36, "India": 0.76, "United Kingdom": 0.38, "Brazil": 0.70, "Germany": 0.50, "Australia": 0.36}
WEB_SHARE = 0.12
AGES = {"18–24": 0.31, "25–34": 0.34, "35–44": 0.20, "45 and over": 0.15}
CHANNELS = {"App store": 0.38, "Friend invite": 0.20, "Social media": 0.20, "Web search": 0.14, "Partner offer": 0.08}
REASONS = {"Too expensive": 0.36, "Not using it enough": 0.28, "Missing songs": 0.14, "Switched to another app": 0.14, "Technical problems": 0.08}

# Chance per day that a listener uses each feature: (free, premium).
FEATURE_RATES = {
    "search": (0.24, 0.30), "playlists": (0.09, 0.24), "lyrics": (0.05, 0.08), "podcasts": (0.035, 0.05),
    "downloads": (0.006, 0.16), "sharing": (0.010, 0.016), "mixes": (0.07, 0.13),
}
MIXES_LAUNCH = pd.Timestamp("2026-09-08")
RELEASES = {"5.8": "2025-10-14", "5.9": "2026-01-20", "6.0": "2026-04-14", "6.1": "2026-07-21", "6.2": "2026-11-03", "6.3": "2026-12-08"}


def _story(month: str) -> dict[str, Any]:
    """What is unusual about a month. Planned at first, then taken in turn from a list."""
    planned: dict[str, dict[str, Any]] = {
        "2026-02": {"signups": [({"channel": "Friend invite"}, 2.0)]},
        "2026-05": {"signups": [({"channel": "Social media", "country": "India"}, 5.0)], "drift_new": [({"channel": "Social media", "country": "India"}, 2.2)]},
        "2026-07": {"features": {"downloads": 1.5}},
        "2026-10": {"cancel": [({"country": "Germany"}, 3.0)], "reason": ({"country": "Germany"}, "Missing songs")},
        "2026-11": {"complete": [({"device": "Android", "app_version": "6.2"}, 0.3)]},
        "2026-12": {"complete": [({"device": "Android", "app_version": "6.2"}, 0.3)], "signups": [({}, 1.25)]},
    }
    if month in planned or month < "2027-01":
        return planned.get(month, {})
    turns: list[dict[str, Any]] = [
        {},
        {"signups": [({"channel": "Partner offer", "country": "United Kingdom"}, 5.0)], "drift_new": [({"channel": "Partner offer"}, 1.8)]},
        {"complete": [({"device": "iPhone"}, 1.3)]},
        {"drift": [({"country": "Brazil", "device": "Android"}, 2.2)]},
        {"features": {"podcasts": 1.7}},
        {"cancel": [({"country": "United States"}, 1.9)], "reason": ({"country": "United States"}, "Too expensive")},
        {"signups": [({"device": "Web"}, 0.45)]},
        {"start": [({"age": "18–24"}, 1.6)]},
    ]
    return turns[(pd.Period(month) - pd.Period("2027-01")).n % len(turns)]


def _releases_until(month: str) -> dict[str, pd.Timestamp]:
    out = {v: pd.Timestamp(d) for v, d in RELEASES.items()}
    number, when = 4, pd.Period("2027-02")
    while when <= pd.Period(month):
        out[f"6.{number}"] = when.start_time.normalize() + pd.Timedelta(days=9)
        number, when = number + 1, when + 2
    return {v: d for v, d in out.items() if d <= pd.Period(month).end_time}


def _day(when: pd.Timestamp) -> int:
    return int(f"{when:%Y%m%d}")


def _scaled(people: pd.DataFrame, rules: list[tuple[dict[str, str], float]]) -> np.ndarray:
    """A multiplier per person, from rules like ({"country": "India"}, 1.5)."""
    out = np.ones(len(people))
    for match, factor in rules:
        hit = np.ones(len(people), dtype=bool)
        for column, value in match.items():
            hit &= (people[column] == value).to_numpy()
        out[hit] *= factor
    return out


def _pick(rng: np.random.Generator, chance: np.ndarray, people: pd.DataFrame) -> np.ndarray:
    """Pick people with the given chances, spread evenly over segments so that small ones don't jump about."""
    order = np.lexsort([rng.random(len(people)), *(people[c].astype(str).to_numpy() for c in ("age", "channel", "country", "device"))])
    total = np.concatenate([[0], np.cumsum(np.clip(chance, 0, 1)[order])]) + rng.random()
    chosen = np.zeros(len(people), dtype=bool)
    chosen[order] = np.diff(np.floor(total)) > 0
    return chosen


def _traits(ids: np.ndarray, kind: int) -> np.ndarray:
    """A fixed random number per listener, the same every time it's asked for."""
    return np.random.default_rng([SEED, 7, kind]).random(int(ids.max()) + 1)[ids]


def _new_users(rng: np.random.Generator, month: str, first_id: int, story: dict[str, Any]) -> pd.DataFrame:
    period = pd.Period(month)
    grid = pd.DataFrame(
        [(c, d, a, h, COUNTRIES[c] * AGES[a] * CHANNELS[h] * share)
         for c in COUNTRIES for d, share in (("Android", ANDROID[c] * (1 - WEB_SHARE)), ("iPhone", (1 - ANDROID[c]) * (1 - WEB_SHARE)), ("Web", WEB_SHARE))
         for a in AGES for h in CHANNELS],
        columns=["country", "device", "age", "channel", "weight"],
    )
    age = max((period - pd.Period(WARM_UP)).n, 0)
    season = 1 + 0.06 * np.sin(2 * np.pi * (period.month - 3) / 12)
    # Growth slows as the app gets older.
    expected = grid["weight"].to_numpy() * MONTHLY_SIGNUPS * (1 + 0.5 * (1 - np.exp(-age / 14))) * season * rng.normal(1, 0.025) * _scaled(grid, story.get("signups", []))
    counts = np.diff(np.floor(np.concatenate([[0], np.cumsum(expected)]) + rng.random())).astype(int)
    users = grid.loc[grid.index.repeat(counts)].drop(columns="weight").sample(frac=1, random_state=int(rng.integers(2**31))).reset_index(drop=True)
    users["joined"] = np.sort(rng.integers(0, period.days_in_month, len(users)))
    users.insert(0, "user_id", np.arange(first_id, first_id + len(users)))
    return users


def _paying(db: sqlite3.Connection) -> set[int]:
    latest: dict[int, str] = {}
    for user, change in db.execute("SELECT user_id, change FROM plan_changes ORDER BY date, change DESC"):
        latest[user] = change
    return {user for user, change in latest.items() if change == "Upgraded"}


def add_month(db: sqlite3.Connection, month: str) -> None:
    """Append one month. The caller commits."""
    rng = np.random.default_rng([SEED, *map(int, month.split("-"))])
    story, period = _story(month), pd.Period(month)
    start, days = period.start_time.normalize(), period.days_in_month
    dates = np.array([_day(start + pd.Timedelta(days=i)) for i in range(days)])

    known = pd.read_sql("SELECT * FROM users", db)
    present = {u for (u,) in db.execute("SELECT user_id FROM simulator_state")}
    paying = _paying(db)
    new = _new_users(rng, month, int(known["user_id"].max()) + 1 if len(known) else 1, story)
    known["joined"] = [(pd.Timestamp(str(d)) - start).days for d in known["signup_date"]]

    # Listeners from earlier months, including a few who had drifted away and now come back.
    comes_back = rng.random(len(known)) < 0.012
    old = known[known["user_id"].isin(present) | comes_back]
    p = pd.concat([old.drop(columns="signup_date"), new], ignore_index=True)
    ids = p["user_id"].to_numpy(dtype=int)
    keen = 0.35 + 1.3 * _traits(ids, 1)
    premium = p["user_id"].isin(paying).to_numpy()
    joined = p["joined"].to_numpy(dtype=int)
    is_new = joined >= 0

    # When each listener drifts away. Most do so early on.
    age = np.arange(days)[None, :] - joined[:, None]
    weekly = np.select([age < 0, age < 7, age < 14, age < 28, age < 84], [0, 0.30, 0.17, 0.10, 0.04], 0.016)
    leaning = np.where(premium, 0.35, 1.0) / keen**0.8
    leaning = leaning * _scaled(p, [({"channel": "Friend invite"}, 0.75), ({"channel": "Social media"}, 1.25)])
    leaning = leaning * _scaled(p, story.get("drift", [])) * np.where(is_new, _scaled(p, story.get("drift_new", [])), 1)
    if period >= MIXES_LAUNCH.to_period("M"):
        leaning = leaning * 0.88
    stays = np.cumprod(1 - np.clip(weekly * leaning[:, None], 0, 0.9) / 7, axis=1) > rng.random(len(p))[:, None]

    weekday = np.array([(start + pd.Timedelta(days=i)).day_of_week for i in range(days)])
    daily = np.clip((np.where(premium, 0.42, 0.24) * keen)[:, None] * np.where(weekday >= 4, 1.12, 0.95)[None, :], 0.03, 0.92)
    first_day = age == 0
    active = ((rng.random(age.shape) < daily) & stays & (age > 0)) | (first_day & (rng.random(age.shape) < 0.93))

    # The app version each listener has on each day. Updates reach people over a couple of weeks.
    releases = _releases_until(month)
    version = np.full(age.shape, "5.7", dtype=object)
    for i, (name, released) in enumerate(releases.items()):
        lag = -5 * np.log(1 - _traits(ids, 100 + i))
        version = np.where(np.arange(days)[None, :] >= ((released - start).days + lag)[:, None], name, version)
    version[(p["device"] == "Web").to_numpy()] = "Web"

    # Free listeners who look at the upgrade page, start paying and finish.
    can_upgrade = active.any(axis=1) & ~premium
    mood = rng.normal(1, 0.035, 3)  # Small month-to-month swings.
    looks = _pick(rng, np.where(can_upgrade, 0.29 * mood[0] * (0.6 + 0.4 * keen), 0), p)
    look_day = np.where(active, rng.random(age.shape), -1).argmax(axis=1)
    q = p.assign(app_version=version[np.arange(len(p)), look_day])
    abroad = _scaled(p, [({"country": "India"}, 0.7), ({"country": "Brazil"}, 0.85), ({"device": "Web"}, 0.8)])
    starts = looks & _pick(rng, np.where(looks, 0.25 * mood[1] * abroad * _scaled(q, story.get("start", [])), 0), p)
    upgrades = starts & _pick(rng, np.where(starts, 0.76 * _scaled(q, story.get("complete", [])), 0), p)

    # Paying listeners who cancel, including some who stopped listening.
    payers = known[known["user_id"].isin(paying)].reset_index(drop=True)
    since = {u: d for u, d in db.execute("SELECT user_id, MAX(date) FROM plan_changes WHERE change = 'Upgraded' GROUP BY user_id")}
    recent = _day(start - pd.Timedelta(days=62))
    listening = payers["user_id"].isin(p["user_id"]).to_numpy()
    chance = 0.035 * mood[2] * np.where([since[u] >= recent for u in payers["user_id"]], 1.5, 1.0) * np.where(listening, 1.0, 5.0)
    leaves = _pick(rng, chance * _scaled(payers, story.get("cancel", [])), payers) if len(payers) else np.zeros(0, dtype=bool)
    leavers = payers[leaves]
    reasons = rng.choice(list(REASONS), len(leavers), p=list(REASONS.values()))
    if "reason" in story:
        match, reason = story["reason"]
        reasons = np.where((_scaled(leavers, [(match, 2.0)]) > 1) & (rng.random(len(leavers)) < 0.7), reason, reasons)

    who, when = np.nonzero(active)
    n = len(who)
    rows = pd.DataFrame({"date": dates[when], "user_id": ids[who], "app_version": version[who, when]})
    rows["sessions"] = 1 + rng.poisson(0.8 * keen[who])
    rows["songs"] = 1 + rng.poisson(rows["sessions"] * np.where(premium[who], 7.5, 5.5))
    rows["minutes"] = np.maximum(2, np.round(rows["songs"] * rng.normal(3.3, 0.35, n))).astype(int)
    for feature in FEATURES:
        free, paid = FEATURE_RATES[feature]
        rate = np.where(premium[who], paid, free) * (0.6 + 0.4 * keen[who]) * story.get("features", {}).get(feature, 1)
        if feature == "mixes":
            since_launch = np.array([(start + pd.Timedelta(days=i) - MIXES_LAUNCH).days for i in range(days)])
            rate = rate * np.clip((since_launch[when] + 5) / 40, 0, 1) * (since_launch[when] >= 0)
        rows[feature] = (rng.random(n) < rate).astype(int)
    rows["viewed_upgrade"] = (looks[who] & (when == look_day[who])).astype(int)
    rows["started_payment"] = (starts[who] & (when == look_day[who])).astype(int)

    users = new.assign(signup_date=dates[new["joined"]])[["user_id", "signup_date", "country", "device", "age", "channel"]]
    changes = pd.concat([
        pd.DataFrame({"date": dates[look_day[upgrades]], "user_id": ids[upgrades], "change": "Upgraded", "reason": None}),
        pd.DataFrame({"date": rng.choice(dates, len(leavers)), "user_id": leavers["user_id"], "change": "Cancelled", "reason": reasons}),
    ])
    users.to_sql("users", db, if_exists="append", index=False)
    changes.sort_values(["date", "user_id"]).to_sql("plan_changes", db, if_exists="append", index=False)
    if month >= FIRST_MONTH:
        rows.sort_values(["date", "user_id"]).to_sql("activity", db, if_exists="append", index=False)
    db.execute("DELETE FROM simulator_state")
    db.executemany("INSERT INTO simulator_state VALUES (?)", [(int(u),) for u in ids[stays[:, -1]]])
    db.executemany("INSERT OR IGNORE INTO releases VALUES (?, ?)", [(v, _day(d)) for v, d in releases.items()])
