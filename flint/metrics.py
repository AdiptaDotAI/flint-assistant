"""Every figure Flint shows, worked out from data/flint.db.

`periods(grain)` has one row per listener and month (or week). Each metric is a sum over those rows, or one sum
divided by another, so the dashboard and the chat always agree.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd

from flint.simulate import FEATURES

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "flint.db"

PRODUCT_NAME = "Listener Insights"
ASSISTANT_NAME = "Flint"  # The AI analyst inside the product.
PRICE = 10.99  # US dollars a month for Premium.
SMALL_SAMPLE = 50  # Rates based on fewer listeners than this are flagged.
MIN_CELL = 20  # In cross-tabs they are left out below this.

FEATURE_NAMES = {
    "search": "Search", "playlists": "Playlists", "lyrics": "Lyrics", "podcasts": "Podcasts",
    "downloads": "Downloads", "sharing": "Sharing", "mixes": "Daily mixes",
}

Filters = dict[str, list[str]]


@dataclass(frozen=True)
class Metric:
    label: str
    top: str  # Column that is added up.
    bottom: str | None = None  # Column to divide by, for rates and averages.
    unit: str = "count"  # count, percent, money or number
    of: str = "listeners"  # What the bottom counts.
    meaning: str = ""
    lower_is_better: bool = False


METRICS: dict[str, Metric] = {
    "active": Metric("active listeners", "active", meaning="people who played something in the period"),
    "signups": Metric("new sign-ups", "signed_up", meaning="people who created an account"),
    "conversion": Metric("free-to-paid rate", "upgraded", "could_upgrade", "percent", "active free listeners",
                         "share of active free listeners who upgraded to Premium in the period"),
    "upgrades": Metric("upgrades", "upgraded", meaning="free listeners who moved to Premium"),
    "completion": Metric("payment completion rate", "upgraded", "started_payment", "percent", "people who started payment",
                         "share of free listeners who started payment and finished it"),
    "retention": Metric("30-day retention", "retained", "retention_due", "percent", "new listeners",
                        "share of new listeners who were active 24 to 30 days after signing up, counted in the period when their day 30 fell"),
    "cancellation": Metric("cancellation rate", "cancelled", "paid", "percent", "paying listeners",
                           "share of everyone who paid in the period who cancelled in it", lower_is_better=True),
    "cancellations": Metric("cancellations", "cancelled", meaning="Premium listeners who cancelled", lower_is_better=True),
    "paying": Metric("paying listeners", "paying", meaning="Premium listeners at the end of the period"),
    "revenue": Metric("monthly revenue", "revenue", unit="money", meaning=f"paying listeners at the end of the period × ${PRICE} a month"),
    "hours": Metric("listening hours per listener", "hours", "active", "number", "active listeners", "hours played per active listener in the period"),
    "days": Metric("active days per listener", "days", "active", "number", "active listeners", "days with at least one play per active listener in the period"),
    **{f"uses_{f}": Metric(f"listeners using {name.lower()}", f, "active", "percent", "active listeners", f"share of active listeners who used {name.lower()} in the period")
       for f, name in FEATURE_NAMES.items()},
}

# Column -> (singular, plural)
DIMENSIONS: dict[str, tuple[str, str]] = {
    "device": ("device", "devices"),
    "country": ("country", "countries"),
    "plan": ("plan", "plans"),
    "age": ("age group", "age groups"),
    "channel": ("sign-up source", "sign-up sources"),
    "app_version": ("app version", "app versions"),
    "tenure": ("time since sign-up", "times since sign-up"),
}
# Upgrading or cancelling decides the plan, so splitting these by plan says nothing.
PLAN_DECIDED = {"conversion", "completion", "upgrades", "cancellation", "cancellations", "paying", "revenue"}
# Counts whose parts add up to a whole.
ADDITIVE = {k for k, m in METRICS.items() if m.bottom is None}

UPGRADE_STEPS = {"could_upgrade": "Active on the free plan", "viewed_upgrade": "Viewed the upgrade page", "started_payment": "Started payment", "upgraded": "Upgraded"}


def _version() -> int:
    """Changes when the database does, so refreshed data is picked up without a restart."""
    return DB_PATH.stat().st_mtime_ns


@lru_cache(maxsize=1)
def _tables(_: int) -> dict[str, pd.DataFrame]:
    with closing(sqlite3.connect(DB_PATH)) as db:
        t = {name: pd.read_sql(f"SELECT * FROM {name}", db) for name in ("users", "activity", "plan_changes", "releases", "briefs")}
    t["users"]["joined"] = pd.to_datetime(t["users"]["signup_date"].astype(str))
    for name in ("activity", "plan_changes"):
        # Mapping the few hundred distinct dates is much faster than parsing every row.
        days = {d: pd.Timestamp(str(d)) for d in t[name]["date"].unique()}
        t[name]["when"] = t[name]["date"].map(days)
    t["releases"]["when"] = pd.to_datetime(t["releases"]["released_on"].astype(str))
    return t


def tables() -> dict[str, pd.DataFrame]:
    return _tables(_version())


def _keys(when: pd.Series, grain: str) -> pd.Series:
    names = {}
    for d in when.unique():
        d = pd.Timestamp(d)
        names[d] = f"{d:%Y-%m}" if grain == "month" else f"{d - pd.Timedelta(days=d.day_of_week):%Y-%m-%d}"
    return when.map(names)


@lru_cache(maxsize=4)
def _periods(_: int, grain: str) -> pd.DataFrame:
    t = tables()
    users, activity, changes = t["users"], t["activity"], t["plan_changes"]
    activity = activity.assign(period=_keys(activity["when"], grain))
    all_periods = sorted(activity["period"].unique())
    first_day, last_day = activity["when"].min(), activity["when"].max()
    keys = ["user_id", "period"]

    # The version someone had when they looked at the upgrade page, otherwise the last one they used.
    ordered = activity[["user_id", "period", "app_version", "viewed_upgrade", "date"]].sort_values(["viewed_upgrade", "date"])
    grouped = activity.groupby(keys)
    active = grouped.agg(
        days=("date", "size"), sessions=("sessions", "sum"), songs=("songs", "sum"), minutes=("minutes", "sum"),
        **{f: (f, "max") for f in FEATURES}, viewed_upgrade=("viewed_upgrade", "max"), started_payment=("started_payment", "max"),
    )
    active["app_version"] = ordered.drop_duplicates(keys, keep="last").set_index(keys)["app_version"]
    active["active"] = 1

    # Paying spells, from each upgrade to the cancellation after it.
    ordered = changes.sort_values(["user_id", "when", "change"], ascending=[True, True, False])
    ordered["until"] = ordered.groupby("user_id")["when"].shift(-1)
    spells = ordered[ordered["change"] == "Upgraded"]
    paid = []
    for period in all_periods:
        start = pd.Timestamp(period if grain == "week" else period + "-01")
        end = start + (pd.Timedelta(days=6) if grain == "week" else pd.offsets.MonthEnd(0))
        live = spells[(spells["when"] <= end) & ~(spells["until"] < start)]
        paid.append(pd.DataFrame({"user_id": live["user_id"], "period": period, "paid": 1,
                                  "paying": (~(live["until"] <= end)).astype(int), "started_paying": (live["when"] >= start).astype(int)}))
    paid = pd.concat(paid).groupby(keys).max()

    def tally(frame: pd.DataFrame, when: str, name: str) -> pd.Series:
        frame = frame[(frame[when] >= first_day) & (frame[when] <= last_day)]
        return frame.assign(period=_keys(frame[when], grain)).groupby(keys).size().clip(upper=1).rename(name)

    due = users.assign(day30=users["joined"] + pd.Timedelta(days=30))
    # Days 24 to 30 must all fall inside the data.
    due = due[due["joined"] + pd.Timedelta(days=24) >= first_day]
    age = (activity["when"] - activity["user_id"].map(users.set_index("user_id")["joined"])).dt.days
    kept = set(activity.loc[age.between(24, 30), "user_id"])
    out = pd.concat([
        active, paid, tally(users, "joined", "signed_up"), tally(due, "day30", "retention_due"),
        tally(due[due["user_id"].isin(kept)], "day30", "retained"),
        tally(changes[changes["change"] == "Upgraded"], "when", "upgraded"),
        tally(changes[changes["change"] == "Cancelled"], "when", "cancelled"),
    ], axis=1)
    version = out.pop("app_version")
    out = out.fillna(0).astype(int)
    out["app_version"] = version
    out = out.reset_index().merge(users[["user_id", "joined", "country", "device", "age", "channel"]], on="user_id")
    out["hours"] = out["minutes"] / 60
    out["revenue"] = out["paying"] * PRICE
    # Someone who upgraded was on the free plan until then.
    out["could_upgrade"] = ((out["active"] == 1) & ((out["paid"] == 0) | (out["started_paying"] == 1))).astype(int)
    out["plan"] = out["paying"].map({1: "Premium", 0: "Free"})
    starts = out["period"].map({p: pd.Timestamp(p if grain == "week" else p + "-01") for p in all_periods})
    before = (starts - out["joined"]).dt.days
    out["tenure"] = pd.cut(before, [-10_000, 0, 180, 100_000], labels=["New", "Up to 6 months", "Over 6 months"]).astype(object)
    return out.drop(columns=["joined", "started_paying"])


def periods(grain: str = "month") -> pd.DataFrame:
    return _periods(_version(), grain)


def months() -> list[str]:
    return sorted(periods()["period"].unique())


def latest_month() -> str:
    return months()[-1]


def previous_month(month: str) -> str | None:
    known = months()
    i = known.index(month)
    return known[i - 1] if i else None


def period_name(key: str) -> str:
    if len(key) == 10:
        d = pd.Timestamp(key)
        return f"Week of {d.day} {d:%b %Y}"
    return f"{pd.Timestamp(key + '-01'):%B %Y}"


def short_name(key: str) -> str:
    d = pd.Timestamp(key if len(key) == 10 else key + "-01")
    return f"{d.day} {d:%b}" if len(key) == 10 else f"{d:%b %y}"


def dimension_values(dim: str) -> list[str]:
    values = periods()[dim].dropna().unique()
    if dim == "app_version":
        return sorted(values)
    if dim == "tenure":
        return ["New", "Up to 6 months", "Over 6 months"]
    return sorted(values)


# ---------------------------------------------------------------- calculation


def check(metric: str, *dims: str | None, filters: Filters | None = None) -> None:
    """Refuse combinations that would mislead."""
    used = {d for d in dims if d} | set(filters or {})
    if metric in PLAN_DECIDED and "plan" in used:
        raise ValueError(f"{METRICS[metric].label} can't be split or filtered by plan, because upgrading or cancelling is what decides the plan")
    if metric == "conversion" and "app_version" in used:
        raise ValueError("Free-to-paid rate by app version is misleading, because people who update differ from people who don't. Use completion instead")
    if metric in ("paying", "revenue", "cancellation", "cancellations", "retention") and "app_version" in used:
        raise ValueError(f"{METRICS[metric].label} can't be split by app version, because it includes people who weren't active and so had no version")


def select(filters: Filters | None = None, month: str | None = None, grain: str = "month") -> pd.DataFrame:
    df = periods(grain)
    for dim, values in (filters or {}).items():
        df = df[df[dim].isin(values)]
    return df[df["period"] == month] if month else df


def measure(df: pd.DataFrame, metric: str, by: list[str] | None = None) -> pd.DataFrame:
    """Columns value and size for each group. Size is what a rate is out of, or the count itself."""
    m = METRICS[metric]
    columns = list(dict.fromkeys([m.top, m.bottom or m.top]))
    sums = df.groupby(by)[columns].sum() if by else df[columns].sum().to_frame().T
    size = sums[m.bottom or m.top]
    value = sums[m.top] / size.where(size > 0) if m.bottom else sums[m.top]
    return pd.DataFrame({"value": value.astype(float), "size": size})


def value_of(metric: str, month: str, filters: Filters | None = None) -> tuple[float | None, int]:
    row = measure(select(filters, month), metric).iloc[0]
    # Nobody has been followed for 30 days when the data starts.
    return (None if pd.isna(row["value"]) else float(row["value"])), int(row["size"])


def show(metric: str, value: float | None) -> str:
    if value is None or pd.isna(value):
        return "–"
    unit = METRICS[metric].unit
    if unit == "percent":
        return f"{value * 100:.1f}%"
    return f"${value:,.0f}" if unit == "money" else f"{value:,.1f}" if unit == "number" else f"{value:,.0f}"


def change(metric: str, now: float | None, before: float | None) -> float | None:
    """Points for percentages, otherwise a percentage change."""
    if now is None or before is None or pd.isna(now) or pd.isna(before):
        return None
    if METRICS[metric].unit == "percent":
        return round(round(now * 100, 1) - round(before * 100, 1), 1)  # So it matches the figures shown.
    return round((now / before - 1) * 100, 1) if before else None


def show_change(metric: str, delta: float | None) -> str:
    if delta is None or pd.isna(delta):
        return "no earlier figure"
    unit = " points" if METRICS[metric].unit == "percent" else "%"
    return "no change" if abs(delta) < 0.05 else f"{'up' if delta > 0 else 'down'} {abs(delta):.1f}{unit}"


def verdict(metric: str, delta: float | None) -> str:
    """Whether a change is good news, so nobody has to work it out from the sign."""
    if delta is None or abs(delta) < 0.05:
        return "no change"
    return "better" if (delta > 0) != METRICS[metric].lower_is_better else "worse"


def strength(metric: str, now: float | None, size: int, before: float | None, size_before: int) -> float | None:
    """How far a change is beyond chance, in standard errors. Under 2 is normal month-to-month movement.

    None for running totals such as active listeners, where most people are the same from month to month.
    """
    if now is None or before is None or pd.isna(now) or pd.isna(before):
        return 0.0
    if METRICS[metric].unit == "percent":
        if not size or not size_before:
            return 0.0
        pooled = (now * size + before * size_before) / (size + size_before)
        error = (pooled * (1 - pooled) * (1 / size + 1 / size_before)) ** 0.5
    elif metric in ("signups", "upgrades", "cancellations"):
        error = (now + before) ** 0.5
    else:
        return None
    return abs(now - before) / error if error else 0.0


def kpis(month: str, filters: Filters | None = None, metrics: list[str] | None = None) -> dict[str, dict[str, Any]]:
    before = previous_month(month)
    out = {}
    for metric in metrics or METRICS:
        try:
            check(metric, filters=filters)
        except ValueError:
            continue
        value, size = value_of(metric, month, filters)
        old = value_of(metric, before, filters)[0] if before else None
        delta = change(metric, value, old)
        out[metric] = {"label": METRICS[metric].label, "value": value, "previous": old, "size": size, "change": delta,
                       "shown": show(metric, value), "previous_shown": show(metric, old), "change_shown": show_change(metric, delta), "verdict": verdict(metric, delta)}
    return out


def by_segment(metric: str, dim: str, month: str, filters: Filters | None = None) -> pd.DataFrame:
    """Each segment this month and the month before, highest first."""
    check(metric, dim, filters=filters)
    now = measure(select(filters, month), metric, [dim])
    before = previous_month(month)
    old = measure(select(filters, before), metric, [dim]) if before else now.iloc[:0]
    out = now.join(old, how="outer", suffixes=("", "_before"))
    out["change"] = [change(metric, a, b) for a, b in zip(out["value"], out["value_before"])]
    out[["size", "size_before"]] = out[["size", "size_before"]].fillna(0).astype(int)
    return out.sort_values("value", ascending=False).rename_axis("segment").reset_index()


def contributions(metric: str, dim: str, month: str, filters: Filters | None = None) -> pd.DataFrame:
    """How much of a month's change each segment accounts for. The parts add up to the whole change."""
    seg = by_segment(metric, dim, month, filters).fillna({"value": 0.0, "value_before": 0.0})
    if METRICS[metric].bottom is None:
        seg["part"] = seg["value"] - seg["value_before"]
    else:
        w1, w0 = seg["size"] / max(seg["size"].sum(), 1), seg["size_before"] / max(seg["size_before"].sum(), 1)
        overall = (w0 * seg["value_before"]).sum()
        # A segment's own rate changing, plus the audience shifting towards or away from it.
        seg["part"] = w1 * (seg["value"] - seg["value_before"]) + (w1 - w0) * (seg["value_before"] - overall)
        seg.loc[seg["size_before"] == 0, "part"] = w1 * (seg["value"] - overall)
    total = seg["part"].sum()
    seg["share"] = seg["part"] / total if abs(total) > 1e-12 else 0.0
    return seg.sort_values("share", ascending=False).reset_index(drop=True)


