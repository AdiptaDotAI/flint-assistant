"""Answers without an AI model: the calculation a question most likely needs, as figures and charts.

Used only when no model can be reached. It understands far less than a model, so it answers only what it recognises
and always says that no AI was involved.
"""

from __future__ import annotations

import re
import time
from dataclasses import replace
from typing import Any

from flint.agent import AgentAnswer
from flint.metrics import FIXED, METRICS, PROFILE, SEGMENTS, dimension_values, months, period_name
from flint.scope import Scope
from flint.tools import FlintTools

NOTE = "No AI model could be reached, so these are the calculated figures without an explanation. Try again later for a full answer."
TOO_COMMON = {"rate", "active", "monthly", "days", "hours", *PROFILE.people.split(), *PROFILE.person.split()}


def _has(pattern: str, text: str) -> bool:
    return re.search(pattern, text, re.I) is not None


def _metric(text: str) -> str | None:
    """The metric a question names, by its label or by a telling word in it."""
    known = {k: m.label for k, m in METRICS.items()}
    named = [k for k, label in known.items() if label.lower() in text.lower()]
    if named:
        return max(named, key=lambda k: len(known[k]))
    for key, label in known.items():
        words = [w for w in re.findall(r"[a-z-]{5,}", label.lower()) if w not in TOO_COMMON]
        if any(_has(rf"\b{re.escape(w[:6])}", text) for w in words):
            return key
    return None


def _call(question: str, scope: Scope) -> tuple[str, dict[str, Any]] | None:
    """The analysis to run, or None when the question isn't clear enough to guess."""
    said = replace(scope, said=question)
    metric = _metric(question)
    # Only groups known at sign-up. "Free" and "paying" are more often part of a metric's name than a filter.
    named = {d: [v for v in dimension_values(d) if said._names(v)] for d in FIXED}
    split = next((d for d, values in named.items() if len(values) > 1), None) or next(
        (d for d, s in SEGMENTS.items() if _has(rf"\b(?:by|which|per|each|across|between) (?:{'|'.join(map(re.escape, [*s.words, s.label, s.plural]))})\b", question)), None)
    args: dict[str, Any] = {"filters": {d: v for d, v in named.items() if v and d != split}}
    if month := next((m for m in reversed(months()) if _has(rf"\b{period_name(m).split()[0]}\b", question)), None):
        args["month"] = month
    if _has(r"\binfographic|\bposter\b", question):
        return "infographic", args
    if _has(r"\b(focus|priorit\w+|opportunit\w+|build next|(?:where|what) (?:should|can|could) \w+ improve)\b", question):
        return "priorities", args
    if _has(r"\bfunnel\b|\bwhere do\b.*\b(stop|leave|drop)", question):
        return "funnel", args
    if _has(r"\bwhy (do|did|are) (people|users|they|" + PROFILE.people + r")\b.*\bcancel|\breasons?\b", question):
        return "reasons", args
    if _has(r"\bfeatures?\b", question):
        return "features", args
    if split:
        return "compare", {**args, "dimension": split, "metric": metric or "active"}
    if metric and _has(r"\b(trend|over time|since|each month|per month|by month)\b", question):
        return "trend", {**args, "metric": metric}
    if metric:
        return "explain_change", {**args, "metric": metric}
    if _has(r"\b(summar\w+|overview|update|how (are|did|is) \w+|figures|numbers|kpis?)\b", question):
        return "overview", args
    return None


def _reply(tool: str, result: dict[str, Any]) -> str:
    lead = str(result["summary"]).rstrip(".")
    if tool == "overview":
        lines = [f"{name[:1].upper()}{name[1:]}: {f['now']} ({f['change']})" for name, f in list(result["figures"].items())[:6]]
        lead = f"Here are the main figures for {result['month']}"
    else:
        lines = [result["key_finding"]] if result.get("key_finding") else []
        lines += [f"This covers {result['covers'][0].lower() + result['covers'][1:] if result['covers'].startswith('All ') else result['covers']}" + (f" in {result['month']}" if result.get("month") else "")]
    lines += [str(n) for n in (result.get("notes") or [])[:1]]
    return "\n".join([f"**{lead}.**", *(f"- {line.rstrip('.')}." for line in lines)])


def answer(question: str, scope: Scope, on_step: Any = None) -> AgentAnswer | None:
    t0 = time.perf_counter()
    found = _call(question, scope)
    if found is None:
        return None
    tools = FlintTools(on_step=on_step, scope=replace(scope, overrides={}))
    result = tools.call_tool(*found)
    if "error" in result:
        return None
    return AgentAnswer(text=_reply(found[0], result), artifacts=tools.artifacts, trace=tools.trace, note=" ".join(filter(None, [NOTE, tools.scope.note()])),
                       duration_ms=int((time.perf_counter() - t0) * 1000))
