"""Reads a product's profile: its metrics, segments, features, wording and data fields.

The rest of the code works from this, so nothing about a particular product is written into it. A profile that
contradicts itself is refused when the app starts, because a wrong definition would make every insight wrong.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

UNITS = {"count", "percent", "money", "number"}


@dataclass(frozen=True)
class Metric:
    label: str
    top: str  # Column that is added up.
    bottom: str | None = None  # Column to divide by, for rates and averages.
    unit: str = "count"  # count, percent, money or number
    of: str = ""  # What the bottom counts.
    meaning: str = ""
    lower_is_better: bool = False
    short: str = ""  # A title for tight spaces.
    news_at: float | None = None  # The size of change that counts as big news.
    gain: str = ""  # What lagging segments would add by reaching the overall rate.


@dataclass(frozen=True)
class Segment:
    label: str
    plural: str
    meaning: str
    filter: str = ""
    fixed: bool = False
    drifts: bool = False
    words: tuple[str, ...] = ()
    aliases: dict[str, list[str]] | None = None
    values: tuple[str, ...] = ()


@dataclass(frozen=True)
class Profile:
    product: dict[str, Any]
    plans: dict[str, str]
    metrics: dict[str, Metric]  # Without the features.
    features: dict[str, dict[str, Any]]
    segments: dict[str, Segment]
    not_split: list[dict[str, Any]]
    funnel: dict[str, Any]
    dashboard: dict[str, Any]
    questions: dict[str, Any]
    data: dict[str, dict[str, Any]]

    @property
    def person(self) -> str:
        return self.product["person"]

    @property
    def people(self) -> str:
        return self.product["people"]


def _fill(value: Any, price: str) -> Any:
    if isinstance(value, str):
        return value.replace("{price}", price)
    if isinstance(value, dict):
        return {k: _fill(v, price) for k, v in value.items()}
    return [_fill(v, price) for v in value] if isinstance(value, list) else value


def problems(p: Profile) -> list[str]:
    """What is wrong with a profile, in words its author can act on."""
    out = []
    for key, m in p.metrics.items():
        if m.unit not in UNITS:
            out.append(f"metric {key}: unit must be one of {sorted(UNITS)}")
        if not m.meaning:
            out.append(f"metric {key}: needs a meaning")
        if m.bottom and not m.of:
            out.append(f"metric {key}: say what it is out of")
        if m.unit == "percent" and not m.bottom:
            out.append(f"metric {key}: a percentage needs a bottom")
    known = {"metric": set(p.metrics), "segment": set(p.segments), "field": {f for t in p.data.values() for f in t["fields"]}}
    named = [("metric", m, "not_split") for rule in p.not_split for m in rule["metrics"]]
    named += [("segment", rule["segment"], "not_split") for rule in p.not_split]
    named += [("metric", m, f"dashboard.{k}") for k in ("tiles", "infographic") for m in p.dashboard[k]]
    named += [("field", f, "features") for f in p.features]
    out += [f"{where}: there is no {kind} called {name}" for kind, name, where in named if name not in known[kind]]
    return out


def load(path: Path) -> Profile:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    raw = _fill(raw, str(raw["product"].get("price", "")))
    try:
        profile = Profile(**{
            **raw,
            "metrics": {k: Metric(**{"of": raw["product"]["people"], **m}) for k, m in raw["metrics"].items()},
            "segments": {k: Segment(**{**s, "words": tuple(s.get("words", ())), "values": tuple(s.get("values", ()))}) for k, s in raw["segments"].items()},
        })
    except TypeError as exc:  # A missing or misspelt entry.
        raise ValueError(f"{path.name}: {exc}") from exc
    if found := problems(profile):
        raise ValueError(f"{path.name}: " + "; ".join(found))
    return profile
