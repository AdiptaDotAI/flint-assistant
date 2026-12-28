"""Questions offered while someone types.

They are built from the product's profile, so each one is something Flint can answer, and a new product gets its own.
Matching happens in the browser (page.js), so nothing typed is sent anywhere until it is asked.
"""

from __future__ import annotations

from functools import lru_cache

from flint.metrics import ADDITIVE, FEATURE_NAMES, MAIN_METRICS, METRICS, SEGMENTS, check, dimension_values


@lru_cache(maxsize=1)
def _always() -> tuple[str, ...]:
    out = []
    for metric in MAIN_METRICS:
        label = METRICS[metric].label
        out.append(f"Show {label} over time")
        for key, segment in SEGMENTS.items():
            try:
                check(metric, key)
            except ValueError:  # A split that would mislead.
                continue
            out.append(f"Compare {label} by {segment.label}")
            if segment.filter:
                out.append(f"Which {segment.plural} have the {'most' if metric in ADDITIVE else 'highest'} {label}?")
    out += [f"How has the use of {name.lower()} changed?" for name in FEATURE_NAMES.values()]
    out += [f"How does {value} compare with everyone?" for key, s in SEGMENTS.items() if s.filter for value in dimension_values(key)]
    return tuple(out)


def suggestions(first: list[str]) -> list[str]:
    """Everything to offer, with the questions that suit this month and page first."""
    return list(dict.fromkeys([*first, *_always()]))