def drivers(metric: str, month: str, filters: Filters | None = None) -> list[dict[str, Any]]:
    """For each dimension, the segment that stands out most, strongest first.

    A segment stands out when it explains much more of the change than its size would suggest.
    """
    out = []
    for dim in DIMENSIONS:
        # Versions come and go, and people grow older, so neither compares fairly with the month before.
        if dim in (filters or {}) or dim in ("app_version", "tenure"):
            continue
        try:
            seg = contributions(metric, dim, month, filters)
        except ValueError:
            continue
        if len(seg) < 2:
            continue
        # For a count, the size a segment had before is what it would be expected to explain.
        base = seg["size_before"] / max(seg["size_before"].sum(), 1)
        seg["excess"] = seg["share"] - base
        top = seg.sort_values("excess", ascending=False).iloc[0]
        out.append({"dimension": dim, "segment": top["segment"], "share": float(top["share"]), "expected": float(base[top.name]), "excess": float(top["excess"]),
                    "value": float(top["value"]), "previous": float(top["value_before"]), "size": int(top["size"]),
                    "strength": strength(metric, top["value"], int(top["size"]), top["value_before"], int(top["size_before"]))})
    return sorted(out, key=lambda d: -d["excess"])


def upgrade_funnel(month: str, filters: Filters | None = None) -> list[dict[str, Any]]:
    check("conversion", filters=filters)
    df = select(filters, month)
    df = df[df["could_upgrade"] == 1]
    counts = [int(df[c].sum()) for c in UPGRADE_STEPS]
    return [{"step": name, "count": n, "share_of_start": round(n / counts[0], 4) if counts[0] else 0.0,
             "share_of_previous_step": round(n / before, 4) if before else 0.0}
            for name, n, before in zip(UPGRADE_STEPS.values(), counts, [counts[0], *counts])]


