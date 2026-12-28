"""Ask the real model a set of questions and check its tools, filters and figures.

Run from the project root with: python scripts/check_answers.py [-v] [case numbers]
It uses the key in .streamlit/secrets.toml or the environment, and makes about 55 model calls.
"""

from __future__ import annotations

import json
import re
import sys
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from flint.agent import FlintUnavailable, View, _data_context, _unsupported, _view_context, ask_flint, resolve_llm_config  # noqa: E402
from flint.scope import Scope  # noqa: E402
from flint.tools import FlintTools  # noqa: E402

NOV, OCT = "2026-11", "2026-10"
ANDROID, INDIA = {"device": ["Android"]}, {"country": ["India"]}
# A message can carry its own month and filters, for when the user changes them during a chat.
# (messages, month and filters on screen, tools of which at least one is expected, filters it should use, words the reply must include)
CASES = [
    (["Hi, what can you do?"], NOV, {}, set(), None, []),
    (["Why did the free-to-paid rate fall in November?"], NOV, {}, {"explain_change"}, {}, ["Android", "6.2"]),
    (["Why did the cancellation rate rise in October?"], OCT, {}, {"explain_change"}, {}, ["Germany", "songs"]),
    (["Why did the free-to-paid rate fall in November?"], NOV, ANDROID, {"explain_change"}, ANDROID, ["6.2"]),
    (["Where do free listeners stop before upgrading?", "And in India?"], NOV, {}, {"funnel"}, INDIA, ["India"]),
    (["Compare Android and iPhone"], NOV, {}, {"compare", "breakdown", "profile", "overview"}, None, ["Android", "iPhone", "2.4%"]),
    (["Where should we focus to get more upgrades?"], NOV, {}, {"priorities"}, {}, ["Android"]),
    (["Why do people cancel?"], NOV, {}, {"reasons"}, {}, ["expensive"]),
    (["Are new listeners staying longer than before?"], NOV, {}, {"retention", "trend", "explain_change"}, {}, []),
    (["Which features do paying listeners use more?"], NOV, {}, {"features"}, None, ["Downloads"]),
    (["Show active listeners by country as a pie chart"], NOV, {}, {"compare"}, {}, ["United States"]),
    (["Create an infographic for Germany"], NOV, {}, {"infographic"}, {"country": ["Germany"]}, []),
    (["Why did the free-to-paid rate fall in November?", "Dig deeper: split that finding in other ways"], NOV, {}, {"breakdown", "compare", "explain_change", "funnel"}, None, []),
    ([("Why did payment completion fall?", NOV, ANDROID), "Why did payment completion change?"], "2026-08", {"device": ["Web"]}, {"explain_change"}, {"device": ["Web"]}, ["Web", "August"]),
    ([("Why did the free-to-paid rate fall?", NOV, ANDROID), "Summarise this for me"], OCT, {"country": ["Germany"]}, {"overview", "infographic"}, {"country": ["Germany"]}, ["Germany"]),
    (["Which features are used most?"], "2026-08", {"device": ["Web"], "country": ["India"]}, {"features"}, {"device": ["Web"], "country": ["India"]}, []),
    (["What about Android?"], NOV, {"device": ["Web"]}, {"overview", "profile"}, None, ["Android"]),
    (["Why did the cancellation rate rise?"], NOV, {}, {"explain_change"}, {}, ["fell"]),
    (["How much did we spend on marketing?"], NOV, {}, set(), None, []),
    (["Is this data real?"], NOV, {}, set(), None, ["simulated"]),
    # Not every message asks for figures.
    (["Ask me questions so that you can tailor the insights for me"], NOV, {}, set(), None, ["?"]),
    (["Ask me questions so that you can tailor the insights for me", "I look after growth"], NOV, {}, set(), None, ["?"]),
    (["Ask me questions so that you can tailor the insights for me", "I look after growth", "Getting more people to upgrade. Go ahead"], NOV, {}, {"overview", "explain_change", "funnel", "priorities"}, None, []),
    (["Ask me questions so that you can tailor the insights for me", "Show upgrades by country as a table"], NOV, {}, {"breakdown", "compare", "funnel", "overview"}, None, ["United States"]),
    (["What is a good retention rate?"], NOV, {}, set(), None, []),
    (["Write a short Slack update for my team about November"], NOV, {}, {"overview"}, {}, ["November"]),
    (["What do you think we should build next?"], NOV, {}, {"priorities", "overview", "features", "funnel"}, None, []),
]


