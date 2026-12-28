"""Answers cover the month and filters on screen, whatever the model asks for."""

import pytest

from conftest import call, say
from flint.agent import ask_flint
from flint.metrics import kpis
from flint.scope import Scope, View
from flint.tools import FlintTools

WEB_AUG = View("2026-08", {"device": ["Web"]})
ANDROID, NOV = {"device": ["Android"]}, "2026-11"


def run(tool, args, view=WEB_AUG, said="Why did it change?", moved=False):
    tools = FlintTools(scope=Scope(view, said, moved))
    result = tools.call_tool(tool, args)
    return result, tools


@pytest.mark.parametrize("args", [{}, {"filters": {}}, {"filters": ANDROID, "month": NOV}])
def test_filters_apply_whatever_the_model_sends(args):
    result, tools = run("overview", args)
    assert (result["covers"], result["month"]) == ("Web", "August 2026")
    assert result["figures"]["active listeners"]["now"] == kpis("2026-08", WEB_AUG.filters, ["active"])["active"]["shown"]
    assert "Web" in tools.artifacts[0].title and tools.scope.note() == ""


@pytest.mark.parametrize(("said", "args", "covers"), [
    ("What about Android?", {"filters": ANDROID}, "Android"), ("And on iOS?", {"filters": {"device": ["iPhone"]}}, "iPhone"),
    ("How are all listeners doing?", {}, "All listeners"), ("And in India?", {"filters": {"country": ["India"]}}, "Web, India"),
])
def test_the_users_own_words_come_first(said, args, covers):
    result, tools = run("overview", args, said=said)
    assert set(result["covers"].split(", ")) == set(covers.split(", "))
    assert bool(tools.scope.note()) == ("Web" not in covers)


def test_the_month_can_be_named():
    assert run("overview", {"month": "2026-10"}, said="How was October?")[0]["month"] == "October 2026"
    assert run("overview", {"month": "2026-07"}, said="How was last month?")[0]["month"] == "July 2026"


def test_comparing_across_a_filter_needs_to_be_asked_for():
    args = {"metric": "active", "dimension": "device"}
    assert "error" in run("compare", args)[0]
    result, tools = run("compare", args, said="Compare devices")
    assert len(result["rows"]) == 3 and "every device" in tools.scope.note()
    assert "error" in run("profile", {"dimension": "device", "value": "Android"})[0]
    result, tools = run("profile", {"dimension": "device", "value": "Android"}, said="What about Android?")
    assert result["covers"] == "Android" and "covers Android because" in tools.scope.note()


def test_filters_from_before_a_change_are_dropped():
    germany = {"filters": {"country": ["Germany"]}}
    assert run("overview", germany, moved=True)[0]["covers"] == "Web"
    assert run("overview", germany, moved=True, said="What about Germany?")[0]["covers"] == "Germany, Web"
    # Within one view, "and why?" can still follow on from a question about Germany.
    assert "Germany" in run("overview", germany)[0]["covers"]


@pytest.mark.parametrize("tool", ["overview", "trend", "retention"])
def test_charts_over_time_stop_at_the_month_on_screen(tool):
    _, tools = run(tool, {"metric": "active"} if tool == "trend" else {})
    dates = [str(x) for trace in tools.artifacts[0].chart.data for x in (trace.x if tool != "retention" else [trace.name])]
    assert not any(m in d for d in dates for m in ("Sep 26", "Oct 26", "Nov 26"))
    if tool == "trend":
        _, tools = run(tool, {"metric": "active"}, said="How has it changed up to November?")
        assert "Nov 26" in tools.artifacts[0].chart.data[0].x


def test_the_model_is_told_what_is_on_screen_now(llm):
    llm.replies += [call(("overview", {"filters": ANDROID, "month": NOV})), say("ok")]
    history = [("Why did it fall? (On screen: November 2026 · Android)", "Android fell.")]
    answer = ask_flint("And now?", llm.config, view=WEB_AUG, scope=Scope(WEB_AUG, "And now?", True), history=history)
    assert llm.requests[0]["messages"][-1]["content"] == "And now? (On screen: August 2026 · Web)"
    assert answer.trace[0].args == {"filters": {"device": ["Web"]}, "month": "2026-08"}