def retention_curves(filters: Filters | None = None, cohorts: int = 6) -> pd.DataFrame:
    """Share of each sign-up month active in each week after signing up. Only weeks the whole group has reached."""
    if {"plan", "app_version", "tenure"} & set(filters or {}):
        raise ValueError("Return rates follow people from sign-up, so they can only be filtered by device, country, age or channel")
    t = tables()
    users, activity = t["users"], t["activity"]
    first, last = activity["when"].min(), activity["when"].max()
    users = users[users["joined"] >= first]
    for dim, values in (filters or {}).items():
        users = users[users[dim].isin(values)]
    act = activity[["user_id", "when"]].merge(users[["user_id", "joined"]], on="user_id")
    act["week"] = (act["when"] - act["joined"]).dt.days // 7
    act = act.drop_duplicates(["user_id", "week"])
    members = users.assign(cohort=_keys(users["joined"], "month"))
    act["cohort"] = act["user_id"].map(members.set_index("user_id")["cohort"])
    counts = act.groupby(["cohort", "week"]).size().unstack(fill_value=0)
    size = members.groupby("cohort").size()
    rates = counts.div(size, axis=0)
    for cohort in rates.index:
        month_end = pd.Timestamp(cohort + "-01") + pd.offsets.MonthEnd(0)
        reached = ((last - month_end).days + 1) // 7
        rates.loc[cohort, [w for w in rates.columns if w >= reached]] = float("nan")
    rates.insert(0, "size", size)
    return rates[rates[0].notna()].tail(cohorts)


