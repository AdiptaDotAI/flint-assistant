"""What stood out in a month, worked out from the data: the cards on the home page and the monthly story."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from flint import visuals
from flint.metrics import (
    DIMENSIONS,
    METRICS,
    PROFILE,
    SEGMENTS,
    SMALL_SAMPLE,
    _version,
    drivers,
    kpis,
    measure,
    opportunities,
    period_name,
    previous_month,
    select,
    short_name,
    show,
    strength,
    upgrade_funnel,
    value_of,
    verdict,
    change,
)

CLEAR = 3  # Standard errors a change must be beyond. High, because dozens of combinations are looked at.


def capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def series(metric: str, month: str, filters: dict[str, list[str]] | None = None, months: int = 12) -> list[tuple[str, float]]:
    s = measure(select(filters), metric, ["period"])["value"]
    return [(k, float(v)) for k, v in s[s.index <= month].tail(months).items()]


def _verb(before: float, now: float) -> str:
    if not before:
        return "started"
    ratio = now / before
    return "more than doubled" if ratio >= 2 else "more than halved" if ratio <= 0.5 else "went up" if ratio > 1 else "went down"


def _finding(metric: str, month: str, before: float, now: float, strong: float, segment: tuple[str, str] | None = None) -> dict[str, Any]:
    label, who = METRICS[metric].label, f" for {segment[1]}" if segment else ""
    name = period_name(month).split()[0]
    return {
        "metric": metric, "segment": segment, "strength": strong, "before": before, "now": now, "shown": (show(metric, before), show(metric, now)),
        "verdict": verdict(metric, change(metric, now, before)), "headline": f"{capital(label)} {_verb(before, now)}{who}",
        "question": f"What is behind the {'rise' if now > before else 'fall'} in {label}{who} in {name}?",
    }


@lru_cache(maxsize=32)
def _findings(_: int, month: str) -> tuple[dict[str, Any], ...]:
    before = previous_month(month)
    if before is None:
        return ()
    out = []
    for metric, f in kpis(month).items():
        if f["previous"] is None or f["value"] is None:
            continue
        overall = strength(metric, f["value"], f["size"], f["previous"], value_of(metric, before)[1])
        if (overall or 0) >= CLEAR:
            out.append(_finding(metric, month, f["previous"], f["value"], overall))
        top = next(iter(drivers(metric, month)), None)
        if top and top["excess"] > 0.2 and top["size"] >= SMALL_SAMPLE and (top["strength"] or 0) >= CLEAR:
            out.append(_finding(metric, month, top["previous"], top["value"], top["strength"], (top["dimension"], top["segment"])))
    # One for each thing people did: an upgrade problem shows up in several metrics at once. Where it happened beats that it happened.
    best: dict[str, dict[str, Any]] = {}
    for f in sorted(out, key=lambda f: (f["segment"] is None, -f["strength"])):
        best.setdefault(METRICS[f["metric"]].top, f)
    return tuple(sorted(best.values(), key=lambda f: -f["strength"]))


def findings(month: str) -> list[dict[str, Any]]:
    """The month's clear changes, strongest first. A quiet month has none."""
    return list(_findings(_version(), month))


def biggest_opportunity(month: str) -> dict[str, Any] | None:
    """The segment where reaching the overall upgrade rate would add most."""
    best = None
    for dim in (d for d, s in SEGMENTS.items() if s.filter):
        row = opportunities("conversion", dim, month).iloc[0]
        if row["gain"] > 0 and (best is None or row["gain"] > best["gain"]):
            table = opportunities("conversion", dim, month)
            best = {"segment": row["segment"], "gain": int(row["gain"]), "by": DIMENSIONS[dim][0], "value": row["value"], "overall": row["overall"],
                    "rows": [(r.segment, float(r.gain), f"+{int(r.gain)}") for r in table.itertuples() if r.gain > 0][:5]}
    return best


def story(month: str) -> list[dict[str, str]]:
    """The month as a few full-screen cards, each with one point, one drawing and one question to ask."""
    name, before = period_name(month).split()[0], previous_month(month)
    active, trend = kpis(month, None, ["active"])["active"], series("active", month)
    label = METRICS["active"].label
    slides = [{
        "kicker": f"{name} at a glance", "headline": f"{active['shown']} {label}, {active['change_shown']}", "detail": f"That's {trend[-1][1] / trend[0][1]:.1f} times as many as in {period_name(trend[0][0])}." if trend[0][1] else "",
        "visual": visuals.levels([v for _, v in trend], short_name(trend[0][0]), short_name(trend[-1][0]), (show("active", trend[0][1]), active["shown"]), f"{label} by month"),
        "question": PROFILE.dashboard["cards"]["growth"]["ask"],
    }]
    for f in findings(month)[:3]:
        slides.append({
            "kicker": {"better": "Good news", "worse": "Needs a look"}.get(f["verdict"], "Worth knowing"), "headline": f["headline"], "detail": f"From {f['shown'][0]} to {f['shown'][1]} in a month.",
            "visual": visuals.shift(f["before"], f["now"], f["shown"], (short_name(before), short_name(month)), f["verdict"] if f["verdict"] in ("better", "worse") else "blue", f["headline"]),
            "question": f["question"],
        })
    steps = upgrade_funnel(month)
    slides.append({
        "kicker": PROFILE.funnel["title"], "headline": f"Out of 100 {PROFILE.funnel['of']}, {round(steps[-1]['share_of_start'] * 100)} {PROFILE.funnel['did']}", "detail": "Each dot is one of them, coloured by how far they got.",
        "visual": visuals.people(steps, "How far 100 people get"), "question": PROFILE.dashboard["cards"]["funnel"]["ask"],
    })
    if chance := biggest_opportunity(month):
        slides.append({
            "kicker": "Where to look next", "headline": f"{chance['segment']} could add {chance['gain']} upgrades a month", "detail": f"That's if it reached the overall rate of {chance['overall']:.1%}. It's at {chance['value']:.1%} now.",
            "visual": visuals.rows(chance["rows"], "blue", f"Extra upgrades by {chance['by']}"), "question": PROFILE.questions["decide"],
        })
    return slides
