"""Keeps answers on the month and filters the user has chosen.

The model picks the analyses, but it can forget a filter or hold on to one from earlier in the chat. So the screen
decides what an analysis covers, unless the user's own words name something else.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from flint.metrics import DIMENSIONS, Filters, dimension_values, latest_month, months, period_name

ALIASES = {
    "iPhone": ["ios", "iphones", "apple"], "Web": ["browser", "desktop"], "United States": ["usa", "america", "american"], "United Kingdom": ["uk", "britain", "british"],
    "Germany": ["german", "germans"], "India": ["indian", "indians"], "Brazil": ["brazilian", "brazilians"], "Australia": ["australian", "australians"],
}
DIMENSION_WORDS = {"device": "devices?|platforms?|phones?", "country": "countr(?:y|ies)|regions?|markets?", "channel": "sources?|channels?"}
EVERYONE = r"\b(?:all|every|across) (?:the )?(?:listeners?|users?|people|segments?)\b|\beveryone\b|\bsegments?\b|\bignor\w+ (?:the |my )?filters?\b"
OTHER_MONTHS = r"\b(?:last|previous|prior|next|latest|current|this|other|every|each) (?:months?|quarter|year)\b|\bmonth before\b|\byear\b|\bquarter\b"


@dataclass(frozen=True)
class View:
    """What the user has chosen to look at when a question is asked."""

    month: str | None = None
    filters: Filters = field(default_factory=dict)

    @property
    def name(self) -> str:
        return " · ".join([period_name(self.month or latest_month()), *(v for values in self.filters.values() for v in values)])


@dataclass
class Scope:
    """The view, with what the user has said since choosing it."""

    view: View = field(default_factory=View)
    said: str = ""
    moved: bool = False  # The view has changed during the conversation, so earlier replies cover something else.
    overrides: dict[str, str] = field(default_factory=dict)  # Filters that the user's words replaced: what was on screen -> what was used.

    def _names(self, value: str) -> bool:
        said = self.said.replace("–", "-")
        words = [value.replace("–", "-"), *ALIASES.get(value, [])]
        # "US" only counts in capitals, so that "tell us" doesn't.
        return any(re.search(rf"\b{re.escape(w)}\b", said, re.I) for w in words) or (value == "United States" and bool(re.search(r"\bU\.?S\b", said)))

    def _opens(self, dim: str) -> bool:
        """Whether the user asked to look across a dimension that is filtered."""
        return bool(re.search(EVERYONE, self.said, re.I) or re.search(rf"\b(?:{DIMENSION_WORDS.get(dim, DIMENSIONS[dim][0])})\b", self.said, re.I))

    def names_month(self, month: str) -> bool:
        name = period_name(month).split()[0]
        return month in self.said or bool(re.search(rf"\b(?:{name}|{name[:3]})\b", self.said, re.I) or re.search(OTHER_MONTHS, self.said, re.I))

    def last_month(self) -> str:
        """Where charts over time end: the month on screen, or the latest if the user names a later one."""
        screen = self.view.month or latest_month()
        later = [m for m in months() if m > screen and self._names(period_name(m).split()[0])]
        return latest_month() if later else screen

    def apply(self, tool: str, args: dict[str, Any], filters: Filters, *, first: bool) -> dict[str, Any]:
        """The arguments to run, given the model's own. `filters` are the model's, checked."""
        screen, out = self.view, dict(args)
        if screen.month and args.get("month") not in (None, screen.month) and not self.names_month(args["month"]):
            out["month"] = screen.month
        splits = {args.get(k) for k in ("dimension", "split_by", "row_dimension", "column_dimension")}
        profiled = args.get("dimension") if tool == "profile" else None
        filters = dict(filters)
        for dim, chosen in screen.filters.items():
            if dim == profiled:
                value = next((v for v in dimension_values(dim) if v.lower() == str(args.get("value")).lower()), "")
                if [value] != chosen and not (self._names(value) or self._opens(dim)):
                    raise ValueError(f"The user has filtered to {', '.join(chosen)}. Profile that instead")
                if [value] != chosen:
                    self.overrides[", ".join(chosen)] = " and ".join(dict.fromkeys([*self.overrides.get(", ".join(chosen), "").split(" and "), value])).removeprefix(" and ")
                continue
            asked = filters.get(dim)
            if asked == chosen:
                continue
            if asked and all(self._names(v) for v in asked):
                self.overrides[", ".join(chosen)] = ", ".join(asked)
            elif dim in splits:
                if not (self._opens(dim) or any(self._names(v) for v in dimension_values(dim) if v not in chosen)):
                    raise ValueError(f"The user has filtered to {', '.join(chosen)}, so split by something other than {dim}")
                filters.pop(dim, None)
                self.overrides[", ".join(chosen)] = f"every {DIMENSIONS[dim][0]}"
            elif not asked and self._opens(dim):
                self.overrides[", ".join(chosen)] = f"every {DIMENSIONS[dim][0]}"
            else:
                filters[dim] = list(chosen)
        if self.moved and first:
            # Left over from before the user changed the view. Later calls may narrow down to look closer.
            for dim in [d for d in filters if d not in screen.filters]:
                if not all(self._names(v) for v in filters[dim]):
                    del filters[dim]
        if filters:
            out["filters"] = filters
        elif args.get("filters"):
            out["filters"] = {}
        return out

    def note(self) -> str:
        """Tells the user when their words took priority over a filter."""
        return " ".join(f"This answer covers {used} because your question asked for it. Your filter is set to {chosen}." for chosen, used in self.overrides.items())