def feature_use(month: str, filters: Filters | None = None) -> pd.DataFrame:
    """Share of active listeners using each feature, overall and by plan, against the month before."""
    df, before = select(filters, month), previous_month(month)
    old = select(filters, before) if before else None
    everyone, rows = select(None, month), []
    for f, name in FEATURE_NAMES.items():
        if not everyone[f].any():
            continue  # Not launched yet.
        metric = f"uses_{f}"
        plan = measure(df, metric, ["plan"])["value"]
        now = measure(df, metric).iloc[0]["value"]
        was = measure(old, metric).iloc[0]["value"] if old is not None else None
        rows.append({"feature": name, "share": now, "free": plan.get("Free"), "premium": plan.get("Premium"), "change": change(metric, now, was)})
    return pd.DataFrame(rows).sort_values("share", ascending=False).reset_index(drop=True)


def cancel_reasons(month: str, filters: Filters | None = None) -> pd.DataFrame:
    check("cancellations", filters=filters)
    if "tenure" in (filters or {}):
        raise ValueError("Cancellation reasons can't be filtered by time since sign-up")
    t = tables()
    df = t["plan_changes"][t["plan_changes"]["change"] == "Cancelled"].merge(t["users"], on="user_id")
    for dim, values in (filters or {}).items():
        df = df[df[dim].isin(values)]
    df = df.assign(period=_keys(df["when"], "month"))
    now = df[df["period"] == month]["reason"].value_counts()
    before = df[df["period"] == previous_month(month)]["reason"].value_counts()
    out = pd.DataFrame({"count": now, "before": before}).fillna(0).astype(int)
    out["share"] = out["count"] / max(out["count"].sum(), 1)
    return out.sort_values("count", ascending=False).rename_axis("reason").reset_index()