def backwards(text: str) -> list[str]:
    """Changes whose words disagree with their figures, such as "fell from 4% to 5%"."""
    pattern = r"\b(fell|dropped|declined|decreased|down|rose|grew|increased|climbed|up)\b[^.\n%]*?from (\d[\d.,]*)%? to (\d[\d.,]*)"
    down = {"fell", "dropped", "declined", "decreased", "down"}
    out = []
    for m in re.finditer(pattern, text.replace("*", ""), re.I):
        before, after = (float(m.group(i).replace(",", "").rstrip(".")) for i in (2, 3))
        if before != after and (m.group(1).lower() in down) != (after < before):
            out.append(m.group(0))
    return out


def check(case: tuple) -> tuple[bool, str]:
    messages, month, on_screen, tools, filters, words = case
    history: list[tuple[str, str]] = []
    asked: list[tuple[str, View]] = []
    sources: list[str] = []
    try:
        for message in messages:
            message, *seen = (message,) if isinstance(message, str) else message
            view = View(*(seen or (month, on_screen)))
            asked.append((message, view))
            since = [m for m, v in asked if v == view]
            scope = Scope(view, " ".join(since), len(since) < len(asked))
            answer = ask_flint(message, CONFIG, view=view, scope=scope, history=history)
            history.append((f"{message} (On screen: {view.name})", answer.text))
            sources += [_data_context(), _view_context(view), *(json.dumps(FlintTools(scope=scope).call_tool(s.tool, s.args)) for s in answer.trace)]
    except FlintUnavailable as exc:
        return False, f"FAIL {messages}\n  {exc}"
    problems = []
    used = [s for s in answer.trace if s.tool in tools]
    if tools and not used:
        problems.append(f"expected one of {sorted(tools)}")
    if not tools and answer.trace:
        problems.append("expected no tools")
    if used and filters is not None and not any({k: v for k, v in (s.args.get("filters") or {}).items() if v} == filters for s in used):
        problems.append(f"expected filters {filters}")
    if missing := [w for w in words if w.lower() not in answer.text.lower()]:
        problems.append(f"reply doesn't mention {missing}")
    if bad := _unsupported(answer.text, sources, allow_sums=False):
        problems.append(f"figures not found in the results: {bad}")
    if wrong := backwards(answer.text):
        problems.append(f"direction is backwards: {wrong}")
    if len(answer.suggestions) != 3:
        problems.append(f"{len(answer.suggestions)} suggested questions")
    steps = ", ".join(f"{s.tool}{json.dumps(s.args)}" for s in answer.trace) or "none"
    lines = [f"{'FAIL' if problems else 'ok  '} {messages} [{answer.model}, {answer.duration_ms / 1000:.1f}s]", f"  tools: {steps}"]
    lines += [f"  problem: {p}" for p in problems]
    if problems or "-v" in sys.argv:
        lines.append("  | " + answer.text.replace("\n", "\n  | ") + f"\n  next: {answer.suggestions}")
    return not problems, "\n".join(lines)


if __name__ == "__main__":
    secrets = ROOT / ".streamlit" / "secrets.toml"
    CONFIG = resolve_llm_config(tomllib.loads(secrets.read_text()) if secrets.exists() else None)
    if CONFIG is None:
        sys.exit("No model key found.")
    with ThreadPoolExecutor(3) as pool:
        chosen = [CASES[int(a) - 1] for a in sys.argv[1:] if a.isdigit()] or CASES
        results = list(pool.map(check, chosen))
    print("\n".join(report for _, report in results))
    passed = sum(ok for ok, _ in results)
    print(f"\n{passed} of {len(results)} passed")
    sys.exit(passed != len(results))
