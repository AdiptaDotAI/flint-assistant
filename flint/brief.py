"""The month's headline: calculated facts, worded by a language model when one is available."""

from __future__ import annotations

import json
import logging
from typing import Any

from flint.metrics import METRICS, completion_by_version, drivers, kpis, period_name, previous_month, show, show_change, upgrade_funnel

logger = logging.getLogger("flint")

# Metrics a headline can be about, with the size of change that counts as big news.
NEWSWORTHY = {"conversion": 0.6, "retention": 4.0, "cancellation": 0.8, "active": 8.0, "signups": 15.0}
FEATURED = ["active", "signups", "conversion", "retention", "cancellation"]


def month_facts(month: str) -> dict[str, Any]:
    """The change that matters most this month, and where it came from."""
    figures = kpis(month)
    moved = {m: abs(figures[m]["change"] or 0) / size for m, size in NEWSWORTHY.items()}
    # Bad news first when it is close, because that is what needs a decision.
    metric = max(moved, key=lambda m: moved[m] * (1.25 if figures[m]["verdict"] == "worse" else 1))
    f = figures[metric]
    facts: dict[str, Any] = {"metric": metric, "name": f["label"], "month": period_name(month), "now": f["shown"], "month_before": f["previous_shown"],
                             "change": f["change_shown"], "good_or_bad": f["verdict"]}
    found = drivers(metric, month) if previous_month(month) else []
    if found and found[0]["excess"] > 0.2:
        top = found[0]
        segment = {top["dimension"]: [top["segment"]]}
        facts["main_source"] = {"segment": top["segment"], "now": show(metric, top["value"]), "month_before": show(metric, top["previous"])}
        if metric == "conversion" and top["dimension"] == "device":
            versions = completion_by_version(month, segment)
            if len(versions) > 1:
                facts["finished_payment_by_app_version"] = {f"version {r.version}": f"{r.value:.0%}" for r in versions.itertuples()}
            now, was = (upgrade_funnel(m, segment) for m in (month, previous_month(month)))
            facts["started_payment_and_finished"] = {"now": f"{now[-1]['share_of_previous_step']:.0%}", "month_before": f"{was[-1]['share_of_previous_step']:.0%}"}
    facts["other_figures"] = {figures[m]["label"]: f"{figures[m]['shown']} ({figures[m]['change_shown']})" for m in FEATURED if m != metric}
    return facts


def plain_brief(facts: dict[str, Any]) -> tuple[str, str]:
    """A headline and one-line detail without a language model."""
    m = METRICS[facts["metric"]]
    source = facts.get("main_source")
    headline = f"{m.label[0].upper()}{m.label[1:]} {facts['change'].split()[0] if facts['change'] != 'no change' else 'steady'}" + (f", mostly {source['segment']}" if source else "")
    detail = f"It was {facts['now']} in {facts['month']}, compared with {facts['month_before']} the month before."
    if source:
        detail += f" {source['segment']} went from {source['month_before']} to {source['now']}."
    return headline, detail


PROMPT = """Write the headline of a monthly dashboard for the product manager of a music streaming app.

Facts (all figures are final, use them exactly as written):
{facts}

Reply with JSON only: {{"headline": "...", "detail": "..."}}
- headline: at most 11 words, plain English, saying what changed and where. No figures, no month, no full stop.
- detail: one or two short sentences, at most 40 words, with the figures that matter most.
- Don't claim a cause, so never write "driven by", "due to" or "because". You may say where or when something started. No jargon, no exclamation marks, no advice."""


def write_brief(month: str, config: Any = None) -> dict[str, str]:
    facts = month_facts(month)
    headline, detail = plain_brief(facts)
    author = "template"
    if config is not None:
        import openai

        from flint.agent import _unsupported

        client = openai.OpenAI(api_key=config.api_key, base_url=config.base_url, max_retries=1, timeout=30)
        prompt = PROMPT.format(facts=json.dumps(facts, indent=1, ensure_ascii=False))
        for model in config.models:
            try:
                reply = client.chat.completions.create(model=model, messages=[{"role": "user", "content": prompt}], temperature=0.2)
                text = reply.choices[0].message.content or ""
                draft = json.loads(text[text.index("{") : text.rindex("}") + 1])
                h, d = str(draft["headline"]).strip().rstrip("."), str(draft["detail"]).strip()
            except (openai.OpenAIError, ValueError, KeyError, IndexError, TypeError) as exc:
                logger.warning("%s couldn't write the brief: %s", model, type(exc).__name__)
                continue
            if h and d and len(h) <= 110 and len(d) <= 400 and not _unsupported(f"{h} {d}", [prompt], allow_sums=False, smallest=0):
                headline, detail, author = h, d, model
                break
            logger.warning("%s wrote a brief that didn't pass the checks", model)
    return {"month": month, "metric": facts["metric"], "headline": headline, "detail": detail, "written_by": author}