def opportunities(metric: str, dim: str, month: str, filters: Filters | None = None) -> pd.DataFrame:
    """What reaching the overall rate would be worth in each segment below it."""
    if METRICS[metric].unit != "percent" or metric.startswith("uses_"):
        raise ValueError("Priorities need a rate: conversion, retention or cancellation")
    seg = by_segment(metric, dim, month, filters)
    overall = value_of(metric, month, filters)[0] or 0.0
    gap = (seg["value"] - overall) if METRICS[metric].lower_is_better else (overall - seg["value"])
    seg["gain"] = (gap.clip(lower=0) * seg["size"]).round().fillna(0).astype(int)
    seg["overall"] = overall
    return seg.sort_values(["gain", "size"], ascending=False).reset_index(drop=True)


def completion_by_version(month: str, filters: Filters | None = None) -> pd.DataFrame:
    """Payment completion per app version over a month and the one before, so that old and new versions both have enough people."""
    df = select(filters)
    df = df[df["period"].isin([month, previous_month(month)])]
    out = measure(df, "completion", ["app_version"])
    return out[out["size"] >= MIN_CELL].rename_axis("version").reset_index()


def releases_in(month: str) -> list[dict[str, str]]:
    r = tables()["releases"]
    r = r[_keys(r["when"], "month") == month]
    return [{"version": v, "released": f"{d.day} {d:%B %Y}"} for v, d in zip(r["version"], r["when"])]


def brief(month: str) -> dict[str, str] | None:
    b = tables()["briefs"]
    b = b[b["month"] == month]
    return b.iloc[0].to_dict() if len(b) else None
